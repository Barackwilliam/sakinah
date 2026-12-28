"""{% banner "home" %}: one live banner for that place, taking turns at random; the view is counted.
Several places can share one spot: {% banner "home" "home_week" %} picks among the banners booked for either.
A banner already paid for keeps showing until it ends, even after its place is switched off for new bookings."""
import random
from datetime import date
from django import template
from django.db.models import F
from django.utils import timezone
from ..models import BannerOrder, BannerSlot

register = template.Library()


@register.inclusion_tag("partials/banner.html")
def banner(place, *more, invite=False):
    places = [place, *more]
    b = BannerOrder.objects.live().filter(slot__place__in=places).select_related("slot").order_by("?").first()
    if b is not None: BannerOrder.objects.filter(pk=b.pk).update(views=F("views") + 1)
    elif invite: invite = BannerSlot.objects.filter(place__in=places, active=True).exists()   # no "your banner here" for a closed place
    return {"b": b, "place": place, "invite": invite}


INVITES = 3   # "Advertise here" slides a home place shows while nobody has booked it

# Sakinah's own "Tangaza Nasi" banners (static/img/house-ads/, 1280 px wide): they take the place of the plain
# "Advertise here" slides and open the Advertise page. Paid banners always come first; while a place has paid banners
# and still has room, one of these (picked at random) slides after them. "until" hides a seasonal one after that day.
HOUSE_ADS = [
    # (place, picture, alt text (the picture is in Swahili), last day or None)
    ("home", "burudani-krismas.jpg", "Sakinah inawatakia Heri ya Krismas na Mwaka Mpya 2027: tangaza huduma za burudani za harusi", date(2027, 1, 15)),
    ("home", "honeymoon-krismas.jpg", "Sakinah inawatakia Heri ya Krismas na Mwaka Mpya 2027: tangaza huduma za honeymoon", date(2027, 1, 15)),
    ("home", "chakula-harusi.jpg", "Chakula wakati wa harusi: tangaza huduma za upishi na Sakinah", None),
    ("home_middle", "honeymoon-zawadi.jpg", "Sakinah inawatakia Heri ya Krismas na Mwaka Mpya 2027: tangaza huduma za honeymoon na mapumziko", date(2027, 1, 15)),
    ("home_middle", "urembo-mapambo.jpg", "Urembo na mapambo wakati wa harusi: tangaza huduma zako na Sakinah", None),
    ("home_bottom", "ukumbi-mwaka-mpya.jpg", "Sakinah inawatakia Heri ya Mwaka Mpya 2027: tangaza ukumbi wa harusi", date(2027, 1, 15)),
    ("home_bottom", "mapumziko-harusi.jpg", "Mapumziko baada ya harusi: tangaza huduma za honeymoon na Sakinah", None),
]


def house_ads(place, today=None):
    today = today or timezone.localdate()
    return [{"image": f"img/house-ads/{pic}", "alt": alt} for p, pic, alt, until in HOUSE_ADS if p == place and (until is None or today <= until)]


@register.inclusion_tag("partials/banner_slider.html", takes_context=True)
def banner_slider(context, place, *more):
    """{% banner_slider "home" "home_week" %}: a big sliding space on the home page. It shows every live banner booked for
    these places (they slide one after another, each view counted), plus an "Advertise here" slide while the place still
    has room; with no banner at all it slides through three "Advertise here" slides, so the empty space still sells itself.
    A place hidden in Dashboard > Banner Places shows nothing. Where HOUSE_ADS has pictures for the place, those
    stand in for the "Advertise here" slides."""
    places = [place, *more]
    banners = list(BannerOrder.objects.live().filter(slot__place__in=places).select_related("slot").order_by("?")[:8])
    if banners: BannerOrder.objects.filter(pk__in=[b.pk for b in banners]).update(views=F("views") + 1)
    slot = BannerSlot.objects.filter(place=place).first()
    room = bool(slot and slot.active and slot.free > 0)
    house = house_ads(place) if room else []                                      # a hidden or full place invites no one
    if house and banners: house = [random.choice(house)]
    invites = range(0) if house or not room else range(1, (1 if banners else INVITES) + 1)
    return {"banners": banners, "place": place, "house": house, "invites": invites, "slot": slot, "site": context.get("site"), "icons": context.get("icons")}
