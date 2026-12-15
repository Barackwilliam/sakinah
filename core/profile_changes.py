"""Locked profile details: once a member has filled in who they are (name, age, photo, city...), changing it waits for an
admin. Filling an empty field the first time saves at once, so a new member is never held up while building the profile.

A changed locked field is kept out of the save: the member keeps the old value (which everyone else goes on seeing),
and a ProfileChange row holds the new one until staff approve or reject it in the dashboard (Profile Changes)."""
from django import forms
from django.db.models.fields.files import FieldFile
from django.utils import timezone
from django.utils.translation import gettext as _, gettext_lazy as _l

# who the member is; partner preferences, interests and "about me" stay free to edit
LOCKED = ("name", "age", "birth_date", "gender", "country", "city", "religion", "marital_status", "occupation", "education", "phone", "photo")


def filled(value):
    if isinstance(value, FieldFile): return bool(value.name)
    return value not in (None, "", False)


def as_text(value):
    if value is None or value is False: return ""
    if isinstance(value, FieldFile): return value.name or ""
    return value.isoformat() if hasattr(value, "isoformat") else str(value)


LABELS = {"name": _l("Full Name"), "age": _l("Age"), "birth_date": _l("Date of Birth"), "gender": _l("Gender"), "country": _l("Country"), "city": _l("Location"),
          "religion": _l("Religion"), "marital_status": _l("Marital Status"), "occupation": _l("Occupation"), "education": _l("Education"),
          "phone": _l("Phone number"), "photo": _l("Profile photo")}


def label(field):
    return LABELS.get(field, field)


def shown(member_field, value):
    """A stored value as people read it (the choice label, not its code)."""
    from .models import Member
    f = Member._meta.get_field(member_field)
    if f.choices: return str(dict(f.flatchoices).get(value, value))
    return value


def pending_for(member):
    if member is None or not member.pk: return {}
    return {c.field: c for c in member.changes.filter(status="pending")}


def hold(member, field, new_value="", new_photo=None, reason="", old=None):
    """Record (or replace) the waiting change for one field. `old` is the value before the form touched the member."""
    from .models import ProfileChange
    old = as_text(getattr(member, field) if old is None else old)
    ch = ProfileChange.objects.filter(member=member, field=field, status="pending").first() or ProfileChange(member=member, field=field)
    ch.old_value, ch.new_value, ch.reason = old, new_value, reason[:300]
    if new_photo is not None:
        if hasattr(new_photo, "read"): ch.new_photo.save(getattr(new_photo, "name", "photo.jpg").rsplit("/", 1)[-1], new_photo, save=False)
        else: ch.new_photo = new_photo   # a file already stored (a gallery photo chosen as the main one)
    ch.created = timezone.now()
    ch.save()
    return ch


class LockedFieldsMixin:
    """For member ModelForms: locked fields that already had a value are not saved but sent for approval.
    After save(), form.held lists the field labels that are waiting."""
    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.held = []
        mine = [f for f in LOCKED if f in self.fields]
        if not mine: return
        self.fields["change_reason"] = forms.CharField(required=False, max_length=300, label=_l("Reason for the change"),
            widget=forms.TextInput(attrs={"placeholder": _l("e.g. I made a typing mistake in my name")}),
            help_text=_l("Changes to name, age, gender, city, religion, marital status, work, education, phone or photo are checked by our team before others see them."))
        waiting = pending_for(self.instance)
        for f in mine:
            note = []
            if filled(self.initial.get(f)): note.append(str(_l("Changes need admin approval.")))
            if f in waiting:
                ch = waiting[f]
                new = _("a new photo") if f == "photo" else (shown(f, ch.new_value) or _("(empty)"))
                note.append(_("Waiting for approval: %(new)s") % {"new": new})
            if note:   # shown under the field by members/_field.html and _hfield.html
                self.fields[f].locked_note = " ".join(note)
                self.fields[f].pending = f in waiting

    def save(self, commit=True):
        reason = self.cleaned_data.get("change_reason", "")
        for f in LOCKED:
            if f not in self.fields or f not in self.changed_data: continue
            old = self.initial.get(f)
            if not filled(old): continue                     # filling it in for the first time: saved straight away
            new = self.cleaned_data.get(f)
            if f == "photo":
                hold(self.instance, f, new_photo=new if filled(new) or hasattr(new, "read") else "", reason=reason, old=old)
            else:
                hold(self.instance, f, new_value=as_text(new), reason=reason, old=old)
            setattr(self.instance, f, old)                   # the profile keeps the old value until approval
            self.held.append(str(label(f)))
        return super().save(commit)


# country and region are one answer: approving or rejecting one does the same to the other, so a profile never ends up
# with a Kenyan county under Tanzania (or the other way round)
PAIRED = {"country": "city", "city": "country"}


def _still_pending(change):
    return type(change).objects.filter(pk=change.pk, status="pending").exists()


def _partner(change):
    other = PAIRED.get(change.field)
    return other and change.member.changes.filter(field=other, status="pending").exclude(pk=change.pk).first()


def apply(change, by):
    """Approve: put the new value on the profile."""
    if not _still_pending(change): return   # already closed with its partner in the same batch
    partner = _partner(change)
    _apply(change, by)
    if partner: _apply(partner, by)


def _apply(change, by):
    m = change.member
    if change.field == "photo":
        old = m.photo.name if m.photo else ""
        if change.new_photo:
            m.photo = change.new_photo.name
            twin = m.photos.filter(image=change.new_photo.name).first()   # a gallery photo chosen as the main one: swap
            if twin:
                if old: twin.image = old; twin.save(update_fields=["image"])
                else: twin.delete()
        else:                                                             # the main photo removed: the next one moves up
            nxt = m.photos.first()
            m.photo = nxt.image.name if nxt else ""
            if nxt: nxt.delete()
    else:
        f = type(m)._meta.get_field(change.field)
        setattr(m, change.field, f.to_python(change.new_value) if change.new_value != "" else ("" if not f.null else None))
    m.save()
    _close(change, "approved", by)


def reject(change, by, note=""):
    if not _still_pending(change): return
    partner = _partner(change)
    _close(change, "rejected", by, note)
    if partner: _close(partner, "rejected", by, note)


def _close(change, status, by, note=""):
    from .models import Notification
    from django.urls import reverse
    change.status, change.reviewed_by, change.reviewed_at, change.note = status, by, timezone.now(), note[:300]
    change.save(update_fields=["status", "reviewed_by", "reviewed_at", "note"])
    if change.member.user_id:
        what = label(change.field)
        if status == "approved":
            title, body = _("Your profile change was approved"), _("%(what)s has been updated on your profile.") % {"what": what}
        else:
            title = _("Your profile change was not approved")
            body = _("%(what)s was not changed.") % {"what": what} + (" " + _("Reason: %(note)s") % {"note": note} if note else "")
        Notification.objects.create(user=change.member.user, title=title, body=body, link=reverse("m_profile_edit"))
