import type {
  AuditResponse,
  LoanType,
  PreBounceAlert,
  StandardizedLoanData,
  VoiceResponse,
} from "./types";

const API_BASE =
  process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://localhost:8000/api/v1";

async function parseJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    const errText = await res.text();
    throw new Error(errText || `Request failed with status ${res.status}`);
  }
  return res.json() as Promise<T>;
}

export async function auditContractText(
  contractText: string,
  loanTypeHint?: LoanType
): Promise<AuditResponse> {
  const res = await fetch(`${API_BASE}/audit/text`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      contract_text: contractText,
      loan_type_hint: loanTypeHint ?? null,
    }),
  });
  return parseJson<AuditResponse>(res);
}

export async function auditUploadedFile(
  file: File,
  loanTypeHint?: LoanType
): Promise<AuditResponse> {
  const form = new FormData();
  form.append("file", file);
  if (loanTypeHint) {
    form.append("loan_type_hint", loanTypeHint);
  }
  const res = await fetch(`${API_BASE}/audit/upload`, {
    method: "POST",
    body: form,
  });
  return parseJson<AuditResponse>(res);
}

export async function confirmOcrAndReaudit(
  auditId: string,
  loanData: StandardizedLoanData
): Promise<AuditResponse> {
  const res = await fetch(`${API_BASE}/audit/confirm`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ audit_id: auditId, loan_data: loanData }),
  });
  return parseJson<AuditResponse>(res);
}

export async function fetchVernacularVoice(
  bullets: string[],
  language: "en" | "hi" | "hinglish" | "mr" | "gu"
): Promise<VoiceResponse> {
  const res = await fetch(`${API_BASE}/voice/explain`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ summary_bullets: bullets, language }),
  });
  return parseJson<VoiceResponse>(res);
}

export async function checkPreBounce(payload: {
  scheduled_debit_inr: number;
  available_balance_inr: number;
  hours_until_debit: number;
  estimated_bounce_fee_inr: number;
}): Promise<PreBounceAlert> {
  const res = await fetch(`${API_BASE}/defense/pre-bounce`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseJson<PreBounceAlert>(res);
}
