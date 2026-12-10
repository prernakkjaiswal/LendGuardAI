import type {
  AuditResponse,
  ContactPayload,
  ContactResponse,
  LoanType,
  PreBounceAlert,
  StandardizedLoanData,
  VoiceResponse,
} from "./types";

function resolveApiBase(raw?: string): string {
  const cleaned = raw?.trim().replace(/\/+$/, "");
  if (!cleaned) return "/api";
  const withProto = cleaned.startsWith("http") ? cleaned : `https://${cleaned}`;
  if (withProto.endsWith("/api") || withProto.endsWith("/api/v1")) {
    return withProto;
  }
  return `${withProto}/api`;
}

const API_BASE = resolveApiBase(import.meta.env.VITE_API_BASE_URL);

const HEALTH_URL = API_BASE.startsWith("http")
  ? `${new URL(API_BASE).origin}/health`
  : "/health";

export const BACKEND_DISPLAY_URL = API_BASE.startsWith("http")
  ? new URL(API_BASE).origin
  : "http://127.0.0.1:8000";

async function requestJson<T>(
  input: string,
  init?: RequestInit
): Promise<T> {
  let res: Response;
  try {
    res = await fetch(input, init);
  } catch {
    throw new Error(
      `Cannot reach the LoanSafe backend server at ${BACKEND_DISPLAY_URL}. If deployed on Render free tier, wait 30 seconds for wake-up and retry.`
    );
  }

  if (!res.ok) {
    const raw = await res.text();
    if (res.status >= 500 && (!raw || raw.includes("ECONNREFUSED"))) {
      throw new Error(
        `The LoanSafe backend server (${BACKEND_DISPLAY_URL}) is unavailable or waking up. Please retry in a few seconds.`
      );
    }
    if (raw.trim().startsWith("<")) {
      throw new Error(
        `Received HTML error page (HTTP ${res.status}) from ${input}. Check VITE_API_BASE_URL or wait for the Render backend to finish starting.`
      );
    }
    try {
      const parsed = JSON.parse(raw) as {
        detail?: string | Array<{ msg?: string }>;
      };
      if (typeof parsed.detail === "string") {
        throw new Error(parsed.detail);
      }
      if (Array.isArray(parsed.detail) && parsed.detail[0]?.msg) {
        throw new Error(parsed.detail[0].msg);
      }
    } catch (e) {
      if (e instanceof Error && raw.startsWith("{") && e.message !== raw) {
        throw e;
      }
    }
    throw new Error(raw || `Request failed with status ${res.status}`);
  }

  return res.json() as Promise<T>;
}

export async function checkBackendHealth(): Promise<{
  status: string;
  service: string;
}> {
  return requestJson<{ status: string; service: string }>(HEALTH_URL);
}

export async function analyzeLoanText(
  contractText: string,
  loanTypeHint?: LoanType
): Promise<AuditResponse> {
  return requestJson<AuditResponse>(`${API_BASE}/analyze/text`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      contract_text: contractText,
      loan_type_hint: loanTypeHint ?? null,
    }),
  });
}

export async function analyzeLoanFile(
  file: File,
  loanTypeHint?: LoanType
): Promise<AuditResponse> {
  const form = new FormData();
  form.append("file", file);
  if (loanTypeHint) {
    form.append("loan_type_hint", loanTypeHint);
  }
  return requestJson<AuditResponse>(`${API_BASE}/analyze/upload`, {
    method: "POST",
    body: form,
  });
}

export async function confirmOcrReaudit(
  auditId: string,
  loanData: StandardizedLoanData
): Promise<AuditResponse> {
  return requestJson<AuditResponse>(`${API_BASE}/analyze/confirm`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ audit_id: auditId, loan_data: loanData }),
  });
}

export async function fetchVoiceExplanation(
  bullets: string[],
  language: "en" | "hi" | "hinglish" | "mr" | "gu"
): Promise<VoiceResponse> {
  return requestJson<VoiceResponse>(`${API_BASE}/voice/explain`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ summary_bullets: bullets, language }),
  });
}

export async function checkPreBounce(payload: {
  scheduled_debit_inr: number;
  available_balance_inr: number;
  hours_until_debit: number;
  estimated_bounce_fee_inr: number;
}): Promise<PreBounceAlert> {
  return requestJson<PreBounceAlert>(`${API_BASE}/defense/pre-bounce`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function submitContactForm(
  payload: ContactPayload
): Promise<ContactResponse> {
  return requestJson<ContactResponse>(`${API_BASE}/contact`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}
