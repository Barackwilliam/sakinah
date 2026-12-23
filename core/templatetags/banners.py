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
