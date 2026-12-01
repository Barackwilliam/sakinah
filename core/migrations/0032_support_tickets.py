"""Tickets anyone can open (with or without an account): contact details, a private link, a conversation, more statuses."""
import secrets
import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models

import core.models


def fill(apps, schema_editor):
    Ticket, Reply = apps.get_model("core", "SupportTicket"), apps.get_model("core", "TicketReply")
    for t in Ticket.objects.all():
        t.token = secrets.token_urlsafe(18)
        t.save(update_fields=["token"])
        if t.reply:   # the old single answer becomes the first message from the team
            r = Reply.objects.create(ticket=t, staff=True, body=t.reply)
            Reply.objects.filter(pk=r.pk).update(created=t.replied_at or t.created)


class Migration(migrations.Migration):
    dependencies = [("core", "0031_higher_test_prices"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.AddField("supportticket", "name", models.CharField(blank=True, max_length=100, verbose_name="Full name")),
        migrations.AddField("supportticket", "email", models.EmailField(blank=True, max_length=254, verbose_name="Email")),
        migrations.AddField("supportticket", "phone", models.CharField(blank=True, max_length=20, verbose_name="Phone number")),
        migrations.AddField("supportticket", "updated", models.DateTimeField(auto_now=True)),
        migrations.AddField("supportticket", "token", models.CharField(editable=False, max_length=32, null=True)),
        migrations.CreateModel(
            name="TicketReply",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("staff", models.BooleanField(default=False)),
                ("body", models.TextField(max_length=3000, verbose_name="Message")),
                ("attachment", models.FileField(blank=True, upload_to="support/", verbose_name="Attachment")),
                ("created", models.DateTimeField(auto_now_add=True)),
                ("ticket", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="replies", to="core.supportticket")),
                ("user", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="+", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ["created"]},
        ),
        migrations.RunPython(fill, migrations.RunPython.noop),
        migrations.AlterField("supportticket", "token", models.CharField(default=core.models._ticket_token, editable=False, max_length=32, unique=True)),
    ]
