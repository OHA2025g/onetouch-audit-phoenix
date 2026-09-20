"""
Evidence object vault — MinIO (S3) or local filesystem fallback.

Loop 12 / Gate 4:
- Store file bytes with SHA-256
- Chain-of-custody events on upload / download / hash mismatch
"""
from __future__ import annotations

import hashlib
import logging
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)

DEFAULT_BUCKET = "onetouch-evidence"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def evidence_backend() -> str:
    raw = (os.environ.get("OTA_EVIDENCE_BACKEND") or "").strip().lower()
    if raw in ("minio", "s3", "local"):
        return "minio" if raw == "s3" else raw
    # Auto: MinIO when endpoint configured, else local
    if os.environ.get("MINIO_ENDPOINT") or os.environ.get("AWS_ENDPOINT_URL"):
        return "minio"
    return "local"


def local_root() -> Path:
    root = Path(os.environ.get("OTA_EVIDENCE_LOCAL_DIR") or "/app/uploads/evidence")
    root.mkdir(parents=True, exist_ok=True)
    return root


def minio_config() -> Dict[str, Any]:
    endpoint = (
        os.environ.get("MINIO_ENDPOINT")
        or os.environ.get("AWS_ENDPOINT_URL")
        or "localhost:9000"
    ).strip()
    # Strip scheme if present for boto3 endpoint_url
    if endpoint.startswith("http://") or endpoint.startswith("https://"):
        endpoint_url = endpoint
        secure = endpoint.startswith("https://")
    else:
        secure = os.environ.get("MINIO_SECURE", "0").strip().lower() in ("1", "true", "yes", "on")
        endpoint_url = f"{'https' if secure else 'http'}://{endpoint}"
    return {
        "endpoint_url": endpoint_url,
        "access_key": os.environ.get("MINIO_ACCESS_KEY") or os.environ.get("AWS_ACCESS_KEY_ID") or "minioadmin",
        "secret_key": os.environ.get("MINIO_SECRET_KEY") or os.environ.get("AWS_SECRET_ACCESS_KEY") or "minioadmin",
        "bucket": os.environ.get("MINIO_BUCKET") or DEFAULT_BUCKET,
        "region": os.environ.get("MINIO_REGION") or "us-east-1",
    }


def _s3_client():
    import boto3
    from botocore.client import Config

    cfg = minio_config()
    return boto3.client(
        "s3",
        endpoint_url=cfg["endpoint_url"],
        aws_access_key_id=cfg["access_key"],
        aws_secret_access_key=cfg["secret_key"],
        region_name=cfg["region"],
        config=Config(signature_version="s3v4"),
    )


def ensure_bucket() -> None:
    if evidence_backend() != "minio":
        local_root()
        return
    cfg = minio_config()
    client = _s3_client()
    bucket = cfg["bucket"]
    try:
        client.head_bucket(Bucket=bucket)
    except Exception:
        try:
            client.create_bucket(Bucket=bucket)
            logger.info("Created evidence bucket %s", bucket)
        except Exception:
            logger.exception("Failed to create evidence bucket %s", bucket)
            raise
    
    # Enable versioning if requested (Loop 24)
    ensure_bucket_versioning(client, bucket)


def ensure_bucket_versioning(client=None, bucket: Optional[str] = None) -> bool:
    """
    Enable S3 bucket versioning for object history and recovery (Loop 24).
    
    Returns True if versioning was enabled/verified, False if skipped.
    """
    if evidence_backend() != "minio":
        return False
    
    versioning_enabled = os.environ.get("OTA_MINIO_VERSIONING", "0").strip().lower() in ("1", "true", "yes", "on")
    if not versioning_enabled:
        return False
    
    if client is None:
        client = _s3_client()
    if bucket is None:
        cfg = minio_config()
        bucket = cfg["bucket"]
    
    try:
        # Check current versioning status
        current = client.get_bucket_versioning(Bucket=bucket)
        status = current.get("Status", "")
        
        if status != "Enabled":
            # Enable versioning
            client.put_bucket_versioning(
                Bucket=bucket,
                VersioningConfiguration={"Status": "Enabled"}
            )
            logger.info("Enabled versioning on bucket %s", bucket)
        else:
            logger.debug("Versioning already enabled on bucket %s", bucket)
        
        return True
    except Exception:
        logger.exception("Failed to enable versioning on bucket %s", bucket)
        return False


def object_key_for(evidence_id: str, filename: str) -> str:
    safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in (filename or "file"))[:120]
    return f"evidence/{evidence_id}/{uuid.uuid4().hex[:8]}_{safe}"


def put_object(
    *,
    evidence_id: str,
    filename: str,
    data: bytes,
    content_type: str = "application/octet-stream",
    skip_malware_scan: bool = False,
) -> Dict[str, Any]:
    # Malware scan before storage (Loop 24)
    scan_result = None
    if not skip_malware_scan:
        try:
            from malware_scan import scan_bytes
            scan_result = scan_bytes(data)
            # scan_bytes raises RuntimeError if infected
        except ImportError:
            logger.debug("malware_scan module not available, skipping scan")
        except RuntimeError as exc:
            # Infected - propagate error
            raise ValueError(f"Malware detected: {exc}") from exc
        except Exception:
            # Scan error - log but allow upload (configurable strictness)
            logger.exception("Malware scan failed, allowing upload")
    
    digest = sha256_bytes(data)
    key = object_key_for(evidence_id, filename)
    backend = evidence_backend()
    if backend == "minio":
        ensure_bucket()
        cfg = minio_config()
        client = _s3_client()
        metadata = {"sha256": digest, "evidence_id": evidence_id}
        if scan_result:
            metadata["malware_scan_status"] = scan_result.get("status", "unknown")
        client.put_object(
            Bucket=cfg["bucket"],
            Key=key,
            Body=data,
            ContentType=content_type,
            Metadata=metadata,
        )
        storage = {"backend": "minio", "bucket": cfg["bucket"], "object_key": key}
    else:
        root = local_root()
        path = root / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        storage = {"backend": "local", "bucket": None, "object_key": key, "path": str(path)}

    result = {
        **storage,
        "sha256": digest,
        "size": len(data),
        "content_type": content_type,
        "filename": filename,
    }
    
    if scan_result:
        result["malware_scan"] = scan_result
    
    return result


def get_object_bytes(object_key: str, *, backend: Optional[str] = None, bucket: Optional[str] = None) -> bytes:
    backend = backend or evidence_backend()
    if backend == "minio":
        cfg = minio_config()
        client = _s3_client()
        resp = client.get_object(Bucket=bucket or cfg["bucket"], Key=object_key)
        return resp["Body"].read()
    path = local_root() / object_key
    if not path.is_file():
        # absolute path stored in older records
        alt = Path(object_key)
        if alt.is_file():
            return alt.read_bytes()
        raise FileNotFoundError(f"Evidence object not found: {object_key}")
    return path.read_bytes()


def delete_object(object_key: str, *, backend: Optional[str] = None, bucket: Optional[str] = None) -> bool:
    """Best-effort delete of a stored object. Returns True if removed or already absent."""
    if not object_key:
        return False
    backend = backend or evidence_backend()
    try:
        if backend == "minio":
            cfg = minio_config()
            client = _s3_client()
            client.delete_object(Bucket=bucket or cfg["bucket"], Key=object_key)
            return True
        path = local_root() / object_key
        if path.is_file():
            path.unlink()
            return True
        alt = Path(object_key)
        if alt.is_file():
            alt.unlink()
            return True
        return True
    except Exception:
        logger.exception("Failed to delete evidence object key=%s", object_key)
        return False


def verify_object_hash(data: bytes, expected_sha256: str) -> bool:
    if not expected_sha256:
        return False
    return sha256_bytes(data) == expected_sha256.lower()


class HashMismatchError(Exception):
    def __init__(self, expected: str, actual: str):
        self.expected = expected
        self.actual = actual
        super().__init__(f"SHA-256 mismatch expected={expected} actual={actual}")


def get_and_verify(
    object_key: str,
    expected_sha256: str,
    *,
    backend: Optional[str] = None,
    bucket: Optional[str] = None,
) -> bytes:
    data = get_object_bytes(object_key, backend=backend, bucket=bucket)
    actual = sha256_bytes(data)
    if actual != (expected_sha256 or "").lower():
        raise HashMismatchError(expected_sha256, actual)
    return data


def new_custody_event(
    *,
    action: str,
    actor: str,
    details: str = "",
    sha256: Optional[str] = None,
    ok: bool = True,
) -> Dict[str, Any]:
    return {
        "id": f"COC-{uuid.uuid4().hex[:10].upper()}",
        "at": _now(),
        "action": action,
        "actor": actor,
        "details": details,
        "sha256": sha256,
        "ok": ok,
    }


def append_custody(evidence: Dict[str, Any], event: Dict[str, Any]) -> List[Dict[str, Any]]:
    chain = list(evidence.get("custody_chain") or [])
    chain.append(event)
    evidence["custody_chain"] = chain
    return chain


def vault_status() -> Dict[str, Any]:
    backend = evidence_backend()
    info: Dict[str, Any] = {"backend": backend, "ok": True}
    try:
        if backend == "minio":
            cfg = minio_config()
            info["endpoint"] = cfg["endpoint_url"]
            info["bucket"] = cfg["bucket"]
            ensure_bucket()
        else:
            info["local_dir"] = str(local_root())
    except Exception as exc:  # noqa: BLE001
        info["ok"] = False
        info["error"] = str(exc)
    return info
