"""Guided profile set-up: one short step at a time, the essentials first.

The four essential steps bring the profile to 80% (search, messages and calls open, and the free trial starts); the
career step takes it to 85% (packages open). Optional steps can be skipped and filled in later from Edit Profile.
Each step says when it is done from the same tests as the profile meter (members/data.py COMPLETION)."""
from django.core.validators import MinLengthValidator
from django.utils import translation
from django.utils.translation import gettext_lazy as _l

from . import data
from .forms import MemberProfileForm, PreferencesForm


def _done(label):
    with translation.override(None):   # the meter's labels are compared untranslated
        test = next(t for _s, lab, t, _r in data.COMPLETION if str(lab) == label)
    return lambda m: bool(test(m))


# key, title, tip, icon, fields, essential, done(member)
STEPS = [
    ("photo", _l("Your profile photo"), _l("A clear, recent photo of you. You can cover your eyes with a mask if you prefer."),
     "camera", [], True, lambda m: bool(m.photo)),
    ("faith", _l("Religion & values"), _l("Your faith and how you practise it matter most to people looking for a spouse here."),
     "moon", ["religion", "practice", "prayer", "values"], True, _done("religion & values")),
    ("about", _l("About you"), _l("A few sentences about who you are and the marriage you hope for."),
     "doc", ["bio", "goal"], True, _done("about me")),
    ("partner", _l("Who you are looking for"), _l("The age you are looking for lets us show you the right people."),
     "heart", ["pref_age_min", "pref_age_max", "pref_location", "pref_marital"], True, _done("preferred age")),
    ("career", _l("Education & work"), _l("This step takes your profile to 85%, which opens the packages."),
     "cap", ["education", "occupation", "workplace"], False, _done("education")),
    ("life", _l("Your lifestyle"), _l("Height, languages and what you enjoy help others find things in common."),
     "star", ["height_cm", "languages", "marital_status", "interests", "hobbies"], False,
     lambda m: all(f(m) for f in (_done("height"), _done("languages"), _done("interests")))),
    ("family", _l("Your family"), _l("Families matter in a nikah: share a little about yours."),
     "home", ["father_status", "mother_status", "siblings", "family_type"], False, _done("family background")),
    ("gallery", _l("More photos"), _l("Profiles with 3 or more extra photos get far more interest."),
     "image", [], False, _done("at least 3 more photos")),
]
KEYS = [s[0] for s in STEPS]
REQUIRED_HERE = {"prayer", "bio", "pref_age_min", "pref_age_max"}   # what makes an essential step count as done


def step(key):
    return next((s for s in STEPS if s[0] == key), None)


def next_key(member, after=None, skipped=()):
    """The step to show next: essentials first, then optional ones not done or skipped, in order."""
    start = KEYS.index(after) + 1 if after in KEYS else 0
    order = STEPS[start:] + (STEPS[:start] if after else [])
    for s in order:
        if s[5] and not s[6](member): return s[0]
    for s in order:
        if not s[6](member) and s[0] not in skipped: return s[0]
    return None


def step_form(key, member, post=None):
    s = step(key)
    if not s or not s[4]: return None
    pref = key == "partner"
    form = (PreferencesForm if pref else MemberProfileForm)(post, instance=member)
    form.fields = {k: v for k, v in form.fields.items() if k in s[4]}
    for k, f in form.fields.items():
        if k in REQUIRED_HERE: f.required = True
    if "prayer" in form.fields:
        form.fields["prayer"].label = _l("Do you pray? How often?")
        form.fields["prayer"].widget.attrs["placeholder"] = _l("e.g. Five times a day")
    if "bio" in form.fields:
        form.fields["bio"].validators.append(MinLengthValidator(40, _l("Write at least 40 characters, about two short sentences.")))
    return form
