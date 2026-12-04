"""Words from Django itself that its Kiswahili translation leaves in English (e.g. "3 months" in "3 months ago").

Listed here so `makemessages` keeps them in our catalogs, where locale/sw fills them in. Never imported."""
from django.utils.translation import ngettext_lazy

TIMESINCE = [
    ngettext_lazy("%(num)d year", "%(num)d years", "num"),
    ngettext_lazy("%(num)d month", "%(num)d months", "num"),
    ngettext_lazy("%(num)d week", "%(num)d weeks", "num"),
    ngettext_lazy("%(num)d day", "%(num)d days", "num"),
    ngettext_lazy("%(num)d hour", "%(num)d hours", "num"),
    ngettext_lazy("%(num)d minute", "%(num)d minutes", "num"),
]

# signup and password errors: shown on our own forms, so they must read well in every language
from django.utils.translation import gettext_lazy
FORM_ERRORS = [
    gettext_lazy("The two password fields didn’t match."),
    ngettext_lazy("This password is too short. It must contain at least %d character.",
                  "This password is too short. It must contain at least %d characters.", "%d"),
    gettext_lazy("This password is too common."),
    gettext_lazy("This password is entirely numeric."),
    gettext_lazy("The password is too similar to the %(verbose_name)s."),
    gettext_lazy("A user with that username already exists."),
    gettext_lazy("This field is required."),
    gettext_lazy("Enter a valid email address."),
]
