import pymupdf
import pytest

from ingestion_pipeline.document_parsing.pdf_parser import extract_text_from_pdf


@pytest.fixture
def sample_pdf(tmp_path):
    pdf_path = tmp_path / "sample.pdf"
    doc = pymupdf.open()
    page1 = doc.new_page()
    page1.insert_text((72, 72), "Page one enterprise policy text.")
    page2 = doc.new_page()
    page2.insert_text((72, 72), "Page two travel allowance text.")
    doc.save(pdf_path)
    doc.close()
    return pdf_path


def test_extract_text_from_pdf(sample_pdf):
    pages = extract_text_from_pdf(str(sample_pdf))
    assert len(pages) == 2
    assert pages[0]["page_number"] == 1
    assert "Page one enterprise policy text." in pages[0]["text"]
    assert pages[1]["page_number"] == 2
    assert "Page two travel allowance text." in pages[1]["text"]
