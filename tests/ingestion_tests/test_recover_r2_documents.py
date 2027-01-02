import io
import uuid
from unittest.mock import MagicMock

from backend.auth.security import hash_password
from backend.database.models import Document, DocumentChunk, Role, User
from backend.database.recover_r2_documents import (
    find_existing_admin,
    list_r2_pdf_objects,
    make_deterministic_document_id,
    make_placeholder_title,
    recover_single_document,
)
from tests.access_control_tests.conftest import TestingSessionLocal


def test_list_r2_pdf_objects_paginated_and_no_prefix_assumption():
    client = MagicMock()
    client.list_objects_v2.side_effect = [
        {
            "Contents": [
                {"Key": "root-file.pdf", "Size": 100},
                {"Key": "notes.txt", "Size": 20},
            ],
            "IsTruncated": True,
            "NextContinuationToken": "tok-1",
        },
        {
            "Contents": [
                {"Key": "documents/abc123.PDF", "Size": 200},
            ],
            "IsTruncated": False,
        },
    ]

    result = list_r2_pdf_objects(client, "test-bucket", prefix="")
    assert [r["key"] for r in result] == ["documents/abc123.PDF", "root-file.pdf"]
    assert client.put_object.call_count == 0
    assert client.delete_object.call_count == 0
    assert client.copy_object.call_count == 0


def test_deterministic_id_and_placeholder_title():
    key = "documents/9f8e7d6c5b4a3210.pdf"
    assert make_deterministic_document_id(key) == make_deterministic_document_id(key)
    assert make_deterministic_document_id(key).startswith("DOC-")
    assert make_placeholder_title(key) == "Recovered Document (9f8e7d6c5b4a)"


def test_recover_single_document_skips_and_resumes_without_r2_writes(monkeypatch):
    with TestingSessionLocal() as db:
        admin_role = db.query(Role).filter(Role.name == "Admin").first()
        admin = User(
            full_name="Recovery Admin",
            email=f"recover_admin_{uuid.uuid4().hex[:8]}@infosys.com",
            hashed_password=hash_password("TestPass123!"),
            role_id=admin_role.id,
            is_active=True,
        )
        db.add(admin)
        db.commit()
        db.refresh(admin)

        expected_admin = (
            db.query(User)
            .filter(User.role_id == admin_role.id, User.is_active.is_(True))
            .order_by(User.id.asc())
            .first()
        )
        found_admin = find_existing_admin(db)
        assert found_admin is not None
        assert found_admin.id == expected_admin.id
        assert found_admin.is_active is True
        assert found_admin.role.name == "Admin"

        # Case 1: New recovery creates admin_only record & chunks (mock parser/chunker/embed)
        r2_client = MagicMock()
        r2_client.get_object.return_value = {"Body": io.BytesIO(b"%PDF-1.4 dummy")}

        monkeypatch.setattr(
            "ingestion_pipeline.document_parsing.pdf_parser.extract_text_from_pdf",
            lambda _path: [{"page_number": 1, "text": "Hello enterprise policy"}],
        )
        monkeypatch.setattr(
            "ingestion_pipeline.chunking.text_chunker.chunk_text",
            lambda pages, chunk_size=1000, chunk_overlap=200: [
                {"chunk_index": 0, "page_number": 1, "content": "Hello enterprise policy"}
            ],
        )
        monkeypatch.setattr(
            "ingestion_pipeline.embedding_jobs.embedding_job.generate_document_embeddings",
            lambda db, document_id: 1,
        )

        key = "custom-prefix/test-recovery-uuid.pdf"
        res = recover_single_document(
            db=db,
            r2_client=r2_client,
            bucket_name="test-bucket",
            storage_key=key,
            admin_user_id=admin.id,
        )
        assert res["action"] == "RECOVERED"
        assert res["total_chunks"] == 1
        assert res["embeddings_generated"] == 1

        stored = db.query(Document).filter_by(storage_key=key).first()
        assert stored is not None
        assert stored.access_scope == "admin_only"
        assert stored.storage_key == key
        assert r2_client.put_object.call_count == 0
        assert r2_client.delete_object.call_count == 0

        # Case 2: Re-run when embedding is missing -> RESUMED_EMBEDDINGS (no re-download!)
        r2_client.get_object.reset_mock()
        res2 = recover_single_document(
            db=db,
            r2_client=r2_client,
            bucket_name="test-bucket",
            storage_key=key,
            admin_user_id=admin.id,
        )
        assert res2["action"] == "RESUMED_EMBEDDINGS"
        assert r2_client.get_object.call_count == 0
        assert db.query(Document).filter_by(storage_key=key).count() == 1
        assert db.query(DocumentChunk).filter_by(document_id=stored.id).count() == 1
