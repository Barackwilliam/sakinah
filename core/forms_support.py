"""Forms for the support centre: open a ticket (anyone) and reply in its conversation."""
from django import forms
from django.utils.translation import gettext_lazy as _l
from .models import SupportTicket, TicketReply

MAX_FILE = 5 * 1024 * 1024
FILE_TYPES = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".pdf")


def check_file(f):
    if not f: return f
    if f.size > MAX_FILE: raise forms.ValidationError(_l("The file is too big. The limit is 5 MB."))
    if not f.name.lower().endswith(FILE_TYPES): raise forms.ValidationError(_l("Attach a picture (JPG, PNG, WEBP) or a PDF."))
    return f


class TicketForm(forms.ModelForm):
    website = forms.CharField(required=False, widget=forms.TextInput(attrs={"tabindex": "-1", "autocomplete": "off"}))   # left empty by people, filled by bots

    class Meta:
        model = SupportTicket
        fields = ["kind", "name", "email", "phone", "subject", "message", "attachment"]
        widgets = {"message": forms.Textarea(attrs={"rows": 6, "placeholder": _l("Tell us what happened, what you expected, and on which page.")}),
                   "subject": forms.TextInput(attrs={"placeholder": _l("A short title, e.g. I can't pay for Premium")}),
                   "name": forms.TextInput(attrs={"placeholder": _l("Your full name")}),
                   "email": forms.EmailInput(attrs={"placeholder": _l("you@example.com")}),
                   "phone": forms.TextInput(attrs={"placeholder": _l("e.g. 0712 345 678"), "inputmode": "tel"})}
        labels = {"kind": _l("What is it about?")}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["kind"].choices = SupportTicket.PUBLIC_KINDS
        self.fields["kind"].widget = forms.RadioSelect(choices=SupportTicket.PUBLIC_KINDS)
        self.signed_in = bool(user and user.is_authenticated)
        if self.signed_in:   # we already know who they are
            for f in ("name", "email", "phone"): del self.fields[f]
        else:
            self.fields["name"].required = True
            self.fields["email"].help_text = _l("Give an email or a phone number (or both) so we can answer you.")

    def clean_attachment(self): return check_file(self.cleaned_data.get("attachment"))

    def clean(self):
        d = super().clean()
        if not self.signed_in and not (d.get("email") or (d.get("phone") or "").strip()):
            self.add_error("email", _l("Give an email or a phone number so we can answer you."))
        return d


class ReplyForm(forms.ModelForm):
    class Meta:
        model = TicketReply
        fields = ["body", "attachment"]
        widgets = {"body": forms.Textarea(attrs={"rows": 4, "placeholder": _l("Write your reply...")})}
        labels = {"body": _l("Your reply")}

    def clean_attachment(self): return check_file(self.cleaned_data.get("attachment"))
