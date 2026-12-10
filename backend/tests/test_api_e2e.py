"""End-to-end FastAPI TestClient integration tests."""

from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_health_endpoint():
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_text_audit_gold_loan_end_to_end():
    payload = {
        "contract_text": (
            "Borrower Name: Meena Patel\n"
            "PAN: BNZPM2501F\n"
            "Gold Loan Pledge Receipt (No KFS provided)\n"
            "Sanctioned Amount: Rs 300000\n"
            "Interest Rate: 18% bullet\n"
            "Tenure: 6 months\n"
            "Processing Fee: Rs 5000 (not in KFS)\n"
            "Gross weight: 60g, 22K gold, stone deduction not itemized\n"
            "Assessed Value: Rs 350000\n"
            "LTV: 85.7%\n"
            "Auction notice period: 5 days\n"
            "Reserve price: 82%\n"
            "Surplus refund within 20 days\n"
        )
    }
    res = client.post("/api/v1/audit/text", json=payload)
    assert res.status_code == 200
    data = res.json()

    # PII stripped
    assert "Meena Patel" not in (data["loan_data"]["redacted_source_text"] or "")
    assert "BNZPM2501F" not in (data["loan_data"]["redacted_source_text"] or "")
    assert data["loan_data"]["pii_redaction_count"] >= 2

    # Deterministic math & RBI citations attached
    assert data["financial_breakdown"]["net_disbursed_cash_inr"] == 295000.0
    assert data["financial_breakdown"]["total_amount_payable_inr"] > 300000.0
    assert len(data["red_flags"]) >= 4
    assert all(len(f["citations"]) >= 1 for f in data["red_flags"])
    assert len(data["plain_summary_bullets"]) >= 4
    assert "In the end, you have to pay" in data["simple_total_cost_summary"]
    assert any(item.startswith("1. ") for item in data["simple_hidden_charges_list"])
    assert "Request" in data["negotiation_draft"]["subject"]


def test_upload_txt_and_confirm_ocr_endpoints():
    txt_bytes = (
        b"MSME Working Capital Loan\n"
        b"Sanctioned Amount: Rs 200000\n"
        b"Factor Rate: 1.25\n"
        b"Daily debit: Rs 2500\n"
        b"Tenure: 100 days\n"
    )
    upload_res = client.post(
        "/api/v1/audit/upload",
        files={"file": ("msme_loan.txt", txt_bytes, "text/plain")},
    )
    assert upload_res.status_code == 200
    audit = upload_res.json()
    assert audit["financial_breakdown"]["total_amount_payable_inr"] == 250000.0
    assert len(audit["alternative_schemes"]) >= 1

    confirm_res = client.post(
        "/api/v1/audit/confirm",
        json={"audit_id": audit["audit_id"], "loan_data": audit["loan_data"]},
    )
    assert confirm_res.status_code == 200


def test_voice_prebounce_and_extension_endpoints():
    voice_res = client.post(
        "/api/v1/voice/explain",
        json={
            "summary_bullets": ["Money in hand: Rs 95,000."],
            "language": "hinglish",
        },
    )
    assert voice_res.status_code == 200
    assert "Haath mein aane wala paisa" in voice_res.json()["translated_script"]

    bounce_res = client.post(
        "/api/v1/defense/pre-bounce",
        json={
            "scheduled_debit_inr": 5000,
            "available_balance_inr": 3200,
            "hours_until_debit": 24,
            "estimated_bounce_fee_inr": 590,
        },
    )
    assert bounce_res.status_code == 200
    assert bounce_res.json()["is_at_risk"] is True
    assert bounce_res.json()["shortfall_inr"] == 1800.0

    ext_res = client.post(
        "/api/v1/extension/scan",
        json={
            "page_url": "https://example-lender.in/checkout",
            "visible_text_snippet": "Instant Loan Checkout. Mobile: 9876543210.",
            "form_controls": [
                {
                    "label": "Add Credit Shield Insurance Rs 2,499",
                    "checked_by_default": True,
                    "hidden_or_small": False,
                },
                {
                    "label": "Agree to auto-debit mandate",
                    "checked_by_default": True,
                    "hidden_or_small": True,
                },
            ],
            "requested_permissions": ["Contacts", "SMS"],
        },
    )
    assert ext_res.status_code == 200
    ext_data = ext_res.json()
    assert ext_data["safe_to_proceed"] is False
    assert "9876543210" not in ext_data["redacted_snippet"]
    codes = {f["code"] for f in ext_data["findings"]}
    assert {
        "EXT_PRECHECKED_ADDON",
        "EXT_HIDDEN_CONSENT",
        "EXT_INVASIVE_PERMISSIONS",
        "EXT_NO_KFS_VISIBLE",
    }.issubset(codes)


def test_vite_frontend_aliases_and_cors_parsing(monkeypatch):
    from app.core.config import Settings

    monkeypatch.setenv("CORS_ORIGINS", "https://a.onrender.com, https://b.onrender.com")
    s = Settings()
    assert s.cors_origins == ["https://a.onrender.com", "https://b.onrender.com"]

    analyze_res = client.post(
        "/api/analyze/text",
        json={
            "contract_text": (
                "Personal Loan Agreement\n"
                "Sanctioned Amount: Rs 100000\n"
                "Interest Rate: 12% reducing\n"
                "Tenure: 12 months\n"
            )
        },
    )
    assert analyze_res.status_code == 200
    assert analyze_res.json()["financial_breakdown"]["sanctioned_amount_inr"] == 100000.0

    contact_res = client.post(
        "/api/contact",
        json={
            "name": "Asha Verma",
            "email": "asha@example.com",
            "topic": "Agreement Question",
            "message": "Please explain how processing fee affects APR.",
        },
    )
    assert contact_res.status_code == 200
    assert contact_res.json()["status"] == "received"
