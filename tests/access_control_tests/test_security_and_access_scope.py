import io
import uuid

from backend.auth.security import hash_password
from backend.database.models import AuditLog, Document, DocumentChunk, Role, User
from backend.services.document_service import get_max_upload_size_mb
from ai_workflows.rag_retrieval.retrieval_service import search_similar_chunks
from tests.access_control_tests.conftest import TestingSessionLocal, client


def _create_user_and_token(role_name: str, password: str = "SecurePass123!") -> tuple[int, str, str]:
    email = f"sec_{uuid.uuid4().hex[:8]}@infosys.com"
    with TestingSessionLocal() as session:
        role = session.query(Role).filter(Role.name == role_name).first()
        user = User(
            full_name=f"{role_name} Tester",
            email=email,
            hashed_password=hash_password(password),
            role_id=role.id,
            is_active=True,
        )
        session.add(user)
        session.commit()
        user_id = user.id

    res = client.post("/auth/login", json={"email": email, "password": password})
    assert res.status_code == 200
    return user_id, email, res.json()["access_token"]


class TestSecurityAccessScopeAndAudit:
    """Tests for access_scope enforcement, AuditLog wiring, upload limits, and validation."""

    def test_01_admin_only_document_hidden_from_employee_list_and_dashboard(self):
        admin_id, _, admin_token = _create_user_and_token("Admin")
        _, _, emp_token = _create_user_and_token("Employee")

        with TestingSessionLocal() as session:
            pub_doc = Document(
                document_id=f"DOC-PUB-{uuid.uuid4().hex[:6]}",
                title="Public Handbook",
                filename="public.pdf",
                department="General",
                document_type="Policy",
                storage_key="documents/public.pdf",
                access_scope="all_users",
                uploaded_by=admin_id,
            )
            secret_doc = Document(
                document_id=f"DOC-ADM-{uuid.uuid4().hex[:6]}",
                title="Admin Restricted Memo",
                filename="secret.pdf",
                department="Executive",
                document_type="Memo",
                storage_key="documents/secret.pdf",
                access_scope="admin_only",
                uploaded_by=admin_id,
            )
            session.add_all([pub_doc, secret_doc])
            session.commit()
            pub_id, secret_id = pub_doc.document_id, secret_doc.document_id

        emp_docs = client.get("/documents", headers={"Authorization": f"Bearer {emp_token}"})
        assert emp_docs.status_code == 200
        emp_ids = {d["document_id"] for d in emp_docs.json()}
        assert pub_id in emp_ids
        assert secret_id not in emp_ids

        admin_docs = client.get("/documents", headers={"Authorization": f"Bearer {admin_token}"})
        assert admin_docs.status_code == 200
        admin_ids = {d["document_id"] for d in admin_docs.json()}
        assert pub_id in admin_ids
        assert secret_id in admin_ids

        emp_stats = client.get("/analytics/dashboard-stats", headers={"Authorization": f"Bearer {emp_token}"}).json()
        admin_stats = client.get("/analytics/dashboard-stats", headers={"Authorization": f"Bearer {admin_token}"}).json()
        assert admin_stats["total_documents"] > emp_stats["total_documents"]

    def test_02_employee_blocked_from_streaming_admin_only_pdf_and_audit_logged(self):
        admin_id, _, _ = _create_user_and_token("Admin")
        emp_id, _, emp_token = _create_user_and_token("Employee")

        with TestingSessionLocal() as session:
            doc = Document(
                document_id=f"DOC-LOCK-{uuid.uuid4().hex[:6]}",
                title="Locked PDF",
                filename="locked.pdf",
                department="Security",
                document_type="Policy",
                storage_key="documents/locked.pdf",
                access_scope="admin_only",
                uploaded_by=admin_id,
            )
            session.add(doc)
            session.commit()
            doc_db_id = doc.id

        res = client.get(f"/documents/{doc_db_id}/file", headers={"Authorization": f"Bearer {emp_token}"})
        assert res.status_code == 403
        assert "permission" in res.json()["detail"].lower()

        with TestingSessionLocal() as session:
            entry = (
                session.query(AuditLog)
                .filter_by(user_id=emp_id, action="document_access_denied", resource_id=str(doc_db_id))
                .first()
            )
            assert entry is not None

    def test_03_audit_logs_recorded_for_auth_events_without_passwords(self):
        email = f"audit_{uuid.uuid4().hex[:8]}@infosys.com"
        password = "UltraSecretPassword123!"

        reg = client.post("/auth/register", json={"full_name": "Audit User", "email": email, "password": password})
        assert reg.status_code == 201
        user_id = reg.json()["user_id"]

        bad_login = client.post("/auth/login", json={"email": email, "password": "WrongPassword!"})
        assert bad_login.status_code == 401

        good_login = client.post("/auth/login", json={"email": email, "password": password})
        assert good_login.status_code == 200
        token = good_login.json()["access_token"]

        new_password = "NewUltraSecretPassword456!"
        chg = client.post(
            "/auth/change-password",
            headers={"Authorization": f"Bearer {token}"},
            json={"current_password": password, "new_password": new_password},
        )
        assert chg.status_code == 200

        with TestingSessionLocal() as session:
            actions = {
                row.action
                for row in session.query(AuditLog).filter(AuditLog.user_id == user_id).all()
            }
            assert "user_registered" in actions
            assert "login_succeeded" in actions
            assert "password_changed" in actions

            failed_entry = (
                session.query(AuditLog)
                .filter(AuditLog.action == "login_failed", AuditLog.details.contains(email))
                .first()
            )
            assert failed_entry is not None
            assert password not in (failed_entry.details or "")
            assert "WrongPassword!" not in (failed_entry.details or "")

    def test_04_upload_validation_and_configurable_max_size(self, monkeypatch):
        _, _, admin_token = _create_user_and_token("Admin")
        headers = {"Authorization": f"Bearer {admin_token}"}

        # Non-PDF rejected
        res_txt = client.post(
            "/documents/upload",
            headers=headers,
            files={"file": ("notes.txt", io.BytesIO(b"hello"), "text/plain")},
            data={"title": "Bad File", "department": "IT", "document_type": "Memo"},
        )
        assert res_txt.status_code == 400
        assert "Only PDF" in res_txt.json()["detail"]

        # Empty PDF rejected
        res_empty = client.post(
            "/documents/upload",
            headers=headers,
            files={"file": ("empty.pdf", io.BytesIO(b""), "application/pdf")},
            data={"title": "Empty", "department": "IT", "document_type": "Memo"},
        )
        assert res_empty.status_code == 400
        assert "empty" in res_empty.json()["detail"].lower()

        # Configurable MAX_UPLOAD_SIZE_MB honored
        monkeypatch.setenv("MAX_UPLOAD_SIZE_MB", "1")
        assert get_max_upload_size_mb() == 1
        res_big = client.post(
            "/documents/upload",
            headers=headers,
            files={"file": ("big.pdf", io.BytesIO(b"x" * (1024 * 1024 + 10)), "application/pdf")},
            data={"title": "Big PDF", "department": "IT", "document_type": "Memo"},
        )
        assert res_big.status_code == 400
        assert "1 MB limit" in res_big.json()["detail"]

        # Invalid env value falls back safely to 10 MB
        monkeypatch.setenv("MAX_UPLOAD_SIZE_MB", "not-a-number")
        assert get_max_upload_size_mb() == 10

    def test_05_upload_rejects_invalid_access_scope(self, monkeypatch):
        _, _, admin_token = _create_user_and_token("Admin")
        monkeypatch.setenv("R2_BUCKET_NAME", "dummy-bucket")
        monkeypatch.setenv("R2_ENDPOINT_URL", "https://dummy.r2.cloudflarestorage.com")

        res = client.post(
            "/documents/upload",
            headers={"Authorization": f"Bearer {admin_token}"},
            files={"file": ("scope.pdf", io.BytesIO(b"%PDF-1.4\n"), "application/pdf")},
            data={
                "title": "Bad Scope",
                "department": "IT",
                "document_type": "Policy",
                "access_scope": "invalid_scope",
            },
        )
        assert res.status_code == 400
        assert "Invalid access_scope" in res.json()["detail"]

    def test_06_query_validation_and_retrieval_sqlite_guard(self):
        _, _, emp_token = _create_user_and_token("Employee")
        headers = {"Authorization": f"Bearer {emp_token}"}

        assert client.post("/query", headers=headers, json={"question": "hi"}).status_code == 422
        assert client.post("/query", headers=headers, json={"question": "Valid question?", "top_k": 0}).status_code == 422
        assert client.post("/query", headers=headers, json={"question": "Valid question?", "top_k": 25}).status_code == 422

        with TestingSessionLocal() as session:
            assert search_similar_chunks(session, "test query", user_role="Employee") == []

    def test_07_admin_delete_records_audit_log_and_cascades(self):
        admin_id, _, admin_token = _create_user_and_token("Admin")
        with TestingSessionLocal() as session:
            doc = Document(
                document_id=f"DOC-AUD-{uuid.uuid4().hex[:6]}",
                title="Audit Delete Doc",
                filename="del.pdf",
                department="HR",
                document_type="SOP",
                storage_key="documents/del.pdf",
                access_scope="all_users",
                uploaded_by=admin_id,
            )
            session.add(doc)
            session.flush()
            session.add(DocumentChunk(document_id=doc.id, chunk_index=0, page_number=1, content="chunk"))
            session.commit()
            target_id = doc.id

        res = client.delete(f"/documents/{target_id}", headers={"Authorization": f"Bearer {admin_token}"})
        assert res.status_code == 200

        with TestingSessionLocal() as session:
            assert session.query(Document).filter_by(id=target_id).first() is None
            assert session.query(DocumentChunk).filter_by(document_id=target_id).count() == 0
            entry = (
                session.query(AuditLog)
                .filter_by(user_id=admin_id, action="document_deleted", resource_id=str(target_id))
                .first()
            )
            assert entry is not None

    def test_08_query_forwards_role_and_department_and_audit_logs_never_leak_tokens(self, monkeypatch):
        _, _, emp_token = _create_user_and_token("Employee")
        _, _, admin_token = _create_user_and_token("Admin")
        captured_calls = []

        def fake_search(db, query, top_k=4, department=None, user_role="Employee"):
            captured_calls.append({
                "query": query,
                "top_k": top_k,
                "department": department,
                "user_role": user_role,
            })
            return []

        monkeypatch.setattr("backend.api.main.search_similar_chunks", fake_search)

        res_emp = client.post(
            "/query",
            headers={"Authorization": f"Bearer {emp_token}"},
            json={"question": "What is the HR leave policy?", "department": "HR", "top_k": 3},
        )
        assert res_emp.status_code == 200
        assert res_emp.json()["has_sufficient_evidence"] is False

        res_adm = client.post(
            "/query",
            headers={"Authorization": f"Bearer {admin_token}"},
            json={"question": "What is the Executive memo?", "department": "Executive", "top_k": 5},
        )
        assert res_adm.status_code == 200

        assert captured_calls[0] == {
            "query": "What is the HR leave policy?",
            "top_k": 3,
            "department": "HR",
            "user_role": "Employee",
        }
        assert captured_calls[1] == {
            "query": "What is the Executive memo?",
            "top_k": 5,
            "department": "Executive",
            "user_role": "Admin",
        }

        with TestingSessionLocal() as session:
            for row in session.query(AuditLog).all():
                details = row.details or ""
                assert emp_token not in details
                assert admin_token not in details
                assert "Bearer " not in details

