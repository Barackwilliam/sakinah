"""Client's request (29 Dec 2026): every paid plan's call minutes come back each week while the plan stays monthly, and
after the 7-day trial a member without a plan gets 10 messages and 10 call minutes once (counted in free_messages_used)."""
from django.db import migrations, models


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
            model_name="member",
            name="free_messages_used",
            field=models.PositiveSmallIntegerField(default=0, editable=False),
        ),
    ]
