"""Install or conservatively remove the first editorial issue. No migrations or startup hooks."""
import json
import re
from collections import Counter
from hashlib import sha256
from pathlib import Path

from django.contrib.auth.models import Group
from django.core.files import File
from django.core.management.base import BaseCommand, CommandError
from django.db import connection, transaction
from django.db.models import Q

from community.common import OFFICIAL_GROUP, User
from community.column_keys import provision
from community.content import ArticleInput, write
from community.crypto import verified
from community.media import jpeg_bytes
from community.models import (
    Article, ArticleImage, ArticleRevision, Audit, BlogLink, Comment,
    Follow, PrivateArticle, Profile, Report, SignedVersion, Term, THEMES,
)

ROOT = Path(__file__).resolve().parents[2] / "launch"
APPLIED = "launch.v1.applied"
REMOVED = "launch.v1.rolled_back"
TERMS = "launch.v1.new_terms"


def picture(key, avatar=False):
    if not re.fullmatch(r"[a-z0-9_-]+", key):
        raise CommandError("Invalid asset name")
    with (ROOT / f"{key}.jpg").open("rb") as stream:
        return jpeg_bytes(File(stream), 768 * 1024 if avatar else 4 * 1024 * 1024,
                          8_000_000, 256 if avatar else 1920)


def read_issue():
    manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
    columns, articles = manifest["columns"], manifest["articles"]
    names = [c["username"] for c in columns]
    if (len(columns) != 6 or len(set(names)) != 6
            or Counter(a["author"] for a in articles) != Counter({n: 4 for n in names})
            or len({a["title"] for a in articles}) != 24):
        raise CommandError("Expected six distinct columns with four unique titles each")
    for c in columns:
        if c["theme"] not in THEMES or not re.fullmatch(r"#[0-9A-Fa-f]{6}", c["accent"]):
            raise CommandError("Invalid theme")
        c["avatar"] = picture(c["username"], avatar=True)
    for a in articles:
        a["image"] = picture(a["slug"])
        body = (ROOT / (a["slug"] + ".md")).read_text(encoding="utf-8")
        prose, _, refs = body.rpartition("\n## 参考资料")
        if (not 1200 <= len(re.findall(r"[\u4e00-\u9fff]", prose)) <= 3000
                or "](https://" not in refs or not body.startswith(a["summary"] + "\n\n")
                or "editorial_note" in body or "AI 辅助创作" in body):
            raise CommandError(f"Invalid copy: {a['slug']}")
        payload = {k: a[k] for k in ("title", "tags", "category")}
        serializer = ArticleInput(data={**payload, "visibility": "public", "body": body})
        serializer.is_valid(raise_exception=True)
        a["payload"] = serializer.validated_data
    if len({c["avatar"] for c in columns} | {a["image"] for a in articles}) != 30:
        raise CommandError("Duplicate artwork")
    return columns, articles


def snapshot(group, term_ids):
    """Only a digest, never the data itself, enters the existing audit trail."""
    users = group.user_set.all()
    posts = Article.objects.filter(author__in=users)
    images = ArticleImage.objects.filter(owner__in=users)
    rows = [
        users, User.groups.through.objects.filter(user__in=users),
        User.user_permissions.through.objects.filter(user__in=users),
        Profile.objects.filter(user__in=users), posts, images,
        SignedVersion.objects.filter(article__in=posts),
        ArticleRevision.objects.filter(article__in=posts),
        Article.images.through.objects.filter(Q(article__in=posts) | Q(articleimage__in=images)),
        Term.objects.filter(pk__in=term_ids), group.permissions.all(),
    ]

    def encode(value):
        if isinstance(value, (bytes, memoryview)):
            return sha256(value).hexdigest()
        return str(value)

    payload = [list(q.order_by("pk").values()) for q in rows]
    return f"{group.pk}:" + sha256(json.dumps(payload, default=encode, sort_keys=True).encode()).hexdigest()


def rollback(group, marker):
    # Refuse concurrent changes while checking cascades and unlinked report/term references.
    with connection.cursor() as cursor:
        tables = (User, User.groups.through, Group, Profile, Article, SignedVersion,
                  ArticleImage, Article.images.through, ArticleRevision, Term, Report)
        names = ", ".join(connection.ops.quote_name(m._meta.db_table) for m in tables)
        cursor.execute(f"LOCK TABLE {names} IN SHARE ROW EXCLUSIVE MODE NOWAIT")
    term_ids = [int(pk) for item in Audit.objects.filter(
        event=TERMS, pk__lt=marker.pk, subject__startswith=f"{group.pk}:"
    ) for pk in item.subject.split(":")[1].split(",")]
    if snapshot(group, term_ids) != marker.subject:
        raise CommandError("Issue changed since publication. No data removed.")
    users = group.user_set.all()
    posts = Article.objects.filter(author__in=users)
    related = [
        Comment.objects.filter(Q(article__in=posts) | Q(author__in=users)),
        Follow.objects.filter(Q(user__in=users) | Q(target__in=users)),
        Article.likes.through.objects.filter(Q(article__in=posts) | Q(user__in=users)),
        Article.bookmarks.through.objects.filter(Q(article__in=posts) | Q(user__in=users)),
        Report.objects.filter(Q(kind="article", target__in=posts.values("pk"))
                              | Q(reporter__in=users) | Q(handler__in=users)),
        PrivateArticle.objects.filter(owner__in=users), BlogLink.objects.filter(submitter__in=users),
        Audit.objects.filter(actor__in=users),
        Article.objects.filter(cover__owner__in=users).exclude(author__in=users),
    ]
    if any(q.exists() for q in related):
        raise CommandError("Issue has interactions or dependencies. No data removed.")
    # Freeze IDs before Django removes the group memberships during cascade.
    ids = list(users.values_list("pk", flat=True))
    User.objects.filter(pk__in=ids).delete()
    group.delete()
    for term in Term.objects.filter(pk__in=term_ids):
        use = Q(category=term.name) if term.kind == "category" else Q(tags__contains=[term.name])
        if not Article.objects.filter(use).exists():
            term.delete()
    Audit.objects.create(event=REMOVED, subject=marker.subject)


def publish(columns, articles):
    group = Group.objects.create(name=OFFICIAL_GROUP)
    authors = {}
    for c in columns:
        user = User.objects.create_user(username=c["username"], password=None)
        group.user_set.add(user)
        provision(user)
        authors[user.username] = user
        Profile.objects.create(user=user, nickname=c["name"], bio=c["bio"], theme=c["theme"],
                               accent=c["accent"], avatar_blob=c["avatar"],
                               avatar_digest=sha256(c["avatar"]).hexdigest())
    vocabulary = {("category", a["category"]) for a in articles}
    vocabulary.update(("tag", tag) for a in articles for tag in a["tags"])
    created = []
    for kind, name in sorted(vocabulary):
        term, new = Term.objects.get_or_create(kind=kind, name=name)
        if new:
            created.append(term.pk)
    for start in range(0, len(created), 5):
        chunk = ",".join(map(str, created[start:start + 5]))
        Audit.objects.create(event=TERMS, subject=f"{group.pk}:{chunk}")

    # Interleave topics in the latest feed, with the welcome article last to publish.
    by_author = [[a for a in articles if a["author"] == name] for name in authors]
    for issue in reversed(list(zip(*by_author))):
        for a in reversed(issue):
            author = authors[a["author"]]
            image = ArticleImage.objects.create(owner=author, data=a["image"], digest=sha256(a["image"]).hexdigest())
            post = Article(author=author)
            write(post, {**a["payload"], "cover": str(image.pk)})
            if not verified(post, post.body):
                raise CommandError("Signature check failed")
    Audit.objects.create(event=APPLIED, subject=snapshot(group, created))
    return group


class Command(BaseCommand):
    help = "Preview (default), publish or roll back the six official launch columns."

    def add_arguments(self, parser):
        mode = parser.add_mutually_exclusive_group()
        for action in ("preview", "apply", "rollback"):
            mode.add_argument("--" + action, action="store_true")

    def handle(self, **options):
        issue = None if options["rollback"] else read_issue()
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("SELECT pg_advisory_xact_lock(%s)", [0x4C4E4801])
            group = Group.objects.filter(name=OFFICIAL_GROUP).first()
            marker = Audit.objects.filter(event__in=[APPLIED, REMOVED]).order_by("-pk").first()
            installed = marker is not None and marker.event == APPLIED
            if bool(group) != installed or (installed and not marker.subject.startswith(f"{group.pk}:")):
                raise CommandError("Unrecognized group or missing issue marker. No changes.")
            if options["rollback"]:
                if installed:
                    rollback(group, marker)
                self.stdout.write("ROLLED BACK" if installed else "NOOP: absent")
                return
            columns, articles = issue
            if not installed:
                for c in columns:
                    if User.objects.filter(username__iexact=c["username"]).exists():
                        raise CommandError(f"Username conflict: {c['username']}")
                if Article.objects.filter(title__in=[a["title"] for a in articles]).exists():
                    raise CommandError("Existing article title conflict")
                if not options["apply"]:
                    self.stdout.write("PREVIEW: 6 accounts / 24 articles")
                    for a in articles:
                        self.stdout.write(f"{a['author']} | {a['title']}")
                    return
                group = publish(columns, articles)
            rows = Article.objects.filter(author__groups=group, visibility="public")
            self.stdout.write(f"{'NOOP' if installed else 'APPLIED'}: {group.user_set.count()} accounts / {rows.count()} public")
            for pk, name, title in rows.values_list("pk", "author__username", "title"):
                self.stdout.write(f"{pk} | {name} | {title}")
