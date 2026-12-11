import secrets
from datetime import timedelta

from django.contrib.auth.hashers import make_password
from django.utils import timezone

RECOVERY_CODE_TTL_DAYS = 90


def new_recovery_code():
    code = secrets.token_urlsafe(24)
    recovery_hash = make_password(code)
    return code, {
        'recovery_hash': recovery_hash,
        'recovery_expires_at': timezone.now() + timedelta(days=RECOVERY_CODE_TTL_DAYS),
    }
