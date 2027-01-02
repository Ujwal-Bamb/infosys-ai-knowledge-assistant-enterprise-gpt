import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.auth.security import hash_password, verify_password
from backend.database.models import Base, Role, User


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


def test_password_hash_and_verification(isolated_db):
    role = Role(name="Employee")
    isolated_db.add(role)
    isolated_db.flush()

    raw_password = "DemoPass123!"
    stored_hash = hash_password(raw_password)
    user = User(
        full_name="Demo User",
        email="demo_login_test@example.com",
        hashed_password=stored_hash,
        role_id=role.id,
        is_active=True,
    )
    isolated_db.add(user)
    isolated_db.commit()

    fetched = isolated_db.query(User).filter(User.email == "demo_login_test@example.com").first()
    assert fetched is not None
    assert fetched.hashed_password.startswith("$2")
    assert verify_password(raw_password, fetched.hashed_password) is True
    assert verify_password("WrongPassword!", fetched.hashed_password) is False
