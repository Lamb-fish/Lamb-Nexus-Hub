<script setup lang="ts">
import OfficialBadge from './components/OfficialBadge.vue'
import { ref, onMounted, onUnmounted, watch, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { MdPreview, type HeadList } from 'md-editor-v3'
import { Heart, Bookmark, ShieldCheck, List, ArrowLeft } from 'lucide-vue-next'
import ReportButton from './components/ReportButton.vue'
import { exportMarkdown } from './articleFiles'
import { markdownProps, headingId } from './markdown'
import { api, react, readable, blogPath, date, dark, user, type Page, type FullPost } from './api'
import { Button } from './components/ui/button'
interface Comment {
  id: number
  author: string
  author_nickname: string
  author_avatar_url: string
  text: string
  parent: number | null
  reply_to: string | null
  created: string
}
const route = useRoute(),
  router = useRouter(),
  endpoint = 'articles/' + route.params.id + '/',
  post = ref<FullPost>(),
  comments = ref<Page<Comment>>(),
  heads = ref<HeadList[]>([]),
  text = ref(''),
  error = ref(''),
  busy = ref(false)
const reply = ref<Comment>(),
  composer = ref<HTMLTextAreaElement>(),
  articleBody = ref<HTMLElement>()
const progress = ref(0)
let observer: ResizeObserver | undefined
function measure() {
  const rect = articleBody.value?.getBoundingClientRect()
  if (rect && rect.height)
    progress.value = Math.round(
      100 * Math.max(0, Math.min(1, (window.innerHeight - rect.top) / rect.height)),
    )
}
watch(
  articleBody,
  (node) => {
    observer?.disconnect()
    if (!node) return
    observer = new ResizeObserver(measure)
    observer.observe(node)
    measure()
  },
  { flush: 'post' },
)
onMounted(() => {
  window.addEventListener('scroll', measure, { passive: true })
  window.addEventListener('resize', measure)
})
onUnmounted(() => {
  window.removeEventListener('scroll', measure)
  window.removeEventListener('resize', measure)
  observer?.disconnect()
})
async function startReply(c: Comment) {
  reply.value = c
  await nextTick()
  composer.value?.focus()
}
async function discussion(n = 1) {
  comments.value = await api<Page<Comment>>(endpoint + 'comments/?page=' + n)
}
onMounted(async () => {
  try {
    const [article, discussionPage] = await Promise.allSettled([
      api<FullPost>(endpoint),
      api<Page<Comment>>(endpoint + 'comments/?page=1'),
    ])
    if (article.status === 'rejected') throw article.reason
    post.value = article.value
    if (discussionPage.status === 'fulfilled') comments.value = discussionPage.value
    else error.value = '评论暂时无法加载'
  } catch (e) {
    error.value = readable(e)
  }
})
function signIn() {
  return router.push('/auth')
}
async function act(action: string, id?: number) {
  const p = post.value
  if (!p || busy.value) return
  if (!user.value) return signIn()
  error.value = ''
  busy.value = true
  try {
    if (action === 'like' || action === 'bookmark') {
      await react(p, action)
    }
    if (action === 'comment') {
      await api(endpoint + 'comments/', 'POST', {
        text: text.value,
        parent: reply.value?.id ?? null,
      })
      reply.value = undefined
      text.value = ''
      await discussion()
    }
    if (action === 'removeComment' && confirm('确定删除这条评论？')) {
      await api(endpoint + 'comments/' + id + '/', 'DELETE')
      await discussion()
    }
    if (action === 'withdraw' && confirm('将文章撤回为草稿？读者将无法访问正文。')) {
      await api(endpoint + 'withdraw/', 'POST', { base_version: p.version })
      post.value = await api<FullPost>(endpoint)
      receiptStatus.value = ''
      receiptVersion.value = undefined
      reply.value = undefined
    }
    if (action === 'delete' && confirm('确定永久删除这篇文章？')) {
      await api(endpoint, 'DELETE')
      await router.replace('/')
    }
  } catch (e) {
    error.value = readable(e)
  } finally {
    busy.value = false
  }
}
async function commentPage(n: number) {
  try {
    await discussion(n)
  } catch (e) {
    error.value = readable(e)
  }
}
const receiptVersion = ref<number>(),
  receiptStatus = ref('')
async function verifyReceipt() {
  if (!post.value) return
  try {
    const proof = await api<{ verified: boolean; document: { body_sha256: string } }>(
      endpoint + 'signature/' + (receiptVersion.value || post.value.version) + '/',
    )
    receiptStatus.value = proof.verified
      ? '平台验签通过 · SHA-256 ' + proof.document.body_sha256
      : '签名或文章内容校验失败'
  } catch (e) {
    receiptStatus.value = readable(e)
  }
}
</script>
<template>
  <div class="subpage">
    <div
      v-if="post"
      role="progressbar"
      aria-label="正文阅读进度"
      :aria-valuenow="progress"
      aria-valuemin="0"
      aria-valuemax="100"
      class="reading-progress"
    >
      <i :style="{ width: progress + '%' }" />
    </div>
    <RouterLink to="/" class="backlink">
      <ArrowLeft :size="15" />
      社区广场
    </RouterLink>
    <p v-if="error" role="alert" class="error">{{ error }}</p>
    <p v-if="!post && !error" class="empty loading-state" role="status">正在加载正文…</p>
    <div class="reading-layout" v-if="post">
      <article class="reading panel" :class="{ 'column-article': post.author_official }">
        <div class="eyeline">
          {{ post.category }}
          <span v-if="post.visibility !== 'public'">/ 草稿</span>
        </div>
        <h1>{{ post.title }}</h1>
        <div class="meta">
          <RouterLink :to="blogPath(post.author)">
            <img
              v-if="post.author_avatar_url"
              :src="post.author_avatar_url"
              alt=""
              class="avatar"
            />
            <i v-else class="avatar">{{ (post.author_nickname || post.author).slice(0, 1) }}</i>
            {{ post.author_nickname || post.author }}<OfficialBadge v-if="post.author_official" />
          </RouterLink>
          <time>{{ date(post.updated) }}</time>
        </div>
        <div class="tags">
          <RouterLink v-for="tag in post.tags" :key="tag" :to="{ path: '/', query: { tag } }">
            # {{ tag }}
          </RouterLink>
        </div>
        <img v-if="post.cover_url" :src="post.cover_url" class="reading-cover" alt="文章封面" />
        <div ref="articleBody">
          <MdPreview
            :model-value="post.body"
            :theme="dark ? 'dark' : 'light'"
            v-bind="markdownProps"
            @on-get-catalog="(h) => (heads = h)"
          />
        </div>
        <details class="signature">
          <summary>
            <ShieldCheck :size="16" />
            {{ post.verified ? 'Ed25519 签名验证通过' : '签名验证失败' }}
          </summary>
          <p>平台对该账号发布的文章版本签名。作者个人身份与意愿需另行核实。</p>
          <label v-if="user?.id === post.author_id">
            验证版本
            <input
              type="number"
              v-model.number="receiptVersion"
              min="1"
              :max="post.version"
              :placeholder="String(post.version)"
              @input="receiptStatus = ''"
            />
          </label>
          <button @click="verifyReceipt">验证 v{{ receiptVersion || post.version }}</button>
          <p v-if="receiptStatus" role="status">{{ receiptStatus }}</p>
          <a
            :href="'/api/' + endpoint + 'signature/' + (receiptVersion || post.version) + '/'"
            download="lamb-signature.json"
          >
            导出签名凭据
          </a>
          <a href="/api/signing-keys/" target="_blank" rel="noopener">查看可信公钥</a>
          <p>版本签名公钥（Base64）</p>
          <code>{{ post.public_key }}</code>
          <p>文章签名（Base64）</p>
          <code>{{ post.signature }}</code>
        </details>
        <div class="actions">
          <Button
            v-if="!user?.delegated && post.visibility === 'public'"
            :aria-pressed="post.liked"
            variant="outline"
            :disabled="busy"
            @click="act('like')"
          >
            <Heart :size="16" />
            {{ post.liked ? '已点赞' : '点赞' }} {{ post.likes }}
          </Button>
          <Button
            v-if="!user?.delegated && post.visibility === 'public'"
            :aria-pressed="post.saved"
            variant="outline"
            :disabled="busy"
            @click="act('bookmark')"
          >
            <Bookmark :size="16" />
            {{ post.saved ? '已收藏' : '收藏' }}
          </Button>
          <button @click="exportMarkdown(post.title, post.body)">导出 Markdown</button>
          <ReportButton
            v-if="user && !user.delegated && post.visibility === 'public'"
            kind="article"
            :target="post.id"
          />
          <template v-if="post.author === user?.name">
            <RouterLink :to="'/write/' + post.id">编辑</RouterLink>
            <button v-if="post.visibility === 'public'" :disabled="busy" @click="act('withdraw')">
              撤回为草稿
            </button>
            <button :disabled="busy" @click="act('delete')">删除</button>
          </template>
        </div>
        <section class="discussion">
          <h2>
            评论
            <small>{{ comments?.count || 0 }}</small>
          </h2>
          <p v-if="post.visibility === 'draft'" class="muted">文章发布后开放评论。</p>
          <p v-else-if="user?.delegated" class="muted">返回个人身份后即可参与讨论。</p>
          <form @submit.prevent="act('comment')" v-else-if="user">
            <div class="reply-context" v-if="reply">
              回复 @{{ reply.author }}
              <button type="button" @click="reply = undefined">取消回复</button>
            </div>
            <label>
              参与讨论
              <textarea
                ref="composer"
                required
                maxlength="2000"
                v-model="text"
                placeholder="写下你的想法…"
              />
            </label>
            <Button size="sm" :disabled="busy">{{ reply ? '发表回复' : '发表评论' }}</Button>
          </form>
          <button v-else class="text-btn" @click="signIn">登录后参与讨论</button>
          <div v-for="c in comments?.items" :key="c.id" class="comment">
            <div class="meta">
              <RouterLink :to="blogPath(c.author)">
                <img v-if="c.author_avatar_url" :src="c.author_avatar_url" class="avatar" alt="" />
                {{ c.author_nickname || c.author }}
              </RouterLink>
              <time>{{ date(c.created) }}</time>
              <ReportButton
                v-if="user && !user.delegated && post.visibility === 'public'"
                kind="comment"
                :target="c.id"
              />
              <button v-if="user && !user.delegated && post.visibility === 'public'" @click="startReply(c)">
                回复
              </button>
              <button
                v-if="!user?.delegated && (user?.name === c.author || user?.staff)"
                @click="act('removeComment', c.id)"
              >
                删除
              </button>
            </div>
            <small v-if="c.parent" class="reply-to">回复 @{{ c.reply_to }}</small>
            <p>{{ c.text }}</p>
          </div>
          <div v-if="comments && comments.count > 12" class="pager">
            <button :disabled="comments.page === 1" @click="commentPage(comments.page - 1)">
              上一页
            </button>
            <button
              :disabled="comments.page * 12 >= comments.count"
              @click="commentPage(comments.page + 1)"
            >
              下一页
            </button>
          </div>
        </section>
      </article>
      <aside class="panel toc">
        <h3>
          <List :size="17" />
          文章目录
        </h3>
        <a
          v-for="(h, i) in heads"
          :key="i"
          :href="'#' + headingId({ index: i + 1 })"
          :style="{ paddingLeft: Math.max(0, (h.level - 2) * 12) + 'px' }"
        >
          {{ h.text }}
        </a>
        <small v-if="!heads.length">本文无小节标题</small>
      </aside>
    </div>
  </div>
</template>
