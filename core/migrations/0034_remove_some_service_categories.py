from django.db import migrations

REMOVED = ["property-land", "food-restaurants", "vehicles", "electronics", "jobs", "health"]


def remove_categories(apps, schema_editor):
    """Drop six general categories; any adverts in them move to "Other Services" so none are lost."""
    ServiceCategory = apps.get_model("core", "ServiceCategory")
    Advert = apps.get_model("core", "Advert")
    gone = ServiceCategory.objects.filter(slug__in=REMOVED)
    other = ServiceCategory.objects.filter(slug="other-services").first()
    if other:
        Advert.objects.filter(category__in=gone).update(category=other)
    gone.filter(adverts=None).delete()


class Migration(migrations.Migration):
    dependencies = [("core", "0033_support_ticket_fields")]
    operations = [migrations.RunPython(remove_categories, migrations.RunPython.noop)]
