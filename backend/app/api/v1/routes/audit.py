"""FastAPI v1 routes for loan auditing, OCR confirmation, voice, pre-bounce, and extension."""

import asyncio
import uuid
from typing import Optional

from fastapi import APIRouter, File, Form, HTTPException, UploadFile

from app.core.config import get_settings
from app.schemas.audit import (
    AuditResponse,
    ContactRequest,
    ContactResponse,
    ExtensionScanRequest,
    ExtensionScanResponse,
    OcrConfirmRequest,
    PreBounceAlert,
    TextAuditRequest,
    VoiceRequest,
    VoiceResponse,
)
from app.schemas.loan import LoanType
from app.services.audit_pipeline import (
    run_audit_from_loan_data,
    run_audit_from_text,
    scan_extension_dom,
)
from app.services.defense.pre_bounce import PreBounceCheckRequest, evaluate_pre_bounce_risk
from app.services.ingestion.ocr_extractor import extract_receipt_ocr
from app.services.ingestion.pdf_extractor import extract_pdf_text, render_pdf_pages_as_png
from app.services.llm.extractor import extract_standardized_loan
from app.services.redaction.pii_scrubber import scrub_pii
from app.services.voice.vernacular_tts import synthesize_vernacular_voice


router = APIRouter(tags=["LendGuard AI"])


@router.post("/audit/text", response_model=AuditResponse)
async def audit_contract_text(payload: TextAuditRequest) -> AuditResponse:
    """Scrub PII, extract StandardizedLoanData, compute True APR, and flag RBI risks."""
    return await asyncio.to_thread(
        run_audit_from_text,
        payload.contract_text,
        payload.loan_type_hint,
    )


@router.post("/audit/upload", response_model=AuditResponse)
async def audit_uploaded_document(
    file: UploadFile = File(...),
    loan_type_hint: Optional[LoanType] = Form(default=None),
) -> AuditResponse:
    """Audit an uploaded digital PDF, scanned receipt image, or plain-text contract."""
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    max_bytes = get_settings().max_upload_mb * 1024 * 1024
    if len(content) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Uploaded file exceeds {get_settings().max_upload_mb} MB limit.",
        )

    filename = (file.filename or "").lower()
    content_type = (file.content_type or "").lower()

    if filename.endswith(".pdf") or "pdf" in content_type:
        try:
            raw_text = await asyncio.to_thread(extract_pdf_text, content)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        if raw_text:
            return await asyncio.to_thread(run_audit_from_text, raw_text, loan_type_hint)

        # Scanned PDF fallback: render first few pages and run OCR
        page_images = await asyncio.to_thread(render_pdf_pages_as_png, content, 3)
        if not page_images:
            raise HTTPException(
                status_code=422,
                detail="No selectable text found in PDF. If this is a scanned PDF, upload page images or paste text.",
            )

        ocr_texts: list[str] = []
        all_confidences = []
        try:
            for img_bytes in page_images:
                ocr_out = await asyncio.to_thread(extract_receipt_ocr, img_bytes)
                if ocr_out.raw_text.strip():
                    ocr_texts.append(ocr_out.raw_text)
                    all_confidences.extend(ocr_out.confidences)
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc

        combined_ocr = "\n".join(ocr_texts).strip()
        if not combined_ocr:
            raise HTTPException(
                status_code=422,
                detail="No readable text found in scanned PDF. Please upload a clearer scan or paste text.",
            )
        redaction = scrub_pii(combined_ocr)
        loan = await asyncio.to_thread(
            extract_standardized_loan,
            redaction.redacted_text,
            loan_type_hint,
            redaction.redaction_count,
        )
        loan.ocr_confidences = all_confidences
        return await asyncio.to_thread(run_audit_from_loan_data, loan)

    if any(
        filename.endswith(ext) for ext in (".png", ".jpg", ".jpeg", ".webp", ".bmp")
    ) or content_type.startswith("image/"):
        try:
            ocr_out = await asyncio.to_thread(extract_receipt_ocr, content)
        except RuntimeError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        if not ocr_out.raw_text.strip():
            raise HTTPException(
                status_code=422,
                detail="OCR could not read text from image. Please upload a clearer photo.",
            )
        redaction = scrub_pii(ocr_out.raw_text)
        loan = await asyncio.to_thread(
            extract_standardized_loan,
            redaction.redacted_text,
            loan_type_hint,
            redaction.redaction_count,
        )
        loan.ocr_confidences = ocr_out.confidences
        return await asyncio.to_thread(run_audit_from_loan_data, loan)

    if filename.endswith(".txt") or content_type.startswith("text/"):
        raw_text = content.decode("utf-8", errors="ignore")
        return await asyncio.to_thread(run_audit_from_text, raw_text, loan_type_hint)

    raise HTTPException(
        status_code=415,
        detail="Unsupported file format. Upload PDF, PNG/JPG receipt image, or TXT.",
    )


@router.post("/audit/confirm", response_model=AuditResponse)
async def confirm_ocr_and_reaudit(payload: OcrConfirmRequest) -> AuditResponse:
    """Re-run exact financial math and RBI checks after borrower confirms OCR numbers."""
    return await asyncio.to_thread(run_audit_from_loan_data, payload.loan_data)


@router.post("/voice/explain", response_model=VoiceResponse)
async def explain_in_vernacular_voice(payload: VoiceRequest) -> VoiceResponse:
    """Generate regional script and audio explanation (Hindi/Hinglish/Marathi/Gujarati)."""
    return await asyncio.to_thread(
        synthesize_vernacular_voice,
        payload.summary_bullets,
        payload.language,
    )


@router.post("/defense/pre-bounce", response_model=PreBounceAlert)
async def check_pre_bounce(payload: PreBounceCheckRequest) -> PreBounceAlert:
    """Evaluate Account Aggregator balance vs upcoming NACH/auto-debit amount."""
    return evaluate_pre_bounce_risk(payload)


@router.post("/extension/scan", response_model=ExtensionScanResponse)
async def scan_extension_page(payload: ExtensionScanRequest) -> ExtensionScanResponse:
    """Scan web lending/e-sign DOM controls and permission prompts for dark patterns."""
    return await asyncio.to_thread(scan_extension_dom, payload)


# ---------------------------------------------------------------------------
# Compatibility aliases for the Vite frontend (/api/analyze/* & /api/contact)
# ---------------------------------------------------------------------------
@router.post("/analyze/text", response_model=AuditResponse)
async def analyze_contract_text_alias(payload: TextAuditRequest) -> AuditResponse:
    return await audit_contract_text(payload)


@router.post("/analyze/upload", response_model=AuditResponse)
async def analyze_uploaded_document_alias(
    file: UploadFile = File(...),
    loan_type_hint: Optional[LoanType] = Form(default=None),
) -> AuditResponse:
    return await audit_uploaded_document(file=file, loan_type_hint=loan_type_hint)


@router.post("/analyze/confirm", response_model=AuditResponse)
async def confirm_ocr_and_reaudit_alias(payload: OcrConfirmRequest) -> AuditResponse:
    return await confirm_ocr_and_reaudit(payload)


@router.post("/contact", response_model=ContactResponse)
async def submit_contact(payload: ContactRequest) -> ContactResponse:
    ticket = f"LS-{str(uuid.uuid4())[:8].upper()}"
    return ContactResponse(
        ticket_id=ticket,
        status="received",
        message=f"Thank you, {payload.name}. Your inquiry ({ticket}) has been logged.",
    )
