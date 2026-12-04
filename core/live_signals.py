"""Send a live nudge (core/live.py) whenever a message, a call or a call set-up step is saved."""
from django.db.models.signals import post_save
from django.dispatch import receiver
from .live import push
from .models import Member, Message
from .models_calls import Call, CallSignal


@receiver(post_save, sender=Message)
def message_saved(sender, instance, created, **kwargs):
    if not created: return
    to_user = Member.objects.filter(pk=instance.to_id).values_list("user_id", flat=True).first()
    from_member = Member.objects.filter(user_id=instance.sender_id).values_list("pk", flat=True).first()
    push(to_user, t="msg", member=from_member, id=instance.pk)            # the person written to
    push(instance.sender_id, t="msg", member=instance.to_id, id=instance.pk, mine=True)   # the writer's other tabs and phones


@receiver(post_save, sender=Call)
def call_saved(sender, instance, created, **kwargs):
    for uid in (instance.caller_id, instance.callee_id):
        push(uid, t="call", id=instance.pk, status=instance.status)


@receiver(post_save, sender=CallSignal)
def signal_saved(sender, instance, created, **kwargs):
    if not created: return
    call = Call.objects.filter(pk=instance.call_id).values("caller_id", "callee_id").first()
    if call:
        other = call["callee_id"] if instance.sender_id == call["caller_id"] else call["caller_id"]
        push(other, t="sig", id=instance.call_id)


def seen(reader_member, other_user_id):
    """`reader_member` has just read what `other_user_id` wrote: their blue ticks can turn on at once."""
    if reader_member and other_user_id: push(other_user_id, t="seen", member=reader_member.pk)
