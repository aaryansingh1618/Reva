"""Pydantic schemas for System 12: Security Layer."""

from __future__ import annotations

from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class ActionCategory(str, Enum):
    """Categories of actions that require permission gates."""

    OS_LAUNCH = "os_launch"
    FILE_DELETE = "file_delete"
    SCRIPT_RUN = "script_run"
    GIT_COMMIT = "git_commit"
    BROWSER_NAV = "browser_nav"
    SYSTEM_SETTINGS = "system_settings"


class AuditResult(str, Enum):
    """Outcome of a security-gated action."""

    ALLOWED = "allowed"
    DENIED = "denied"
    ERROR = "error"


# ── Response Models ──────────────────────────────────


class Permission(BaseModel):
    """A permission grant for an action category."""

    id: str
    action_category: ActionCategory
    is_allowed: bool = True
    granted_at: datetime
    expires_at: datetime | None = None


class AuditEntry(BaseModel):
    """A single entry in the security audit log."""

    id: str
    action: str
    category: str
    details: str = ""
    result: AuditResult = AuditResult.ALLOWED
    timestamp: datetime


class SecurityStatus(BaseModel):
    """Overall security status summary."""

    encryption_key_loaded: bool = False
    active_permissions: int = 0
    total_audit_entries: int = 0
    recent_denials: int = 0


# ── Request Models ───────────────────────────────────


class GrantPermissionRequest(BaseModel):
    """Request to grant a permission for an action category."""

    action_category: ActionCategory
    expires_at: datetime | None = None


class EncryptRequest(BaseModel):
    """Request to encrypt a plaintext string."""

    plaintext: str


class DecryptRequest(BaseModel):
    """Request to decrypt a Fernet-encrypted ciphertext string."""

    ciphertext: str
