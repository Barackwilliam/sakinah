"""The client's advertising price list (Dec 2026). The old advert packages and the sidebar and member-dashboard banner
places are switched off, not deleted, so past orders keep their package and banners already paid finish their run.
New: Mikumi, Manyara, Ngorongoro and Gold packages, and Top / Middle / Bottom / one-week home page banners.
The data is written here, not imported from seed_data, so this migration keeps working when that file changes."""
from django.db import migrations

PACKAGES = [  # slug, name, price, days, photos, featured, home page, video, link, gold badge, features
    ("mikumi", "Mikumi", 20000, 30, 1, False, False, False, False, False,
     "One advert on Sakinah\nOne advert photo\nA description of your service\nShown on the adverts page\nAdvertiser's contact details"),
    ("manyara", "Manyara", 40000, 30, 3, False, False, False, True, False,
     "One advert\nUp to 3 photos\nA detailed description of your service\nShown on the adverts page\nWebsite or WhatsApp link\nStandard priority in the list"),
    ("ngorongoro", "Ngorongoro", 100000, 30, 5, True, True, True, True, False,
     "One Premium advert\nUp to 5 photos\nAdvert video\nShown above standard adverts\nFeatured badge\nWebsite and WhatsApp link\nPromotion in a special section of Sakinah"),
    ("gold", "Gold", 200000, 30, 10, True, True, True, True, True,
     "VIP advert\nUp to 10 photos\nAdvert video\nTop priority in the list\nFeatured Gold badge\nPromotion on the adverts page\nOne social media promotion\nAdvert visit statistics"),
]
PLACES = [  # place, name, description, price, days, banners at once
    ("home", "Top Homepage Banner", "A wide banner at the top of the home page, the first thing every visitor sees.", 250000, 30, 3),
    ("home_middle", "Middle Homepage Banner", "A wide banner in the middle of the home page.", 150000, 30, 3),
    ("home_bottom", "Bottom Homepage Banner", "A wide banner near the end of the home page.", 100000, 30, 3),
    ("home_week", "Homepage Banner - 1 Week", "A wide banner at the top of the home page for one week.", 50000, 7, 3),
]
OLD_PLACES = ["sidebar", "dashboard"]


def forwards(apps, schema_editor):
    AdPackage, BannerSlot = apps.get_model("core", "AdPackage"), apps.get_model("core", "BannerSlot")
    new = [p[0] for p in PACKAGES]
    AdPackage.objects.exclude(slug__in=new).update(active=False, popular=False)
    for i, (slug, name, price, days, photos, feat, home, video, link, gold, features) in enumerate(PACKAGES):
        AdPackage.objects.update_or_create(slug=slug, defaults=dict(
            name=name, tagline="", price=price, days=days, max_photos=photos, featured=feat, home_page=home, popular=False,
            video=video, link=link, gold_badge=gold, features=features, active=True, order=i))
    for i, (place, name, desc, price, days, n) in enumerate(PLACES):
        BannerSlot.objects.update_or_create(place=place, defaults=dict(name=name, description=desc, price=price, days=days,
                                                                       max_live=n, active=True, order=i))
    BannerSlot.objects.filter(place__in=OLD_PLACES).update(active=False, order=90)


class Migration(migrations.Migration):
    dependencies = [("core", "0041_ad_packages_video_link_photos")]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
