"""Higher test prices: plans 1,000-1,300 and banners 1,000-1,500 TSh. A price the admin already changed is left alone."""
from django.db import migrations

PLANS = {"Basic": (50, 1000), "Silver": (100, 1100), "Gold": (150, 1200), "Tanzanite": (200, 1300)}
SLOTS = {"sidebar": (100, 1000), "dashboard": (150, 1250), "home": (200, 1500)}


def forward(apps, schema_editor):
    Plan, BannerSlot = apps.get_model("core", "Plan"), apps.get_model("core", "BannerSlot")
    for name, (old, new) in PLANS.items():
        Plan.objects.filter(name=name, price=old).update(price=new)
    for place, (old, new) in SLOTS.items():
        BannerSlot.objects.filter(place=place, price=old).update(price=new)


def back(apps, schema_editor):
    Plan, BannerSlot = apps.get_model("core", "Plan"), apps.get_model("core", "BannerSlot")
    for name, (old, new) in PLANS.items():
        Plan.objects.filter(name=name, price=new).update(price=old)
    for place, (old, new) in SLOTS.items():
        BannerSlot.objects.filter(place=place, price=new).update(price=old)


class Migration(migrations.Migration):
    dependencies = [("core", "0030_payment_checkout_url")]
    operations = [migrations.RunPython(forward, back)]
