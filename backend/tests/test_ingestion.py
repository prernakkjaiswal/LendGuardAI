"""Tests for digital PDF extraction and OpenCV receipt preprocessing."""

from io import BytesIO
from PIL import Image, ImageDraw
from fastapi.testclient import TestClient

from app.main import app
from app.services.ingestion.ocr_extractor import preprocess_receipt_image
from app.services.ingestion.pdf_extractor import extract_pdf_text


client = TestClient(app)


def _build_minimal_pdf(text: str) -> bytes:
    """Create a valid single-page PDF containing selectable ASCII text."""
    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 50 750 Td ({escaped}) Tj ET".encode("latin-1")

    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n",
        f"4 0 obj << /Length {len(stream)} >>\nstream\n".encode("latin-1")
        + stream
        + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]

    buf = BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets = []
    for obj in objects:
        offsets.append(buf.tell())
        buf.write(obj)

    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode("latin-1"))
    for off in offsets:
        buf.write(f"{off:010d} 00000 n \n".encode("latin-1"))
    buf.write(
        f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode(
            "latin-1"
        )
    )
    return buf.getvalue()


def test_pdf_extractor_and_upload_endpoint():
    pdf_bytes = _build_minimal_pdf(
        "Key Facts Statement Sanctioned Amount: Rs 150000 Interest Rate: 14% Tenure: 12 months"
    )
    extracted = extract_pdf_text(pdf_bytes)
    assert "Sanctioned Amount: Rs 150000" in extracted

    res = client.post(
        "/api/v1/audit/upload",
        files={"file": ("kfs_loan.pdf", pdf_bytes, "application/pdf")},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["financial_breakdown"]["sanctioned_amount_inr"] == 150000.0


def test_opencv_receipt_preprocessing_outputs_binary_image():
    img = Image.new("RGB", (640, 320), color=(245, 245, 245))
    draw = ImageDraw.Draw(img)
    draw.text((30, 40), "Gold Loan Rs 100000 22K", fill=(20, 20, 20))
    buf = BytesIO()
    img.save(buf, format="PNG")

    processed = preprocess_receipt_image(buf.getvalue())
    assert processed.ndim == 2
    assert processed.shape[0] >= 320
    assert processed.shape[1] >= 1200


def test_corrupt_pdf_returns_clean_422_and_rapidocr_mock_works(monkeypatch):
    bad_res = client.post(
        "/api/analyze/upload",
        files={"file": ("broken.pdf", b"not-a-valid-pdf", "application/pdf")},
    )
    assert bad_res.status_code == 422
    assert "Could not read the PDF" in bad_res.json()["detail"]

    # Verify /api/analyze/upload handles image OCR output cleanly
    from app.services.ingestion.ocr_extractor import OcrExtractionOutput

    monkeypatch.setattr(
        "app.api.v1.routes.audit.extract_receipt_ocr",
        lambda _bytes: OcrExtractionOutput(
            raw_text="Gold Loan Receipt\nSanctioned Amount: Rs 120000\nInterest Rate: 14% bullet\nTenure: 6 months\n",
            confidences=[],
            needs_confirmation=False,
        ),
    )
    img = Image.new("RGB", (300, 150), color=(255, 255, 255))
    buf = BytesIO()
    img.save(buf, format="PNG")
    img_res = client.post(
        "/api/analyze/upload",
        files={"file": ("receipt.png", buf.getvalue(), "image/png")},
    )
    assert img_res.status_code == 200
    assert img_res.json()["financial_breakdown"]["sanctioned_amount_inr"] == 120000.0
