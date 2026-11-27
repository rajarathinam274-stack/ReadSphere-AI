"""Unit tests for ReadSphere AI core security, RBAC, config, and rights policy."""

from __future__ import annotations

import os
import unittest
from datetime import UTC, datetime, timedelta

from app.core.config import get_settings
from app.security.passwords import hash_password, verify_password
from app.security.rbac import UserRole, has_permission
from app.security.tokens import TokenError, create_access_token, decode_access_token
from app.services.rights_policy import RightsOperation, VerificationStatus, evaluate_rights


class PasswordSecurityTests(unittest.TestCase):
    def test_hash_and_verify_roundtrip(self) -> None:
        encoded = hash_password("CorrectHorseBatteryStaple!", iterations=10_000)
        self.assertTrue(encoded.startswith("pbkdf2_sha256$10000$"))
        self.assertTrue(verify_password("CorrectHorseBatteryStaple!", encoded))
        self.assertFalse(verify_password("wrong-password", encoded))

    def test_unique_salts_for_identical_passwords(self) -> None:
        h1 = hash_password("SamePassword123", iterations=10_000)
        h2 = hash_password("SamePassword123", iterations=10_000)
        self.assertNotEqual(h1, h2)

    def test_rejects_short_password_and_malformed_hash(self) -> None:
        with self.assertRaises(ValueError):
            hash_password("short")
        self.assertFalse(verify_password("anything123", "not-a-valid-hash"))


class TokenTests(unittest.TestCase):
    def test_create_and_decode_valid_token(self) -> None:
        now = datetime(2026, 11, 26, 12, 0, tzinfo=UTC)
        token, jti, expires_at = create_access_token(
            subject="user-123",
            role="reader",
            secret_key="unit-test-secret-key-at-least-32-chars",
            expires_minutes=30,
            now=now,
        )
        self.assertEqual(expires_at, now + timedelta(minutes=30))
        payload = decode_access_token(
            token,
            secret_key="unit-test-secret-key-at-least-32-chars",
            now=now + timedelta(minutes=5),
        )
        self.assertEqual(payload["sub"], "user-123")
        self.assertEqual(payload["role"], "reader")
        self.assertEqual(payload["jti"], jti)

    def test_rejects_tampered_or_expired_token(self) -> None:
        now = datetime(2026, 11, 26, 12, 0, tzinfo=UTC)
        token, _, _ = create_access_token(
            subject="user-123",
            role="reader",
            secret_key="unit-test-secret-key-at-least-32-chars",
            expires_minutes=15,
            now=now,
        )
        with self.assertRaises(TokenError):
            decode_access_token(token, secret_key="wrong-secret-key-at-least-32-chars", now=now)

        with self.assertRaises(TokenError):
            decode_access_token(
                token,
                secret_key="unit-test-secret-key-at-least-32-chars",
                now=now + timedelta(minutes=16),
            )


class RbacTests(unittest.TestCase):
    def test_role_permissions(self) -> None:
        self.assertTrue(has_permission(UserRole.READER, "catalogue:read"))
        self.assertFalse(has_permission(UserRole.READER, "catalogue:write"))
        self.assertFalse(has_permission(UserRole.READER, "rights:manage"))
        self.assertTrue(has_permission(UserRole.RESEARCHER, "research:multi_book"))
        self.assertTrue(has_permission(UserRole.LIBRARIAN, "catalogue:write"))
        self.assertTrue(has_permission(UserRole.LIBRARIAN, "rights:manage"))
        self.assertFalse(has_permission(UserRole.LIBRARIAN, "users:manage_roles"))
        self.assertTrue(has_permission(UserRole.ADMIN, "users:manage_roles"))
        self.assertFalse(has_permission("unknown_role", "catalogue:read"))


class ContentRightsPolicyTests(unittest.TestCase):
    def test_metadata_allowed_while_pending_but_full_text_blocked(self) -> None:
        meta_decision = evaluate_rights(
            verification_status=VerificationStatus.PENDING,
            operation=RightsOperation.METADATA,
            allow_metadata=True,
            allow_storage=True,
            allow_local_processing=True,
            allow_external_llm=False,
            allow_derivatives=True,
            allow_display=True,
            allow_redistribution=False,
            allow_model_training=False,
        )
        self.assertTrue(meta_decision.allowed)

        display_decision = evaluate_rights(
            verification_status=VerificationStatus.PENDING,
            operation=RightsOperation.DISPLAY,
            allow_metadata=True,
            allow_storage=True,
            allow_local_processing=True,
            allow_external_llm=False,
            allow_derivatives=True,
            allow_display=True,
            allow_redistribution=False,
            allow_model_training=False,
        )
        self.assertFalse(display_decision.allowed)

    def test_verified_rights_respect_per_operation_flags(self) -> None:
        llm_decision = evaluate_rights(
            verification_status=VerificationStatus.VERIFIED,
            operation=RightsOperation.EXTERNAL_LLM,
            allow_metadata=True,
            allow_storage=True,
            allow_local_processing=True,
            allow_external_llm=False,
            allow_derivatives=True,
            allow_display=True,
            allow_redistribution=False,
            allow_model_training=False,
        )
        self.assertFalse(llm_decision.allowed)

        local_decision = evaluate_rights(
            verification_status=VerificationStatus.VERIFIED,
            operation=RightsOperation.LOCAL_PROCESSING,
            allow_metadata=True,
            allow_storage=True,
            allow_local_processing=True,
            allow_external_llm=False,
            allow_derivatives=True,
            allow_display=True,
            allow_redistribution=False,
            allow_model_training=False,
        )
        self.assertTrue(local_decision.allowed)

    def test_revoked_rights_block_everything(self) -> None:
        decision = evaluate_rights(
            verification_status=VerificationStatus.REVOKED,
            operation=RightsOperation.METADATA,
            allow_metadata=True,
            allow_storage=True,
            allow_local_processing=True,
            allow_external_llm=True,
            allow_derivatives=True,
            allow_display=True,
            allow_redistribution=True,
            allow_model_training=False,
        )
        self.assertFalse(decision.allowed)

    def test_expired_edition_blocks_display_but_keeps_metadata(self) -> None:
        now = datetime(2026, 11, 26, 12, 0, tzinfo=UTC)
        expired_at = now - timedelta(hours=1)
        display_decision = evaluate_rights(
            verification_status=VerificationStatus.VERIFIED,
            operation=RightsOperation.DISPLAY,
            allow_metadata=True,
            allow_storage=True,
            allow_local_processing=True,
            allow_external_llm=False,
            allow_derivatives=True,
            allow_display=True,
            allow_redistribution=False,
            allow_model_training=False,
            access_expires_at=expired_at,
            now=now,
        )
        self.assertFalse(display_decision.allowed)
        self.assertIn("ended", display_decision.reason)

        meta_decision = evaluate_rights(
            verification_status=VerificationStatus.VERIFIED,
            operation=RightsOperation.METADATA,
            allow_metadata=True,
            allow_storage=True,
            allow_local_processing=True,
            allow_external_llm=False,
            allow_derivatives=True,
            allow_display=True,
            allow_redistribution=False,
            allow_model_training=False,
            access_expires_at=expired_at,
            now=now,
        )
        self.assertTrue(meta_decision.allowed)


class ConfigTests(unittest.TestCase):
    def test_production_rejects_default_secret(self) -> None:
        old_env = os.environ.get("APP_ENV")
        old_secret = os.environ.get("SECRET_KEY")
        try:
            get_settings.cache_clear()
            os.environ["APP_ENV"] = "production"
            os.environ["SECRET_KEY"] = "CHANGE_ME_LOCAL_DEV_SECRET_AT_LEAST_32_CHARS"
            with self.assertRaises(ValueError):
                get_settings()
        finally:
            if old_env is None:
                os.environ.pop("APP_ENV", None)
            else:
                os.environ["APP_ENV"] = old_env
            if old_secret is None:
                os.environ.pop("SECRET_KEY", None)
            else:
                os.environ["SECRET_KEY"] = old_secret
            get_settings.cache_clear()


if __name__ == "__main__":
    unittest.main()
