"""Digital PDF text & KFS table extraction powered by pdfplumber, with scanned PDF render helper."""

from io import BytesIO
import pdfplumber


def extract_pdf_text(pdf_bytes: bytes) -> str:
    """Extract page text and structured tables from digital loan/KFS PDFs."""
    chunks: list[str] = []
    try:
        with pdfplumber.open(BytesIO(pdf_bytes)) as pdf:
            for page_num, page in enumerate(pdf.pages, start=1):
                page_text = (page.extract_text() or "").strip()
                if page_text:
                    chunks.append(f"--- Page {page_num} ---\n{page_text}")

                tables = page.extract_tables() or []
                for t_idx, table in enumerate(tables, start=1):
                    rows = [
                        " | ".join((cell or "").strip().replace("\n", " ") for cell in row)
                        for row in table
                        if any(cell and cell.strip() for cell in row)
                    ]
                    if rows:
                        chunks.append(f"[Table {page_num}.{t_idx}]\n" + "\n".join(rows))
    except Exception as exc:
        raise ValueError(
            "Could not read the PDF file. Please ensure it is not password-protected or corrupted."
        ) from exc

    return "\n\n".join(chunks).strip()


def render_pdf_pages_as_png(pdf_bytes: bytes, max_pages: int = 3) -> list[bytes]:
    """Render scanned PDF pages to PNG bytes via pypdfium2 for OCR fallback."""
    try:
        import pypdfium2 as pdfium
    except ImportError:
        return []

    pages_png: list[bytes] = []
    doc = pdfium.PdfDocument(pdf_bytes)
    try:
        count = min(len(doc), max_pages)
        for idx in range(count):
            page = doc[idx]
            bitmap = page.render(scale=2.0)
            pil_image = bitmap.to_pil()
            buf = BytesIO()
            pil_image.save(buf, format="PNG")
            pages_png.append(buf.getvalue())
    finally:
        doc.close()
    return pages_png
