"""The client has no "Gold" advert package: the top package (200,000, 10 photos, video, links, its own badge) is called
Serengeti (client's request, Dec 2026). Same package row, so adverts already bought on it keep it."""
from django.db import migrations, models


def forwards(apps, schema_editor):
    AdPackage = apps.get_model("core", "AdPackage")
    for p in AdPackage.objects.filter(slug="gold"):
        p.slug, p.name = "serengeti", "Serengeti"
        p.features = p.features.replace("Featured Gold badge", "Featured Serengeti badge")
        p.save(update_fields=["slug", "name", "features"])


def backwards(apps, schema_editor):
    AdPackage = apps.get_model("core", "AdPackage")
    for p in AdPackage.objects.filter(slug="serengeti"):
        p.slug, p.name = "gold", "Gold"
        p.features = p.features.replace("Featured Serengeti badge", "Featured Gold badge")
        p.save(update_fields=["slug", "name", "features"])


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0043_member_delayed_deletion"),
    ]

    operations = [
        migrations.AlterField(
            model_name="adpackage",
            name="gold_badge",
            field=models.BooleanField(
                default=False,
                help_text="A Serengeti badge instead of the plain Featured badge.",
                verbose_name="Serengeti badge",
            ),
        ),
        migrations.RunPython(forwards, backwards),
    ]
