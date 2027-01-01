# "Delete my account" waits 30 days, hidden from everyone, before the account is removed for good.

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0042_new_ad_packages_and_banner_places"),
    ]

    operations = [
        migrations.AddField(
            model_name="member",
            name="delete_after",
            field=models.DateTimeField(
                blank=True, editable=False, null=True, help_text="When an account waiting for deletion is removed for good."
            ),
        ),
        migrations.AddField(
            model_name="member",
            name="status_before_delete",
            field=models.CharField(blank=True, editable=False, max_length=10),
        ),
        migrations.AlterField(
            model_name="member",
            name="status",
            field=models.CharField(
                choices=[
                    ("active", "Active"),
                    ("rejected", "Rejected"),
                    ("suspended", "Suspended"),
                    ("deleting", "Pending deletion"),
                ],
                db_index=True,
                default="active",
                help_text="Rejected and suspended members are hidden from everyone and cannot use the member area.",
                max_length=10,
            ),
        ),
    ]
