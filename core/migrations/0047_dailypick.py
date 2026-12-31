"""Client's request (31 Dec 2026): a member discovers only 5 random people a day, never the same person twice (members/daily.py)."""
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("core", "0046_weekly_call_minutes_free_messages"),
    ]

    operations = [
        migrations.CreateModel(
            name="DailyPick",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("day", models.DateField(db_index=True)),
                ("member", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="+", to="core.member")),
                ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="daily_picks", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "indexes": [models.Index(fields=["user", "day"], name="core_dailyp_user_id_day_idx")],
                "constraints": [models.UniqueConstraint(fields=("user", "member"), name="unique_daily_pick")],
            },
        ),
    ]
