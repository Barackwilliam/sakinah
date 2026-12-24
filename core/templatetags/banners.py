"""{% banner "home" %}: one live banner for that place, taking turns at random; the view is counted.
Several places can share one spot: {% banner "home" "home_week" %} picks among the banners booked for either.
A banner already paid for keeps showing until it ends, even after its place is switched off for new bookings."""
from django import template
from django.db.models import F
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


@register.inclusion_tag("partials/banner_slider.html", takes_context=True)
def banner_slider(context, place, *more):
    """{% banner_slider "home" "home_week" %}: a big sliding space on the home page. It shows every live banner booked for
    these places (they slide one after another, each view counted), plus an "Advertise here" slide while the place still
    has room; with no banner at all it slides through three "Advertise here" slides, so the empty space still sells itself.
    A place hidden in Dashboard > Banner Places shows nothing."""
    places = [place, *more]
    banners = list(BannerOrder.objects.live().filter(slot__place__in=places).select_related("slot").order_by("?")[:8])
    if banners: BannerOrder.objects.filter(pk__in=[b.pk for b in banners]).update(views=F("views") + 1)
    slot = BannerSlot.objects.filter(place=place).first()
    room = bool(slot and slot.active and slot.free > 0)
    invites = range(1, (1 if banners else INVITES) + 1) if room else range(0)   # a hidden or full place invites no one
    return {"banners": banners, "place": place, "invites": invites, "slot": slot, "site": context.get("site"), "icons": context.get("icons")}
