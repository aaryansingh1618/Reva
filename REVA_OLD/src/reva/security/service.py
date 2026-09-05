"""Security Service — encryption, permission gates, and audit logging."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime
from pathlib import Path

import aiosqlite
from cryptography.fernet import Fernet

from reva.config import settings
from reva.security.models import SECURITY_INDEXES, SECURITY_TABLES
from reva.security.schemas import (
    ActionCategory,
    AuditEntry,
    AuditResult,
    GrantPermissionRequest,
    Permission,
    SecurityStatus,
)

logger = logging.getLogger(__name__)


class SecurityService:
    """
    System 12: Security Layer

    - Fernet AES encryption for sensitive data.
    - Permission gates for OS-level actions.
    - Audit trail logging for all security-relevant events.
    """

    def __init__(self, db_path: str | None = None, key_path: str | None = None) -> None:
        self._db_path = db_path or settings.sqlite_path
        self._key_path = key_path or str(Path(settings.data_dir) / "security" / "reva.key")
        self._db: aiosqlite.Connection | None = None
        self._fernet: Fernet | None = None

    async def initialize(self) -> None:
        """Initialize SQLite database, create tables, and load/generate encryption key."""
        Path(self._db_path).parent.mkdir(parents=True, exist_ok=True)
        self._db = await aiosqlite.connect(self._db_path)
        self._db.row_factory = aiosqlite.Row

        for sql in SECURITY_TABLES.values():
            await self._db.execute(sql)
        for sql in SECURITY_INDEXES:
            await self._db.execute(sql)

        await self._db.commit()

        # Load or generate Fernet key
        self._load_or_generate_key()

        logger.info("Security Layer SQLite database initialized")

    def _load_or_generate_key(self) -> None:
        """Load existing Fernet key from disk, or generate a new one."""
        key_path = Path(self._key_path)
        key_path.parent.mkdir(parents=True, exist_ok=True)

        if key_path.exists():
            key = key_path.read_bytes().strip()
            self._fernet = Fernet(key)
            logger.info("Loaded existing encryption key from %s", self._key_path)
        else:
            key = Fernet.generate_key()
            key_path.write_bytes(key)
            self._fernet = Fernet(key)
            logger.info("Generated new encryption key at %s", self._key_path)

    async def close(self) -> None:
        """Close DB connection."""
        if self._db:
            await self._db.close()
            self._db = None

    # ── Encryption ───────────────────────────────────

    def encrypt(self, plaintext: str) -> str:
        """Encrypt a plaintext string with Fernet AES."""
        if not self._fernet:
            self._load_or_generate_key()
        return self._fernet.encrypt(plaintext.encode("utf-8")).decode("utf-8")

    def decrypt(self, ciphertext: str) -> str:
        """Decrypt a Fernet-encrypted ciphertext string."""
        if not self._fernet:
            self._load_or_generate_key()
        return self._fernet.decrypt(ciphertext.encode("utf-8")).decode("utf-8")

    # ── Permission Gates ─────────────────────────────

    async def check_permission(self, action_category: str) -> bool:
        """Check if an action is permitted. Returns False if no permission grant exists."""
        if not self._db:
            await self.initialize()

        cursor = await self._db.execute(
            "SELECT is_allowed, expires_at FROM permissions WHERE action_category = ?",
            (action_category,),
        )
        row = await cursor.fetchone()

        if not row:
            return False

        if not row["is_allowed"]:
            return False

        # Check expiration
        if row["expires_at"]:
            expires = datetime.fromisoformat(row["expires_at"])
            if datetime.now() > expires:
                # Auto-revoke expired permission
                await self._db.execute(
                    "UPDATE permissions SET is_allowed = 0 WHERE action_category = ?",
                    (action_category,),
                )
                await self._db.commit()
                return False

        return True

    async def grant_permission(self, req: GrantPermissionRequest) -> Permission:
        """Grant permission for an action category."""
        if not self._db:
            await self.initialize()

        perm_id = str(uuid.uuid4())
        now_str = datetime.now().isoformat()
        expires_str = req.expires_at.isoformat() if req.expires_at else None

        # Upsert: replace existing permission for the same category
        await self._db.execute(
            "DELETE FROM permissions WHERE action_category = ?",
            (req.action_category.value,),
        )
        await self._db.execute(
            "INSERT INTO permissions (id, action_category, is_allowed, granted_at, expires_at) "
            "VALUES (?, ?, 1, ?, ?)",
            (perm_id, req.action_category.value, now_str, expires_str),
        )
        await self._db.commit()

        # Audit log
        await self.log_audit(
            action="grant_permission",
            category=req.action_category.value,
            details=f"Permission granted (expires: {expires_str or 'never'})",
            result=AuditResult.ALLOWED,
        )

        return Permission(
            id=perm_id,
            action_category=req.action_category,
            is_allowed=True,
            granted_at=datetime.fromisoformat(now_str),
            expires_at=req.expires_at,
        )

    async def revoke_permission(self, action_category: str) -> bool:
        """Revoke a permission for an action category. Returns True if revoked."""
        if not self._db:
            await self.initialize()

        cursor = await self._db.execute(
            "DELETE FROM permissions WHERE action_category = ?",
            (action_category,),
        )
        await self._db.commit()

        revoked = cursor.rowcount > 0

        if revoked:
            await self.log_audit(
                action="revoke_permission",
                category=action_category,
                details="Permission revoked",
                result=AuditResult.ALLOWED,
            )

        return revoked

    async def list_permissions(self) -> list[Permission]:
        """List all active permission grants."""
        if not self._db:
            await self.initialize()

        cursor = await self._db.execute(
            "SELECT * FROM permissions WHERE is_allowed = 1 ORDER BY granted_at DESC"
        )
        rows = await cursor.fetchall()

        return [
            Permission(
                id=r["id"],
                action_category=ActionCategory(r["action_category"]),
                is_allowed=bool(r["is_allowed"]),
                granted_at=datetime.fromisoformat(r["granted_at"]),
                expires_at=datetime.fromisoformat(r["expires_at"]) if r["expires_at"] else None,
            )
            for r in rows
        ]

    # ── Audit Logging ────────────────────────────────

    async def log_audit(
        self,
        action: str,
        category: str,
        details: str = "",
        result: AuditResult = AuditResult.ALLOWED,
    ) -> AuditEntry:
        """Record a security audit trail entry."""
        if not self._db:
            await self.initialize()

        entry_id = str(uuid.uuid4())
        now_str = datetime.now().isoformat()

        await self._db.execute(
            "INSERT INTO audit_logs (id, action, category, details, result, timestamp) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (entry_id, action, category, details, result.value, now_str),
        )
        await self._db.commit()

        return AuditEntry(
            id=entry_id,
            action=action,
            category=category,
            details=details,
            result=result,
            timestamp=datetime.fromisoformat(now_str),
        )

    async def get_audit_log(self, limit: int = 50) -> list[AuditEntry]:
        """Retrieve recent audit log entries."""
        if not self._db:
            await self.initialize()

        cursor = await self._db.execute(
            "SELECT * FROM audit_logs ORDER BY timestamp DESC LIMIT ?",
            (limit,),
        )
        rows = await cursor.fetchall()

        return [
            AuditEntry(
                id=r["id"],
                action=r["action"],
                category=r["category"],
                details=r["details"],
                result=AuditResult(r["result"]),
                timestamp=datetime.fromisoformat(r["timestamp"]),
            )
            for r in rows
        ]

    # ── Security Status ──────────────────────────────

    async def get_security_status(self) -> SecurityStatus:
        """Get overall security status summary."""
        if not self._db:
            await self.initialize()

        # Active permissions count
        cursor = await self._db.execute(
            "SELECT COUNT(*) as cnt FROM permissions WHERE is_allowed = 1"
        )
        perm_row = await cursor.fetchone()

        # Total audit entries
        cursor = await self._db.execute("SELECT COUNT(*) as cnt FROM audit_logs")
        audit_row = await cursor.fetchone()

        # Recent denials (last 24 hours)
        cutoff = (datetime.now() - __import__("datetime").timedelta(hours=24)).isoformat()
        cursor = await self._db.execute(
            "SELECT COUNT(*) as cnt FROM audit_logs WHERE result = 'denied' AND timestamp >= ?",
            (cutoff,),
        )
        denial_row = await cursor.fetchone()

        return SecurityStatus(
            encryption_key_loaded=self._fernet is not None,
            active_permissions=perm_row["cnt"],
            total_audit_entries=audit_row["cnt"],
            recent_denials=denial_row["cnt"],
        )
