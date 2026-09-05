"""Tests for System 12: Security Layer."""

from __future__ import annotations

import pytest
import pytest_asyncio

from reva.security.schemas import (
    ActionCategory,
    AuditResult,
    GrantPermissionRequest,
)
from reva.security.service import SecurityService


@pytest_asyncio.fixture
async def security_service(tmp_path):
    """Create a SecurityService with temporary storage and key."""
    svc = SecurityService(
        db_path=str(tmp_path / "test_security.db"),
        key_path=str(tmp_path / "test_reva.key"),
    )
    await svc.initialize()
    yield svc
    await svc.close()


class TestEncryption:
    """Tests for Fernet AES encryption."""

    async def test_encrypt_decrypt_roundtrip(self, security_service):
        plaintext = "My secret API key: sk-12345"
        ciphertext = security_service.encrypt(plaintext)

        assert ciphertext != plaintext  # Should be encrypted
        assert len(ciphertext) > len(plaintext)

        decrypted = security_service.decrypt(ciphertext)
        assert decrypted == plaintext

    async def test_encrypt_different_each_time(self, security_service):
        """Fernet uses random IV, so same plaintext produces different ciphertexts."""
        plaintext = "same text"
        c1 = security_service.encrypt(plaintext)
        c2 = security_service.encrypt(plaintext)
        assert c1 != c2  # Different IVs

    async def test_encrypt_empty_string(self, security_service):
        ciphertext = security_service.encrypt("")
        decrypted = security_service.decrypt(ciphertext)
        assert decrypted == ""

    async def test_encrypt_unicode(self, security_service):
        plaintext = "こんにちは世界 🌍"
        ciphertext = security_service.encrypt(plaintext)
        decrypted = security_service.decrypt(ciphertext)
        assert decrypted == plaintext

    async def test_key_persistence(self, tmp_path):
        """Key should persist across service restarts."""
        key_path = str(tmp_path / "persistent.key")

        svc1 = SecurityService(
            db_path=str(tmp_path / "test1.db"), key_path=key_path
        )
        await svc1.initialize()
        ciphertext = svc1.encrypt("secret")
        await svc1.close()

        svc2 = SecurityService(
            db_path=str(tmp_path / "test2.db"), key_path=key_path
        )
        await svc2.initialize()
        decrypted = svc2.decrypt(ciphertext)
        assert decrypted == "secret"
        await svc2.close()


class TestPermissions:
    """Tests for permission gates."""

    async def test_no_permission_by_default(self, security_service):
        allowed = await security_service.check_permission("os_launch")
        assert allowed is False

    async def test_grant_permission(self, security_service):
        perm = await security_service.grant_permission(
            GrantPermissionRequest(action_category=ActionCategory.OS_LAUNCH)
        )
        assert perm.is_allowed is True
        assert perm.action_category == ActionCategory.OS_LAUNCH

        allowed = await security_service.check_permission("os_launch")
        assert allowed is True

    async def test_revoke_permission(self, security_service):
        await security_service.grant_permission(
            GrantPermissionRequest(action_category=ActionCategory.SCRIPT_RUN)
        )
        assert await security_service.check_permission("script_run") is True

        revoked = await security_service.revoke_permission("script_run")
        assert revoked is True
        assert await security_service.check_permission("script_run") is False

    async def test_revoke_nonexistent(self, security_service):
        revoked = await security_service.revoke_permission("nonexistent")
        assert revoked is False

    async def test_list_permissions(self, security_service):
        await security_service.grant_permission(
            GrantPermissionRequest(action_category=ActionCategory.OS_LAUNCH)
        )
        await security_service.grant_permission(
            GrantPermissionRequest(action_category=ActionCategory.BROWSER_NAV)
        )

        perms = await security_service.list_permissions()
        assert len(perms) == 2
        categories = {p.action_category for p in perms}
        assert ActionCategory.OS_LAUNCH in categories
        assert ActionCategory.BROWSER_NAV in categories

    async def test_grant_replaces_existing(self, security_service):
        """Granting the same category twice should replace, not duplicate."""
        await security_service.grant_permission(
            GrantPermissionRequest(action_category=ActionCategory.GIT_COMMIT)
        )
        await security_service.grant_permission(
            GrantPermissionRequest(action_category=ActionCategory.GIT_COMMIT)
        )

        perms = await security_service.list_permissions()
        git_perms = [p for p in perms if p.action_category == ActionCategory.GIT_COMMIT]
        assert len(git_perms) == 1


class TestAuditLog:
    """Tests for audit trail logging."""

    async def test_log_audit_entry(self, security_service):
        entry = await security_service.log_audit(
            action="file_access",
            category="file_delete",
            details="Attempted to delete config.py",
            result=AuditResult.DENIED,
        )

        assert entry.action == "file_access"
        assert entry.result == AuditResult.DENIED

    async def test_get_audit_log(self, security_service):
        for i in range(5):
            await security_service.log_audit(
                action=f"action_{i}",
                category="test",
                result=AuditResult.ALLOWED,
            )

        log = await security_service.get_audit_log(limit=3)
        assert len(log) == 3

    async def test_audit_from_permission_grant(self, security_service):
        """Granting a permission should auto-create an audit entry."""
        await security_service.grant_permission(
            GrantPermissionRequest(action_category=ActionCategory.OS_LAUNCH)
        )

        log = await security_service.get_audit_log()
        assert len(log) >= 1
        assert log[0].action == "grant_permission"


class TestSecurityStatus:
    """Tests for security status aggregation."""

    async def test_initial_status(self, security_service):
        status = await security_service.get_security_status()
        assert status.encryption_key_loaded is True
        assert status.active_permissions == 0
        assert status.total_audit_entries == 0

    async def test_status_reflects_permissions(self, security_service):
        await security_service.grant_permission(
            GrantPermissionRequest(action_category=ActionCategory.OS_LAUNCH)
        )
        await security_service.grant_permission(
            GrantPermissionRequest(action_category=ActionCategory.BROWSER_NAV)
        )

        status = await security_service.get_security_status()
        assert status.active_permissions == 2
        assert status.total_audit_entries >= 2  # grant actions produce audit entries
