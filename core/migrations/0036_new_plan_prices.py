from django.db import migrations

# name: (price, messages a day, call minutes a month) - every paid package has unlimited messages
NEW = {"Free": (0, 0, 0), "Basic": (30000, -1, 60), "Silver": (50000, -1, 120), "Gold": (70000, -1, 240), "Tanzanite": (100000, -1, -1)}
OLD = {"Free": (0, 0, 0), "Basic": (1000, 10, 5), "Silver": (1100, 50, 10), "Gold": (1200, 100, 15), "Tanzanite": (1300, -1, 20)}


def apply(table):
    def run(apps, schema_editor):
        Plan = apps.get_model("core", "Plan")
        for p in Plan.objects.all():
            name = p.name.lower().replace(" plan", "").strip().capitalize()
            if name in table:
                p.price, p.daily_messages, p.call_minutes = table[name]
                p.save(update_fields=["price", "daily_messages", "call_minutes"])
    return run


class Migration(migrations.Migration):
    dependencies = [("core", "0035_sitesetting_tagline")]
    operations = [migrations.RunPython(apply(NEW), apply(OLD))]
