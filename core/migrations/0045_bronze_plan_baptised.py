"""Two client requests (Dec 2026): the Basic plan is called Bronze (Shaba in Kiswahili), and Christians can say they were
recently baptised. Same plan row, so members already on it keep it."""
from django.db import migrations, models


def forwards(apps, schema_editor):
    Plan = apps.get_model("core", "Plan")
    Plan.objects.filter(name="Basic").update(name="Bronze")
    for p in Plan.objects.filter(features__contains="All Basic features"):
        p.features = p.features.replace("All Basic features", "All Bronze features")
        p.save(update_fields=["features"])


def backwards(apps, schema_editor):
    Plan = apps.get_model("core", "Plan")
    Plan.objects.filter(name="Bronze").update(name="Basic")
    for p in Plan.objects.filter(features__contains="All Bronze features"):
        p.features = p.features.replace("All Bronze features", "All Basic features")
        p.save(update_fields=["features"])
    apps.get_model("core", "Member").objects.filter(practice="baptised").update(practice="learning")


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0044_rename_gold_ad_package_serengeti"),
    ]

    operations = [
        migrations.AlterField(
            model_name="member",
            name="practice",
            field=models.CharField(
                choices=[("practising", "Practising"), ("moderate", "Moderately practising"), ("learning", "Learning / revert"),
                         ("baptised", "Recently baptised")],
                default="practising", max_length=12, verbose_name="Religiosity",
            ),
        ),
        migrations.RunPython(forwards, backwards),
    ]
