"""Django email backend that uses Brevo's HTTPS API."""
import json
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.mail.backends.base import BaseEmailBackend


class BrevoBackend(BaseEmailBackend):
    def send_messages(self, email_messages):
        sent = 0
        for message in email_messages:
            data = {
                "sender": {"name": "ApplyTrack", "email": message.from_email},
                "to": [{"email": address} for address in message.to],
                "subject": message.subject,
                "textContent": message.body,
            }
            request = Request(
                "https://api.brevo.com/v3/smtp/email",
                data=json.dumps(data).encode(),
                headers={"api-key": settings.BREVO_API_KEY, "content-type": "application/json"},
            )
            try:
                with urlopen(request, timeout=15):
                    sent += 1
            except OSError:  # includes Brevo's 4xx/5xx replies
                if not self.fail_silently:
                    raise
        return sent
