import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database.models import Base, Document, DocumentChunk, Role, User


@pytest.fixture
def isolated_db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    with Session() as db:
        yield db
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_document_and_chunk_storage(isolated_db):
    role = Role(name="Admin")
    isolated_db.add(role)
    isolated_db.flush()

    admin = User(
        full_name="Storage Admin",
        email="storage_admin@example.com",
        hashed_password="hashed-password-placeholder",
        role_id=role.id,
        is_active=True,
    )
    isolated_db.add(admin)
    isolated_db.flush()

    document = Document(
        document_id="DOC-STORAGE-TEST",
        title="HR Policy Handbook",
        filename="hr_policy.pdf",
        department="HR",
        document_type="Policy",
        storage_key="documents/hr_policy.pdf",
        access_scope="all_users",
        uploaded_by=admin.id,
    )
    isolated_db.add(document)
    isolated_db.flush()

    isolated_db.add_all([
        DocumentChunk(document_id=document.id, chunk_index=0, page_number=1, content="Leave guidelines."),
        DocumentChunk(document_id=document.id, chunk_index=1, page_number=2, content="Travel policy."),
    ])
    isolated_db.commit()

    fetched = isolated_db.query(Document).filter(Document.document_id == "DOC-STORAGE-TEST").first()
    assert fetched is not None
    assert fetched.title == "HR Policy Handbook"
    assert fetched.department == "HR"

    chunks = (
        isolated_db.query(DocumentChunk)
        .filter(DocumentChunk.document_id == fetched.id)
        .order_by(DocumentChunk.chunk_index)
        .all()
    )
    assert len(chunks) == 2
    assert [c.page_number for c in chunks] == [1, 2]
    assert chunks[0].content == "Leave guidelines."
