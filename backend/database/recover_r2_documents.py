"""
Safe, idempotent CLI recovery script for existing Cloudflare R2 PDF documents.

Safety guarantees:
- Read-only against Cloudflare R2: uses list_objects_v2 and get_object ONLY.
  Never uploads, overwrites, renames, moves, or deletes any R2 object.
- Never modifies, creates, or resets user accounts, passwords, or roles.
- Requires an existing active Admin user before inserting any Document record.
- Supports --dry-run (no database writes) and --apply modes.
- Safe to rerun: skips already-indexed documents by exact storage_key and
  resumes only missing embeddings for partially processed documents.
- Default access_scope is 'admin_only'.
- Never prints credentials, connection strings, API keys, or passwords.

Usage:
  python -m backend.database.recover_r2_documents --dry-run
  python -m backend.database.recover_r2_documents --apply
"""

from __future__ import annotations

import argparse
import hashlib
import os
import sys
import tempfile
from pathlib import Path
from typing import Any

import boto3
from dotenv import load_dotenv
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env")

ALLOWED_ACCESS_SCOPES = {"admin_only", "all_users"}


def _get_required_r2_config() -> dict[str, str]:
    """Validate and return R2 configuration without printing secret values."""
    required = {
        "R2_BUCKET_NAME": os.getenv("R2_BUCKET_NAME", "").strip(),
        "R2_ENDPOINT_URL": os.getenv("R2_ENDPOINT_URL", "").strip(),
        "R2_ACCESS_KEY_ID": os.getenv("R2_ACCESS_KEY_ID", "").strip(),
        "R2_SECRET_ACCESS_KEY": os.getenv("R2_SECRET_ACCESS_KEY", "").strip(),
    }
    missing = [name for name, val in required.items() if not val]
    if missing:
        raise RuntimeError(
            f"Missing required Cloudflare R2 environment variables: {', '.join(missing)}"
        )
    return required


def build_r2_client(config: dict[str, str]):
    """Create a boto3 S3-compatible client for Cloudflare R2."""
    return boto3.client(
        "s3",
        endpoint_url=config["R2_ENDPOINT_URL"],
        aws_access_key_id=config["R2_ACCESS_KEY_ID"],
        aws_secret_access_key=config["R2_SECRET_ACCESS_KEY"],
        region_name="auto",
    )


def list_r2_pdf_objects(
    r2_client: Any,
    bucket_name: str,
    prefix: str = "",
) -> list[dict[str, Any]]:
    """List all PDF objects in the R2 bucket (paginated, no hardcoded prefix)."""
    pdf_objects: list[dict[str, Any]] = []
    continuation_token: str | None = None

    while True:
        params: dict[str, Any] = {"Bucket": bucket_name}
        if prefix:
            params["Prefix"] = prefix
        if continuation_token:
            params["ContinuationToken"] = continuation_token

        response = r2_client.list_objects_v2(**params)
        for item in response.get("Contents", []) or []:
            key = item.get("Key", "")
            if key.lower().endswith(".pdf"):
                pdf_objects.append({
                    "key": key,
                    "size": int(item.get("Size", 0)),
                    "last_modified": item.get("LastModified"),
                })

        if not response.get("IsTruncated"):
            break
        continuation_token = response.get("NextContinuationToken")

    pdf_objects.sort(key=lambda obj: obj["key"])
    return pdf_objects


def make_deterministic_document_id(storage_key: str) -> str:
    """Create a stable unique document_id derived from the exact R2 storage_key."""
    digest = hashlib.sha256(storage_key.encode("utf-8")).hexdigest()[:12].upper()
    return f"DOC-{digest}"


def make_placeholder_title(storage_key: str) -> str:
    """Generate a neutral placeholder title without inventing document metadata."""
    stem = Path(storage_key).stem
    short_stem = stem[:12] if len(stem) > 12 else stem
    return f"Recovered Document ({short_stem})"


def find_existing_admin(db: Session):
    """Locate an existing active Admin user without creating or modifying any account."""
    from backend.database.models import Role, User

    return (
        db.query(User)
        .join(Role, User.role_id == Role.id)
        .options(joinedload(User.role))
        .filter(Role.name == "Admin", User.is_active.is_(True))
        .order_by(User.id.asc())
        .first()
    )


def inspect_existing_document(db: Session, storage_key: str) -> dict[str, Any]:
    """Return DB status for a given storage_key (no writes)."""
    from backend.database.models import Document, DocumentChunk

    doc = db.query(Document).filter(Document.storage_key == storage_key).first()
    if doc is None:
        return {"exists": False, "doc": None, "total_chunks": 0, "embedded_chunks": 0}

    total_chunks = (
        db.query(func.count(DocumentChunk.id))
        .filter(DocumentChunk.document_id == doc.id)
        .scalar()
        or 0
    )
    embedded_chunks = (
        db.query(func.count(DocumentChunk.id))
        .filter(
            DocumentChunk.document_id == doc.id,
            DocumentChunk.embedding.is_not(None),
        )
        .scalar()
        or 0
    )
    return {
        "exists": True,
        "doc": doc,
        "total_chunks": int(total_chunks),
        "embedded_chunks": int(embedded_chunks),
    }


def _download_pdf_to_temp(r2_client: Any, bucket_name: str, storage_key: str) -> Path:
    """Download a single PDF from R2 to a temporary local file (read-only on R2)."""
    r2_object = r2_client.get_object(Bucket=bucket_name, Key=storage_key)
    body = r2_object["Body"]
    try:
        content = body.read()
    finally:
        body.close()

    if not content:
        raise ValueError("Downloaded PDF object is empty")

    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as temp_file:
        temp_file.write(content)
        return Path(temp_file.name)


def recover_single_document(
    db: Session,
    r2_client: Any,
    bucket_name: str,
    storage_key: str,
    admin_user_id: int,
    access_scope: str = "admin_only",
) -> dict[str, Any]:
    """Recover one R2 PDF into Neon and generate missing embeddings idempotently."""
    from backend.database.models import Document, DocumentChunk
    from ingestion_pipeline.chunking.text_chunker import chunk_text
    from ingestion_pipeline.document_parsing.pdf_parser import extract_text_from_pdf
    from ingestion_pipeline.embedding_jobs.embedding_job import (
        generate_document_embeddings,
    )

    status_info = inspect_existing_document(db, storage_key)
    doc = status_info["doc"]
    temp_path: Path | None = None

    try:
        # Case 1: Already exists with all chunks embedded
        if (
            status_info["exists"]
            and status_info["total_chunks"] > 0
            and status_info["embedded_chunks"] == status_info["total_chunks"]
        ):
            return {
                "storage_key": storage_key,
                "action": "SKIPPED_ALREADY_INDEXED",
                "document_id": doc.document_id,
                "total_chunks": status_info["total_chunks"],
                "embeddings_generated": 0,
            }

        # Case 2: Exists with chunks, only missing embeddings -> resume without re-parsing
        if (
            status_info["exists"]
            and status_info["total_chunks"] > 0
            and status_info["embedded_chunks"] < status_info["total_chunks"]
        ):
            generated = generate_document_embeddings(db=db, document_id=doc.id)
            return {
                "storage_key": storage_key,
                "action": "RESUMED_EMBEDDINGS",
                "document_id": doc.document_id,
                "total_chunks": status_info["total_chunks"],
                "embeddings_generated": generated,
            }

        # Case 3: New document (or existing doc with 0 chunks) -> download, parse, chunk, store
        temp_path = _download_pdf_to_temp(r2_client, bucket_name, storage_key)
        pages = extract_text_from_pdf(str(temp_path))
        if not pages:
            raise ValueError("No readable text found in PDF")

        chunks = chunk_text(pages, chunk_size=1000, chunk_overlap=200)
        if not chunks:
            raise ValueError("Chunker produced zero chunks")

        if doc is None:
            doc = Document(
                document_id=make_deterministic_document_id(storage_key),
                title=make_placeholder_title(storage_key),
                filename=Path(storage_key).name,
                department="General",
                document_type="PDF",
                storage_key=storage_key,
                access_scope=access_scope,
                uploaded_by=admin_user_id,
            )
            db.add(doc)
            db.flush()

        for chunk in chunks:
            db.add(
                DocumentChunk(
                    document_id=doc.id,
                    chunk_index=chunk["chunk_index"],
                    page_number=chunk["page_number"],
                    content=chunk["content"],
                )
            )

        db.commit()
        db.refresh(doc)

        # Embedding step is idempotent and leaves committed chunks intact if it fails
        generated = generate_document_embeddings(db=db, document_id=doc.id)
        return {
            "storage_key": storage_key,
            "action": "RECOVERED",
            "document_id": doc.document_id,
            "total_pages": len(pages),
            "total_chunks": len(chunks),
            "embeddings_generated": generated,
        }
    except Exception:
        db.rollback()
        raise
    finally:
        if temp_path and temp_path.exists():
            temp_path.unlink()


def run_recovery(
    apply: bool = False,
    prefix: str = "",
    access_scope: str = "admin_only",
) -> int:
    """Discover R2 PDFs and either preview (--dry-run) or recover (--apply)."""
    scope = (access_scope or "admin_only").strip().lower()
    if scope not in ALLOWED_ACCESS_SCOPES:
        print(f"ERROR: Invalid access_scope {scope!r}. Allowed: admin_only, all_users.")
        return 1

    try:
        r2_config = _get_required_r2_config()
    except RuntimeError as exc:
        print(f"ERROR: {exc}")
        return 2

    bucket_name = r2_config["R2_BUCKET_NAME"]
    r2_client = build_r2_client(r2_config)

    print(f"Mode: {'APPLY (writes to Neon only; R2 read-only)' if apply else 'DRY-RUN (read-only)'}")
    print(f"Bucket prefix filter: {prefix!r}")
    print(f"Default access_scope for new records: {scope}")

    try:
        pdf_objects = list_r2_pdf_objects(r2_client, bucket_name, prefix=prefix)
    except Exception as exc:  # noqa: BLE001 - Top-level CLI error handler for R2 list failures
        print(f"ERROR: Failed to list Cloudflare R2 objects: {type(exc).__name__}: {exc}")
        return 3

    print(f"\nDiscovered PDF objects in R2: {len(pdf_objects)}")
    if not pdf_objects:
        print("No PDF objects found. Stopping safely.")
        return 0

    from backend.database.connection import SessionLocal

    with SessionLocal() as db:
        admin_user = find_existing_admin(db)
        if admin_user is None:
            print("ERROR: No active Admin user found in database. Stopping safely.")
            return 4
        print(f"Verified existing active Admin user ID: {admin_user.id}")

        print("\n--- DISCOVERED R2 PDF OBJECTS ---")
        to_process: list[dict[str, Any]] = []
        skipped = 0
        for idx, obj in enumerate(pdf_objects, start=1):
            key = obj["key"]
            size = obj["size"]
            status_info = inspect_existing_document(db, key)
            if not status_info["exists"]:
                state = "MISSING_IN_DB"
                to_process.append(obj)
            elif status_info["total_chunks"] == 0:
                state = "DB_EXISTS_NO_CHUNKS"
                to_process.append(obj)
            elif status_info["embedded_chunks"] < status_info["total_chunks"]:
                state = (
                    f"PARTIAL_EMBEDDINGS "
                    f"({status_info['embedded_chunks']}/{status_info['total_chunks']})"
                )
                to_process.append(obj)
            else:
                state = (
                    f"ALREADY_INDEXED "
                    f"({status_info['embedded_chunks']}/{status_info['total_chunks']})"
                )
                skipped += 1

            print(f"{idx:2d}. key={key} | size={size} bytes | status={state}")

        print(
            f"\nDry-run summary: total={len(pdf_objects)}, "
            f"already_indexed={skipped}, needs_recovery={len(to_process)}"
        )

        if not apply:
            print("\nDRY-RUN complete. Zero database records or R2 objects were modified.")
            return 0

        print("\n--- APPLYING RECOVERY ---")
        succeeded = 0
        failed: list[tuple[str, str]] = []
        for idx, obj in enumerate(to_process, start=1):
            key = obj["key"]
            try:
                result = recover_single_document(
                    db=db,
                    r2_client=r2_client,
                    bucket_name=bucket_name,
                    storage_key=key,
                    admin_user_id=admin_user.id,
                    access_scope=scope,
                )
                succeeded += 1
                print(
                    f"[{idx}/{len(to_process)}] {result['action']} | "
                    f"key={key} | doc_id={result['document_id']} | "
                    f"chunks={result['total_chunks']} | "
                    f"embedded={result['embeddings_generated']}"
                )
            except Exception as exc:  # noqa: BLE001 - Isolate per-PDF failure so remaining PDFs recover
                failed.append((key, f"{type(exc).__name__}: {exc}"))
                print(
                    f"[{idx}/{len(to_process)}] FAILED | key={key} | "
                    f"{type(exc).__name__}: {exc}"
                )

        print(
            f"\nApply summary: processed={len(to_process)}, "
            f"succeeded={succeeded}, failed={len(failed)}, skipped={skipped}"
        )
        if failed:
            print("Failed objects (original R2 files untouched):")
            for key, err in failed:
                print(f"  - {key}: {err}")
            return 5
        return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Safely recover existing Cloudflare R2 PDFs into Neon PostgreSQL + pgvector."
    )
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument(
        "--dry-run",
        action="store_true",
        help="List R2 PDFs and compare against Neon without modifying anything.",
    )
    mode.add_argument(
        "--apply",
        action="store_true",
        help="Recover missing PDFs into Neon and generate embeddings (R2 stays read-only).",
    )
    parser.add_argument(
        "--prefix",
        default="",
        help="Optional R2 key prefix filter (default: '' to scan entire bucket).",
    )
    parser.add_argument(
        "--access-scope",
        default="admin_only",
        choices=sorted(ALLOWED_ACCESS_SCOPES),
        help="access_scope for newly recovered documents (default: admin_only).",
    )
    return parser.parse_args(argv)


if __name__ == "__main__":
    args = parse_args()
    sys.exit(
        run_recovery(
            apply=args.apply,
            prefix=args.prefix,
            access_scope=args.access_scope,
        )
    )
