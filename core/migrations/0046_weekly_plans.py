"""Weekly packages (client's request, Dec 2026): every paid plan's call minutes now count per week, and a member can also
pay for a single week (Bronze 10,000, Silver 15,000, Gold 20,000, Tanzanite 30,000). Monthly prices are unchanged."""
from django.db import migrations, models

WEEK_PRICES = {"Bronze": 10000, "Silver": 15000, "Gold": 20000, "Tanzanite": 30000}


def forwards(apps, schema_editor):
    Plan = apps.get_model("core", "Plan")
    for name, price in WEEK_PRICES.items():
        Plan.objects.filter(name=name, price_week=0).update(price_week=price)


class Migration(migrations.Migration):

    dependencies = [
        ("core", "0045_bronze_plan_baptised"),
    ]

    operations = [
        migrations.AlterField(
            model_name="plan",
            name="call_minutes",
            field=models.IntegerField(
                default=0,
                help_text="Voice and video call minutes for each week of the plan. 0 = none, -1 = unlimited. When they are used up the member cannot call until the next week starts; everything else keeps working.",
                verbose_name="Call minutes per week",
            ),
        ),
        migrations.AddField(
            model_name="plan",
            name="price_week",
            field=models.PositiveIntegerField(
                default=0, help_text="Members can also pay for a single week of this plan. 0 = monthly only.", verbose_name="Price for one week"
            ),
        ),
        migrations.AddField(
            model_name="payment",
            name="weeks",
            field=models.PositiveSmallIntegerField(default=0, help_text="Set for a weekly plan payment (then months is 0)."),
        ),
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
