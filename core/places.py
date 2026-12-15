"""Where a member lives: a country from our own list and one region field whose name follows the country.

Tanzania keeps its dropdown of regions (core/forms.py LOCATIONS) and the label "Mkoa". Every other country gets a text box
for the region only (County in Kenya, State in the US, Governorate in Oman, Emirate in the UAE, "Eneo" elsewhere), with a
short example under it. We never ask for a street or house: hiding where members live is part of keeping them safe.
Members, signup and the dashboard all store the region in Member.city and the country code in Member.country."""
import json

from django import forms
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from django.utils.translation import gettext as _, gettext_lazy as _l, pgettext_lazy

TZ = "TZ"

# grouped for the dropdown; the codes are ISO 3166 alpha-2, plus XX for "another country"
COUNTRY_GROUPS = [
    (_l("East Africa"), [
        ("TZ", _l("Tanzania")), ("KE", _l("Kenya")), ("UG", _l("Uganda")), ("RW", _l("Rwanda")), ("BI", _l("Burundi")),
        ("CD", _l("DR Congo")), ("SS", _l("South Sudan")), ("ET", _l("Ethiopia")), ("SO", _l("Somalia")),
        ("MZ", _l("Mozambique")), ("MW", _l("Malawi")), ("ZM", _l("Zambia")), ("KM", _l("Comoros"))]),
    (_l("Gulf"), [
        ("OM", _l("Oman")), ("AE", _l("United Arab Emirates")), ("SA", _l("Saudi Arabia")), ("QA", _l("Qatar")),
        ("KW", _l("Kuwait")), ("BH", _l("Bahrain"))]),
    (_l("Europe"), [
        ("GB", _l("United Kingdom")), ("DE", _l("Germany")), ("FR", _l("France")), ("NL", _l("Netherlands")),
        ("BE", _l("Belgium")), ("SE", _l("Sweden")), ("NO", _l("Norway")), ("DK", _l("Denmark")), ("IT", _l("Italy")),
        ("TR", _l("Turkey"))]),
    (_l("America"), [("US", _l("United States")), ("CA", _l("Canada"))]),
    (_l("Other countries"), [
        ("ZA", _l("South Africa")), ("EG", _l("Egypt")), ("NG", _l("Nigeria")), ("IN", _l("India")), ("PK", _l("Pakistan")),
        ("MY", _l("Malaysia")), ("CN", _l("China")), ("AU", _l("Australia")), ("XX", _l("Another country"))]),
]
COUNTRIES = [c for _g, items in COUNTRY_GROUPS for c in items]
COUNTRY_CODES = {code for code, _n in COUNTRIES}
_NAMES = dict(COUNTRIES)

# what the region is called in each country; anything not listed is the general "Eneo" (Region)
REGION_LABELS = {
    "TZ": pgettext_lazy("region of Tanzania", "Region"),
    "KE": pgettext_lazy("member place", "County"),
    "US": pgettext_lazy("member place", "State"),
    "OM": pgettext_lazy("member place", "Governorate"),
    "AE": pgettext_lazy("member place", "Emirate"),
}
REGION_LABEL = pgettext_lazy("member place", "Region")
# place names stay as they are in every language
EXAMPLES = {"KE": "Nairobi, Mombasa", "UG": "Kampala, Wakiso", "RW": "Kigali", "US": "Texas, New York", "CA": "Ontario, Alberta",
            "OM": "Muscat, Dhofar", "AE": "Dubai, Abu Dhabi", "SA": "Riyadh, Makkah", "QA": "Doha", "GB": "London, Birmingham"}
EXAMPLE = "Nairobi, Muscat, London"


def country_name(code):
    return str(_NAMES.get(code or TZ, code or ""))


def region_label(code):
    return str(REGION_LABELS.get(code or TZ, REGION_LABEL))


def region_example(code):
    return EXAMPLES.get(code, EXAMPLE)


def region_hint(code):
    if (code or TZ) == TZ: return ""
    return _("e.g. %(examples)s. Only the region, not your street or house.") % {"examples": region_example(code)}


def country_choices(blank=None):
    """For a <select>: grouped countries, optionally after a blank "all countries" option."""
    groups = [(str(g), [(c, str(n)) for c, n in items]) for g, items in COUNTRY_GROUPS]
    return ([("", blank)] if blank else []) + groups


class RegionWidget(forms.Widget):
    """Two controls with the same name: the Tanzania regions dropdown and a text box. Only the one for the chosen country is
    enabled (static/js/places.js switches them, and renames the label, when the country changes), so only one is sent."""
    country = TZ

    def __init__(self, attrs=None, country_field="country"):
        super().__init__(attrs)
        self.country_field = country_field

    def value_from_datadict(self, data, files, name):
        vals = [v for v in (data.getlist(name) if hasattr(data, "getlist") else [data.get(name)]) if v is not None]
        if not vals: return None
        if len(vals) == 1: return vals[0]
        from .forms import LOCATIONS   # both were sent (no JavaScript): keep the one that fits the chosen country
        if (data.get(self.country_field) or TZ) == TZ: return next((v for v in vals if v in LOCATIONS), vals[0])
        return next((v for v in reversed(vals) if v.strip()), "")

    def value_omitted_from_data(self, data, files, name):
        return name not in data

    def render(self, name, value, attrs=None, renderer=None):
        from .forms import LOCATIONS
        attrs = self.build_attrs(self.attrs, attrs)
        base_id, tz, value = attrs.get("id", ""), self.country == TZ, value or ""
        off = mark_safe(' disabled style="display:none"')
        opts = mark_safe("".join(format_html('<option value="{}"{}>{}</option>', c, mark_safe(" selected") if c == value else "", c)
                                 for c in LOCATIONS))
        sel = format_html('<select name="{}" id="{}" data-region-tz{}>{}</select>', name, base_id if tz else base_id + "_tz",
                          "" if tz else off, opts)
        txt = format_html('<input type="text" name="{}" id="{}" value="{}" maxlength="60" autocomplete="off" placeholder="{}" data-region-text{}>',
                          name, base_id + "_text" if tz else base_id, "" if tz else value, _("e.g. %(examples)s") % {"examples": region_example(self.country)},
                          off if tz else "")
        labels = {c: region_label(c) for c in REGION_LABELS} | {"*": str(REGION_LABEL)}
        hints = {c: region_hint(c) for c in COUNTRY_CODES if c != TZ}
        examples = {c: _("e.g. %(examples)s") % {"examples": region_example(c)} for c in COUNTRY_CODES if c != TZ}
        return format_html('<span class="rgn" data-region data-id="{}" data-country-field="{}" data-labels="{}" data-hints="{}" data-examples="{}">{}{}</span>',
                           base_id, self.country_field, json.dumps(labels), json.dumps(hints), json.dumps(examples), sel, txt)


class PlaceFormMixin:
    """Adds `country` and the region (`city`) to a form and checks them together.
    The region keeps the model's name `city` so the database, filters and locked-field approvals stay as they were."""
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        initial = getattr(getattr(self, "instance", None), "country", None) or self.initial.get("country") or TZ
        self.initial.setdefault("country", initial)
        country = (self.data.get(self.add_prefix("country")) if self.is_bound else None) or self.initial.get("country") or TZ
        if country not in COUNTRY_CODES: country = TZ
        # not sent at all (an older form, a script): the member keeps the country they had, new people get Tanzania
        self.fields["country"] = forms.ChoiceField(choices=country_choices(), label=_l("Country"), initial=initial, required=False,
                                                   widget=forms.Select(attrs={"data-country": ""}))
        widget = RegionWidget(country_field=self.add_prefix("country"))
        widget.country = country
        empty = _l("Choose your region from the list.") if country == TZ else _("Write your %(region)s.") % {"region": region_label(country)}
        self.fields["city"] = forms.CharField(max_length=60, label=region_label(country), widget=widget, error_messages={"required": empty})
        # the country sits just before the region wherever the form is shown field by field
        order = [f for f in self.fields if f != "country"]
        if "city" in order: order.insert(order.index("city"), "country"); self.order_fields(order)

    def clean(self):
        d = super().clean()
        if "city" not in self.fields: return d   # e.g. a profile-wizard step without the place
        country = d["country"] = d.get("country") or self.initial.get("country") or TZ
        city = (d.get("city") or "").strip()
        if "city" in self.errors: return d
        from .forms import LOCATIONS
        if country == TZ:
            match = next((l for l in LOCATIONS if l.lower() == city.lower()), None)
            if not match: self.add_error("city", _("Choose your region from the list."))
            else: d["city"] = match
        elif not city:
            self.add_error("city", _("Write your %(region)s.") % {"region": region_label(country)})
        else:
            d["city"] = " ".join(city.split())
        return d


def filter_place(qs, g, path=""):
    """Search filters: ?country=KE and ?city=<Tanzanian region>. The region list is Tanzania's, so it only applies
    when no other country is chosen."""
    country = g.get("country", "")
    if country in COUNTRY_CODES: qs = qs.filter(**{path + "country": country})
    if g.get("city") and country in ("", TZ): qs = qs.filter(**{path + "city": g["city"]})
    return qs


def country_code(text):
    """A code from a code or an English name (CSV import); blank or unknown means Tanzania."""
    t = (text or "").strip()
    if t.upper() in COUNTRY_CODES: return t.upper()
    return next((c for c, n in COUNTRIES if str(n).lower() == t.lower()), TZ)
