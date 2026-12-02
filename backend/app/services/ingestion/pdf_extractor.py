"""Digital PDF text & KFS table extraction powered by pdfplumber."""

from io import BytesIO
import pdfplumber


def extract_pdf_text(pdf_bytes: bytes) -> str:
    """Extract page text and structured tables from digital loan/KFS PDFs."""
    chunks: list[str] = []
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

    return "\n\n".join(chunks).strip()
