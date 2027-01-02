import pymupdf
import pytest

from ingestion_pipeline.chunking.text_chunker import chunk_text
from ingestion_pipeline.document_parsing.pdf_parser import extract_text_from_pdf


@pytest.fixture
def multi_chunk_pdf(tmp_path):
    pdf_path = tmp_path / "multi_chunk.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    paragraph = (
        "Infosys enterprise knowledge management policy defines how internal "
        "documents are ingested, indexed, and retrieved securely. "
    ) * 15
    page.insert_textbox(pymupdf.Rect(50, 50, 550, 750), paragraph)
    doc.save(pdf_path)
    doc.close()
    return pdf_path


def test_chunk_text_from_pdf(multi_chunk_pdf):
    pages = extract_text_from_pdf(str(multi_chunk_pdf))
    chunks = chunk_text(pages, chunk_size=300, chunk_overlap=50)

    assert len(pages) == 1
    assert len(chunks) > 1
    assert [c["chunk_index"] for c in chunks] == list(range(len(chunks)))
    assert all(c["page_number"] == 1 for c in chunks)
    assert all(c["content"].strip() for c in chunks)
