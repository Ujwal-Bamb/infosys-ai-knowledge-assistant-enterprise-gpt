from datetime import datetime

from pydantic import BaseModel, ConfigDict


class DocumentResponse(BaseModel):
    id: int
    document_id: str | None = None
    title: str
    filename: str
    department: str | None = None
    document_type: str | None = None
    access_scope: str = "all_users"
    uploaded_at: datetime
    page_count: int = 1
    chunk_count: int = 0

    model_config = ConfigDict(from_attributes=True)