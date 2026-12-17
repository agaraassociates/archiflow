from rest_framework.throttling import AnonRateThrottle


class PasswordResetRateThrottle(AnonRateThrottle):
    """Rate throttle for unauthenticated password reset requests (default: 5/hour)."""

    scope = "password_reset"
    rate = "5/hour"
