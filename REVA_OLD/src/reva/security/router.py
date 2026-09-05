"""Security Layer API — endpoints for encryption, permissions, and audit logging."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from reva.security.schemas import (
    DecryptRequest,
    EncryptRequest,
    GrantPermissionRequest,
)
from reva.security.service import SecurityService

router = APIRouter()


@router.get("/status")
async def security_status():
    """Get overall security status: key state, permissions count, audit summary."""
    svc = SecurityService()
    await svc.initialize()
    try:
        status = await svc.get_security_status()
        return status.model_dump()
    finally:
        await svc.close()


@router.get("/permissions")
async def list_permissions():
    """List all active permission grants."""
    svc = SecurityService()
    await svc.initialize()
    try:
        perms = await svc.list_permissions()
        return {"permissions": [p.model_dump() for p in perms]}
    finally:
        await svc.close()


@router.post("/permissions")
async def grant_permission(req: GrantPermissionRequest):
    """Grant a permission for an action category."""
    svc = SecurityService()
    await svc.initialize()
    try:
        perm = await svc.grant_permission(req)
        return perm.model_dump()
    finally:
        await svc.close()


@router.delete("/permissions/{category}")
async def revoke_permission(category: str):
    """Revoke a permission for an action category."""
    svc = SecurityService()
    await svc.initialize()
    try:
        revoked = await svc.revoke_permission(category)
        if not revoked:
            raise HTTPException(status_code=404, detail=f"No permission found for '{category}'")
        return {"status": "revoked", "category": category}
    finally:
        await svc.close()


@router.get("/audit")
async def get_audit_log(limit: int = 50):
    """View recent audit log entries."""
    svc = SecurityService()
    await svc.initialize()
    try:
        entries = await svc.get_audit_log(limit=limit)
        return {"audit_log": [e.model_dump() for e in entries]}
    finally:
        await svc.close()


@router.post("/encrypt")
async def encrypt_value(req: EncryptRequest):
    """Encrypt a plaintext string with Fernet AES."""
    svc = SecurityService()
    await svc.initialize()
    try:
        encrypted = svc.encrypt(req.plaintext)
        return {"ciphertext": encrypted}
    finally:
        await svc.close()


@router.post("/decrypt")
async def decrypt_value(req: DecryptRequest):
    """Decrypt a Fernet-encrypted ciphertext string."""
    svc = SecurityService()
    await svc.initialize()
    try:
        decrypted = svc.decrypt(req.ciphertext)
        return {"plaintext": decrypted}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Decryption failed: {e}")
    finally:
        await svc.close()
