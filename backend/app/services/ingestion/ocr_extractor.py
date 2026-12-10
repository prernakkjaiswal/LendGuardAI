"""Image preprocessing (OpenCV) and scanned receipt OCR (EasyOCR / RapidOCR)."""

from dataclasses import dataclass
from functools import lru_cache
import numpy as np

from app.schemas.loan import OcrFieldConfidence


@dataclass
class OcrExtractionOutput:
    raw_text: str
    confidences: list[OcrFieldConfidence]
    needs_confirmation: bool


def preprocess_receipt_image(image_bytes: bytes) -> np.ndarray:
    """Clean scanned pawn tickets/receipts via grayscale, deskew, contrast & thresholding."""
    import cv2

    arr = np.frombuffer(image_bytes, dtype=np.uint8)
    img = cv2.imdecode(arr, cv2.IMREAD_COLOR)
    if img is None:
        raise ValueError("Unable to decode uploaded image bytes.")

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

    # Normalize resolution: upscale tiny receipts and cap huge phone photos to stay low-RAM on Render
    height, width = gray.shape[:2]
    max_dim = max(height, width)
    if max_dim < 1200:
        scale = 1200.0 / max_dim
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    elif max_dim > 1800:
        scale = 1800.0 / max_dim
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)

    # Contrast Limited Adaptive Histogram Equalization
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    enhanced = clahe.apply(gray)

    # Denoise + adaptive threshold
    denoised = cv2.bilateralFilter(enhanced, 7, 50, 50)
    thresh = cv2.adaptiveThreshold(
        denoised,
        255,
        cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY,
        31,
        11,
    )

    # Deskew based on foreground pixel angle
    coords = np.column_stack(np.where(thresh < 128))
    if len(coords) > 50:
        angle = cv2.minAreaRect(coords)[-1]
        if angle < -45:
            angle = -(90 + angle)
        else:
            angle = -angle
        if 0.5 < abs(angle) < 15.0:
            center = (thresh.shape[1] // 2, thresh.shape[0] // 2)
            matrix = cv2.getRotationMatrix2D(center, angle, 1.0)
            thresh = cv2.warpAffine(
                thresh,
                matrix,
                (thresh.shape[1], thresh.shape[0]),
                flags=cv2.INTER_CUBIC,
                borderMode=cv2.BORDER_REPLICATE,
            )

    return thresh


@lru_cache(maxsize=1)
def _get_ocr_backend() -> tuple[str, object]:
    try:
        import easyocr

        return ("easyocr", easyocr.Reader(["en", "hi"], gpu=False))
    except ImportError:
        pass

    try:
        from rapidocr_onnxruntime import RapidOCR

        return ("rapidocr", RapidOCR())
    except ImportError:
        pass

    raise RuntimeError(
        "No OCR engine installed on server. Install `rapidocr-onnxruntime` or `easyocr`, "
        "or upload a digital PDF / paste contract text."
    )


def extract_receipt_ocr(
    image_bytes: bytes,
    confidence_threshold: float = 0.78,
) -> OcrExtractionOutput:
    """Run OpenCV preprocessing + OCR (EasyOCR or RapidOCR) and flag low-confidence numbers."""
    processed = preprocess_receipt_image(image_bytes)
    backend_name, reader = _get_ocr_backend()

    if backend_name == "easyocr":
        raw_results = reader.readtext(processed, detail=1, paragraph=False)  # type: ignore[attr-defined]
        entries = [(text, float(conf)) for (_bbox, text, conf) in raw_results]
    else:
        raw_results, _ = reader(processed)  # type: ignore[misc]
        entries = [
            (str(item[1]), float(item[2]))
            for item in (raw_results or [])
            if len(item) >= 3
        ]

    lines: list[str] = []
    confidences: list[OcrFieldConfidence] = []
    needs_confirm = False

    for idx, (text, conf) in enumerate(entries):
        cleaned = text.strip()
        if not cleaned:
            continue
        lines.append(cleaned)
        has_digits = any(ch.isdigit() for ch in cleaned)
        if has_digits:
            low_conf = conf < confidence_threshold
            if low_conf:
                needs_confirm = True
            confidences.append(
                OcrFieldConfidence(
                    field_name=f"numeric_line_{idx + 1}",
                    extracted_value=cleaned,
                    confidence=round(conf, 3),
                    needs_confirmation=low_conf,
                )
            )

    return OcrExtractionOutput(
        raw_text="\n".join(lines),
        confidences=confidences,
        needs_confirmation=needs_confirm,
    )
