# LendGuard AI



Loan contract risk auditor and borrower-protection platform built for Indian retail, MSME, and emergency lending under Reserve Bank of India (RBI) Key Facts Statement (KFS) and Gold/Silver Collateral rules.
working site is https://lendguard-frontend-kkxo.onrender.com/

## Project Structure

- `backend/` — FastAPI API, Pydantic `StandardizedLoanData` schema, `numpy-financial` True APR & Final Payable engine, PII scrubber, `pdfplumber` + OpenCV/`EasyOCR` ingestion, RBI compliance rule engine, ChromaDB/local RAG, Bhashini/Sarvam vernacular voice adapter, PMMY Mudra matcher, and Pre-Bounce defense.
- `frontend/` — Next.js App Router + Tailwind CSS borrower dashboard.
- `extension/` — Chrome Extension (Manifest V3) scanning lending checkout & e-sign pages for dark patterns, pre-checked add-ons, invasive permissions, and missing KFS.
- `ml/` — Synthetic 240-loan generator, unified dataset preparation (CUAD, LEDGAR, KanoonGPT, d-riti, ILDC, RBI circulars), QLoRA training script (`peft` + `bitsandbytes`), and baseline evaluator.
- `data/` — Curated RBI circulars corpus (`data/rbi_circulars/rbi_rules_corpus.json`), Indian gold price series (`data/gold_prices/india_gold_inr.json`), and synthetic dataset.

## Running Locally

### 1. Backend (FastAPI)

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Run tests:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

Optional OCR (`easyocr`) & ChromaDB (`chromadb`) extras:

```powershell
.\.venv\Scripts\python.exe -m pip install -e ".[ocr,rag]"
```

### 2. Frontend (Next.js)

```powershell
cd frontend
npm install
npm run dev
```

### 3. Chrome Extension (Manifest V3)

1. Open `chrome://extensions` and enable **Developer mode**.
2. Click **Load unpacked** and select `LendGuardAI/extension`.

### 4. ML Dataset & QLoRA Training

```powershell
python ml/generate_synthetic_loans.py
python ml/data_prep.py
python ml/eval.py
# On a CUDA GPU environment with ml/requirements.txt installed:
python ml/train_lora.py --epochs 3
```
