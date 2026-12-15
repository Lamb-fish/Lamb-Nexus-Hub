from django.db import migrations


def add_original_blog(apps, schema_editor):
    apps.get_model("community", "BlogLink").objects.get_or_create(
        url="https://lamb-fish.github.io/",
        defaults={"title": "Lamb Fish 的个人博客", "description": "站长的独立写作空间，前往原站阅读。",
                  "category": "独立博客"})


class Migration(migrations.Migration):
    dependencies = [("community", "0001_initial")]
    operations = [migrations.RunPython(add_original_blog, migrations.RunPython.noop)]
