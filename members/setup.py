"""Guided profile set-up: one short step at a time, in order.

The four first steps are required and cannot be skipped: together they bring the profile to 90% (search, messages and
calls open, and the free trial starts). The other four open after them and can be skipped: education (92%, packages
open), lifestyle, family and more photos. Each step says when it is done from the same
tests as the profile meter (members/data.py COMPLETION), and tells the page how much each part is worth, so the
percentage can climb live while the member types."""
from django.core.validators import MinLengthValidator
from django.utils import translation
from django.utils.translation import gettext_lazy as _l
from django.utils.text import format_lazy

from . import data
from .forms import MemberProfileForm, PreferencesForm


def _item(label):
    with translation.override(None):   # the meter's labels are compared untranslated
        return next((lab, t, r) for _s, lab, t, r in data.COMPLETION if str(lab) == label)


def weight(label):
    """How many percentage points one part of the meter is worth (members/data.py completion)."""
    rows = data.COMPLETION
    _lab, _t, req = _item(label)
    n = sum(1 for *_x, r in rows if r == req)
    return (data.ESSENTIAL_PCT if req else 100 - data.ESSENTIAL_PCT) / n


# key, title, tip, icon, fields, required fields, parts of the meter it fills: (label, rule for the live percentage)
# rules: ["all", fields] every field filled, ["any", fields] one of them, ["min", field, n] at least n characters,
#        ["photo"] a main photo, ["photos", n] n extra photos
STEPS = [
    ("photo", _l("Your profile photo"), _l("A clear, recent photo of you. You can cover your eyes with a mask if you prefer."),
     "camera", [], [], [("profile photo", ["photo"])]),
    ("faith", _l("Religion & values"), _l("Your faith and how you practise it matter most to people looking for a spouse here."),
     "moon", ["religion", "practice", "prayer", "values"], ["prayer"], [("religion & values", ["any", ["prayer", "values"]])]),
    ("about", _l("About you"), _l("A few sentences about who you are and the marriage you hope for."),
     "doc", ["bio", "goal"], ["bio"], [("about me", ["min", "bio", 40])]),
    ("partner", _l("Who you are looking for"), _l("The age and place you are looking for let us show you the right people."),
     "heart", ["pref_age_min", "pref_age_max", "pref_location", "pref_marital"], ["pref_age_min", "pref_age_max"],
     [("preferred age", ["all", ["pref_age_min", "pref_age_max"]]), ("preferred location", ["all", ["pref_location"]])]),
    ("career", _l("Education & work"), format_lazy(_l("This step takes your profile to {pct}%, which opens the packages."), pct=data.PACKAGES_PCT),
     "cap", ["education", "occupation", "workplace"], ["education", "occupation"], [("education", ["all", ["education"]])]),
    ("life", _l("Your lifestyle"), _l("Height, languages and what you enjoy help others find things in common."),
     "star", ["height_cm", "languages", "interests", "hobbies", "marital_status"], ["height_cm", "languages", "interests"],
     [("height", ["all", ["height_cm"]]), ("languages", ["all", ["languages"]]), ("interests", ["all", ["interests"]])]),
    ("family", _l("Your family"), _l("Families matter in a nikah: share a little about yours."),
     "home", ["father_status", "mother_status", "siblings", "family_type"], ["father_status", "mother_status", "family_type"],
     [("family background", ["any", ["father_status", "family_type"]])]),
    ("gallery", _l("More photos"), _l("Add at least 3 more photos. Profiles with several photos get far more interest."),
     "image", [], [], [("at least 3 more photos", ["photos", 3])]),
]
KEYS = [s[0] for s in STEPS]
REQUIRED = ("photo", "faith", "about", "partner")   # the 90% steps: no skipping
MINUTES = {"photo": 1, "faith": 1, "about": 2, "partner": 1, "career": 1, "life": 1, "family": 1, "gallery": 2}
EXTRA_PHOTOS = 3


def step(key):
    return next((s for s in STEPS if s[0] == key), None)


def optional(key):
    return key not in REQUIRED


def done(key, member):
    """A required step is done when its essential parts are filled; an optional one when all its parts are."""
    parts = [label for label, _rule in step(key)[6]]
    if not optional(key): parts = [label for label in parts if _item(label)[2]]
    return all(_item(label)[1](member) for label in parts)


def essentials_done(member):
    return all(done(k, member) for k in REQUIRED)


def current(member, skipped=()):
    """The step to do now: the first required one not done; after those, the first optional one neither done nor
    skipped (None when there is nothing left)."""
    return (next((k for k in REQUIRED if not done(k, member)), None)
            or next((k for k in KEYS if optional(k) and not done(k, member) and k not in skipped), None))


def reachable(key, member):
    """Required steps open in order; the optional ones open once the required ones are done."""
    if optional(key): return essentials_done(member)
    return done(key, member) or key == current(member)


def after(key, member, skipped=()):
    """Where to go after saving or skipping a step: the next optional step still to do, or the end."""
    if not essentials_done(member): return current(member)
    rest = KEYS[KEYS.index(key) + 1:]
    return next((k for k in rest if optional(k) and not done(k, member) and k not in skipped), None) or current(member, skipped)


def live(key, member, pct):
    """What the page needs to raise the percentage while the member fills this step in."""
    parts = [{"w": weight(label), "rule": rule} for label, rule in step(key)[6]]
    # parts typed into this page are added back live; photo parts stay counted as they are (uploads reload the page)
    base = pct - sum(p["w"] for (label, rule), p in zip(step(key)[6], parts) if not rule[0].startswith("photo") and _item(label)[1](member))
    return {"base": base, "parts": parts, "essential": data.ESSENTIAL_PCT, "packages": data.PACKAGES_PCT}


def step_form(key, member, post=None):
    s = step(key)
    if not s or not s[4]: return None
    form = (PreferencesForm if key == "partner" else MemberProfileForm)(post, instance=member)
    form.fields = {k: v for k, v in form.fields.items() if k in s[4]}
    for k in s[5]: form.fields[k].required = True
    if "prayer" in form.fields:
        form.fields["prayer"].label = _l("Do you pray? How often?")
        form.fields["prayer"].widget.attrs["placeholder"] = _l("e.g. Five times a day")
    if "bio" in form.fields:
        form.fields["bio"].validators.append(MinLengthValidator(40, _l("Write at least 40 characters, about two short sentences.")))
        form.fields["bio"].widget.attrs["minlength"] = 40
        form.fields["bio"].help_text = _l("Write at least 40 characters, about two short sentences.")
    return form
