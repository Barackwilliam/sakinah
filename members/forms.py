from django.utils.translation import gettext_lazy as _l
from django.utils.translation import gettext as _, ngettext
from django import forms
from core.faces import HideFaceMixin
from core.profile_changes import LockedFieldsMixin
from core.forms import ProfileForm, check_birth_date
from core.places import PlaceFormMixin
from core.models import Member, Payment, Plan, SupportTicket

class MemberProfileForm(LockedFieldsMixin, ProfileForm):
    """The public profile form plus the member-area extras (headline, religiosity, interests, lifestyle)."""
    SECTIONS = [
        (_l("Basic information"), "user", ["name", "age", "gender", "country", "city", "origin", "headline"]),
        (_l("About me"), "doc", ["bio", "goal"]),
        (_l("Interests & lifestyle"), "star", ["interests", "lifestyle"]),
        (_l("Quick info"), "people", ["height_cm", "body_type", "languages", "marital_status", "smokes", "drinks"]),
        (_l("Education & career"), "cap", ["education", "occupation", "workplace", "income_range"]),
        (_l("Lifestyle"), "heart-o", ["willing_to_relocate", "food_preference", "hobbies", "exercise"]),
        (_l("Religion & values"), "pray", ["religion", "practice", "prayer", "hijab", "quran_reading", "values"]),
        (_l("Family background"), "home", ["father_status", "mother_status", "siblings", "family_type", "family_location", "about_family"]),
        (_l("Contact"), "phone", ["phone", "whatsapp_ok"]),
    ]
    class Meta(ProfileForm.Meta):
        fields = [f for f in ProfileForm.Meta.fields if f != "photo" and not f.startswith("pref_")] + ["headline", "practice", "interests", "lifestyle"]

class PhotoForm(HideFaceMixin, forms.Form):
    face_field = "image"
    image = forms.ImageField()
    def __init__(self, *a, hide_face=False, **kw):
        super().__init__(*a, **kw); self.add_hide_face(hide_face)

class PreferencesForm(forms.ModelForm):
    class Meta:
        model = Member
        fields = ["pref_age_min", "pref_age_max", "pref_location", "pref_education", "pref_marital", "pref_prayer", "pref_occupation",
                  "pref_values", "pref_relocate", "pref_more"]
        labels = {"pref_age_min": _l("Preferred age from"), "pref_age_max": "to", "pref_location": _l("Preferred Location"), "pref_education": _l("Preferred Education Level"),
                  "pref_marital": _l("Preferred Marital Status"), "pref_prayer": _l("Religious Practice"), "pref_occupation": _l("Preferred occupation"),
                  "pref_values": _l("Values"), "pref_relocate": _l("Partner willing to relocate"), "pref_more": _l("Additional preferences")}

class PrivacyForm(forms.ModelForm):
    class Meta:
        model = Member
        fields = ["profile_visibility", "photo_visibility", "show_online", "show_age", "location_display", "allow_messages_from", "show_in_search"]

class AccountForm(LockedFieldsMixin, PlaceFormMixin, HideFaceMixin, forms.ModelForm):
    email = forms.EmailField()
    class Meta:
        model = Member
        fields = ["name", "birth_date", "gender", "country", "city", "photo"]
        labels = {"name": _l("Full Name"), "birth_date": _l("Date of Birth")}
        widgets = {"birth_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d")}
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        if self.instance.user_id: self.fields["email"].initial = self.instance.user.email
        self.fields["photo"].required = False
        self.add_hide_face(self.instance.hide_face)
    def clean_birth_date(self): return check_birth_date(self.cleaned_data.get("birth_date"))
    def clean_email(self):
        from django.contrib.auth.models import User
        e = self.cleaned_data["email"].lower()
        if User.objects.filter(email__iexact=e).exclude(pk=self.instance.user_id).exists(): raise forms.ValidationError(_("Another account uses this email."))
        return e
    def save(self, commit=True):
        self.instance.hide_face = self.cleaned_data.get("hide_face", False)   # the switch is remembered for later uploads too
        m = super().save(commit)
        if self.instance.user_id:
            self.instance.user.email = self.cleaned_data["email"]; self.instance.user.save(update_fields=["email"])
        return m

class ProfileSettingsForm(LockedFieldsMixin, forms.ModelForm):
    class Meta:
        model = Member
        fields = ["headline", "bio", "education", "occupation", "marital_status"]
        labels = {"bio": _l("About Me"), "occupation": _l("Profession")}
        widgets = {"bio": forms.Textarea(attrs={"rows": 3})}

class NotifyForm(forms.ModelForm):
    class Meta:
        model = Member
        fields = ["notify_messages", "notify_likes", "notify_matches", "notify_events", "notify_system"]

class SettingsPrefsForm(forms.ModelForm):
    """The short preferences card on the Settings page; the full list lives under My Profile > Preferences."""
    class Meta:
        model = Member
        fields = ["pref_age_min", "pref_age_max", "pref_location", "pref_education", "pref_marital", "pref_prayer"]
    def clean(self):
        d = super().clean()
        lo, hi = d.get("pref_age_min"), d.get("pref_age_max")
        if lo and hi and lo > hi: self.add_error("pref_age_max", _("Must be greater than the minimum age."))
        return d

class AppearanceForm(forms.ModelForm):
    class Meta:
        model = Member
        fields = ["ui_language", "ui_theme"]

class TicketForm(forms.ModelForm):
    class Meta:
        model = SupportTicket
        fields = ["subject", "message", "attachment"]
        widgets = {"message": forms.Textarea(attrs={"rows": 4})}

class VerificationForm(forms.ModelForm):
    """Asking for the Verified Member badge: which ID, a photo of it, and an optional note. Saved as a verification ticket."""
    ID_TYPES = [("nida", _l("National ID (NIDA)")), ("passport", _l("Passport")), ("licence", _l("Driving licence")), ("other", _l("Other official ID"))]
    OK_EXT = (".jpg", ".jpeg", ".png", ".webp", ".heic", ".heif", ".pdf")
    MAX_MB = 10
    use_required_attribute = False     # the file box is hidden behind a big tap area; the server says what is missing
    id_type = forms.ChoiceField(choices=ID_TYPES, initial="nida", widget=forms.RadioSelect, label=_l("Type of ID"))
    class Meta:
        model = SupportTicket
        fields = ["attachment", "message"]
        labels = {"attachment": _l("Photo of your ID"), "message": _l("Note for our team (optional)")}
        widgets = {"message": forms.Textarea(attrs={"rows": 3}),
                   "attachment": forms.ClearableFileInput(attrs={"accept": "image/*,.pdf,.heic,.heif"})}
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.fields["attachment"].required = True
        self.fields["message"].required = False
    def clean_message(self):
        return self.cleaned_data.get("message", "").strip() or _("Please verify my profile")
    def clean_attachment(self):
        f = self.cleaned_data.get("attachment")
        if not f: raise forms.ValidationError(_("Attach a photo of your ID so we can verify you."))
        if not f.name.lower().endswith(self.OK_EXT): raise forms.ValidationError(_("Send a photo (JPG, PNG, WEBP, HEIC) or a PDF."))
        if f.size > self.MAX_MB * 1024 * 1024: raise forms.ValidationError(_("The file is too large. The limit is %(mb)s MB.") % {"mb": self.MAX_MB})
        return f
    def save(self, commit=True):
        t = super().save(commit=False)
        t.subject = "%s: %s" % (_("Please verify my profile"), dict(self.ID_TYPES)[self.cleaned_data["id_type"]])
        if commit: t.save()
        return t

# how long to pay for: 0 means a single week (only for plans with a weekly price), otherwise months
LENGTHS = [(0, _l("1 week")), (1, _l("1 month")), (3, _l("3 months")), (6, _l("6 months")), (12, _l("12 months"))]

class PlanLengthMixin:
    def clean(self):
        d = super().clean()
        plan = d.get("plan")
        if plan is not None and d.get("months") == 0 and not plan.price_week:
            self.add_error("months", _("This plan can only be paid by the month."))
        return d
    def bill(self):
        """(months, weeks, amount) for the chosen plan and length."""
        d = self.cleaned_data
        if d["months"] == 0: return 0, 1, d["plan"].price_week
        return d["months"], 0, d["plan"].price * d["months"]

class PlanCheckoutForm(PlanLengthMixin, forms.Form):
    """Online payment with Pesapal: the member only chooses the plan and how long; Pesapal takes care of the rest."""
    plan = forms.ModelChoiceField(queryset=Plan.objects.filter(price__gt=0), label=_l("Plan"))
    months = forms.TypedChoiceField(coerce=int, choices=LENGTHS, initial=1, label=_l("How long"))
    def __init__(self, *a, plans=None, **kw): super().__init__(*a, **kw)

class PaymentRequestForm(PlanLengthMixin, forms.Form):
    plan = forms.ModelChoiceField(queryset=Plan.objects.filter(price__gt=0))
    months = forms.TypedChoiceField(coerce=int, choices=LENGTHS, initial=1, label=_l("How long"))
    gateway = forms.ChoiceField(choices=[(k, v) for k, v in Payment.GATEWAYS if k in ("mpesa", "mixx", "airtel", "bank")], label=_l("Paid with"))
    phone = forms.CharField(max_length=20, label=_l("Phone number used"))
    reference = forms.CharField(max_length=60, label=_l("Transaction reference"))
    def __init__(self, *a, plans=None, **kw): super().__init__(*a, **kw)
