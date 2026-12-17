import threading
import time

from django.contrib.auth.base_user import BaseUserManager
from django.db import IntegrityError, OperationalError, connections, transaction

_FOUNDER_SLOT_LOCK = threading.RLock()


class FounderSlotBusyError(OperationalError):
    """Sanitized OperationalError raised when SQLite lock retries exhaust during Founder allocation."""

    pass


def _is_sqlite_lock_error(exc):
    msg = str(exc).lower()
    return "locked" in msg or "busy" in msg


class UserManager(BaseUserManager):
    """Manager for the User model (email login)."""

    def _allocate_founder_user(
        self,
        email,
        password=None,
        extra_fields=None,
        *,
        user_instance=None,
        preferred_slot=None,
    ):
        """
        Safely allocate Founder slot 1 or 2 without overwriting existing slots.

        Uses both an in-process RLock and database-level unique/check constraints
        with savepoint fallback and bounded lock-retry handling (without relying
        on SQLite no-op select_for_update()).
        Supports both manager creation and saving an unsaved User instance (e.g., Django Admin).
        """
        if user_instance is not None:
            email = self.normalize_email(user_instance.email)
            user_instance.email = email
            if preferred_slot is None:
                preferred_slot = getattr(user_instance, "founder_slot", None)
        else:
            email = self.normalize_email(email)

        if preferred_slot is not None and preferred_slot not in (1, 2):
            raise IntegrityError("Invalid Founder slot: must be 1 or 2.")

        max_attempts = 6
        last_exc = None
        db_alias = self.db

        for attempt in range(max_attempts):
            try:
                with _FOUNDER_SLOT_LOCK:
                    conn = connections[db_alias]
                    with transaction.atomic(using=db_alias):
                        if self.model.objects.using(db_alias).filter(email__iexact=email).exists():
                            raise IntegrityError("A user with this email address already exists.")

                        qs = self.model.objects.using(db_alias).filter(founder_slot__isnull=False)
                        if conn.features.has_select_for_update:
                            qs = qs.select_for_update()

                        occupied = set(qs.values_list("founder_slot", flat=True))
                        available_slots = [slot for slot in (1, 2) if slot not in occupied]
                        if not available_slots:
                            raise IntegrityError("All Founder slots (1 and 2) are already occupied.")

                        if preferred_slot in available_slots:
                            candidate_slots = [preferred_slot] + [
                                slot for slot in available_slots if slot != preferred_slot
                            ]
                        else:
                            candidate_slots = available_slots

                        for slot in candidate_slots:
                            if user_instance is not None:
                                target = user_instance
                                target.pk = None
                                target.founder_slot = slot
                            else:
                                candidate_fields = dict(extra_fields or {})
                                candidate_fields["founder_slot"] = slot
                                target = self.model(email=email, **candidate_fields)
                                target.set_password(password)

                            try:
                                with transaction.atomic(using=db_alias):
                                    target.save(using=db_alias)
                                return target
                            except IntegrityError as exc:
                                last_exc = exc
                                if user_instance is not None:
                                    user_instance.pk = None
                                if self.model.objects.using(db_alias).filter(email__iexact=email).exists():
                                    raise
                        raise last_exc
            except OperationalError as exc:
                last_exc = exc
                if not _is_sqlite_lock_error(exc):
                    raise
                if attempt == max_attempts - 1:
                    raise FounderSlotBusyError(
                        "Unable to allocate Founder account due to concurrent database contention. Please retry."
                    ) from exc
                time.sleep(0.05 * (attempt + 1))

        raise last_exc

    def allocate_and_save_founder(self, user_instance, *, preferred_slot=None):
        """
        Save an unsaved Founder User instance through the centralized slot allocator
        without creating a duplicate User object.
        """
        if getattr(user_instance, "pk", None) is not None:
            raise IntegrityError("Centralized slot allocation only applies to new Founder accounts.")
        return self._allocate_founder_user(
            email=user_instance.email,
            user_instance=user_instance,
            preferred_slot=preferred_slot,
        )

    _SUPPORTED_CREATE_ROLES = ("founder", "admin", "client")

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Email is required.")
        email = self.normalize_email(email)

        if "role" in extra_fields:
            role = extra_fields["role"]
            if role == "co_founder":
                raise ValueError("The 'co_founder' role is deprecated and cannot be created.")
            if role not in self._SUPPORTED_CREATE_ROLES:
                raise ValueError(
                    f"Unsupported user role: {role!r}. Allowed roles are 'founder', 'admin', and 'client'."
                )
        else:
            role = None

        if role in ("founder", "admin"):
            extra_fields.setdefault("is_staff", True)
        elif role == "client":
            extra_fields.setdefault("is_staff", False)

        if role == "founder":
            preferred_slot = extra_fields.pop("founder_slot", None)
            return self._allocate_founder_user(
                email=email,
                password=password,
                extra_fields=extra_fields,
                preferred_slot=preferred_slot,
            )

        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        extra_fields.setdefault("role", "admin")
        extra_fields.setdefault("restrictions", {})

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        return self.create_user(email, password, **extra_fields)
