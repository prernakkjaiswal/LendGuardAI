import { Link } from "react-router-dom";
import {
  ArrowRight,
  Calculator,
  CheckCircle2,
  FileSearch,
  FileText,
  Lock,
  ShieldAlert,
} from "lucide-react";

const FEATURES = [
  {
    icon: Calculator,
    title: "True APR & Total Cost",
    description:
      "Reveals upfront deductions, processing cuts, and your real effective interest rate vs. the advertised rate.",
  },
  {
    icon: ShieldAlert,
    title: "Hidden Clause Detection",
    description:
      "Flags missing cost sheets (KFS), pre-checked insurance add-ons, steep foreclosure fees, and unfair collateral traps.",
  },
  {
    icon: FileText,
    title: "Plain-English Summary",
    description:
      "Translates dense contract terms into simple bullet points and drafts a 1-click clarification letter to your lender.",
  },
  {
    icon: Lock,
    title: "Privacy-First Redaction",
    description:
      "Automatically masks names, PAN, phone numbers, and account IDs before scanning your loan terms.",
  },
];

const STEPS = [
  {
    step: "1",
    title: "Upload or Paste Agreement",
    detail: "Drop a loan PDF, pawn receipt image, TXT file, or paste contract text.",
  },
  {
    step: "2",
    title: "Click Analyze Agreement",
    detail: "LoanSafe computes exact payback math and checks for hidden clauses.",
  },
  {
    step: "3",
    title: "Review Risks Before Signing",
    detail: "Inspect cost cards, risk tables, and copy a negotiation letter if needed.",
  },
];

export function HomePage() {
  return (
    <div className="bg-white">
      {/* Hero Section */}
      <section className="border-b border-blue-100 bg-gradient-to-b from-blue-50/80 via-white to-white">
        <div className="mx-auto max-w-6xl px-4 py-16 sm:px-6 lg:py-24">
          <div className="mx-auto max-w-3xl text-center">
            <span className="inline-flex items-center gap-1.5 rounded-full border border-blue-200 bg-blue-50 px-3.5 py-1 text-xs font-semibold text-blue-700">
              <FileSearch className="h-3.5 w-3.5" />
              Borrower Loan Risk Checker
            </span>

            <h1 className="mt-5 text-4xl font-extrabold tracking-tight text-slate-900 sm:text-5xl">
              Loan<span className="text-blue-600">Safe</span>
            </h1>

            <p className="mt-4 text-lg text-slate-600 sm:text-xl">
              Check any loan agreement for hidden fees, inflated interest rates,
              and risky clauses before you sign.
            </p>

            <div className="mt-8 flex flex-col items-center justify-center gap-3 sm:flex-row">
              <Link
                to="/analyze"
                className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-blue-600 px-6 py-3.5 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-700 sm:w-auto"
              >
                Check My Loan Agreement
                <ArrowRight className="h-4 w-4" />
              </Link>
              <a
                href="#how-it-works"
                className="inline-flex w-full items-center justify-center rounded-xl border border-blue-200 bg-white px-6 py-3.5 text-sm font-semibold text-blue-700 transition hover:bg-blue-50 sm:w-auto"
              >
                See How It Works
              </a>
            </div>

            <div className="mt-8 flex flex-wrap items-center justify-center gap-x-6 gap-y-2 text-xs font-medium text-slate-500">
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="h-4 w-4 text-blue-600" />
                Supports PDF, Receipt Images & Text
              </span>
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="h-4 w-4 text-blue-600" />
                No Legal Jargon
              </span>
              <span className="inline-flex items-center gap-1.5">
                <CheckCircle2 className="h-4 w-4 text-blue-600" />
                Built-in Privacy Masking
              </span>
            </div>
          </div>
        </div>
      </section>

      {/* Features Section */}
      <section className="mx-auto max-w-6xl px-4 py-14 sm:px-6">
        <div className="max-w-2xl">
          <h2 className="text-2xl font-bold tracking-tight text-slate-900">
            Everything you need to spot unfair loan terms
          </h2>
          <p className="mt-2 text-sm text-slate-600">
            Borrowers often discover extra deductions and penalty rules after
            signing. LoanSafe brings them to light in seconds.
          </p>
        </div>

        <div className="mt-8 grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {FEATURES.map((feature) => {
            const Icon = feature.icon;
            return (
              <div
                key={feature.title}
                className="rounded-2xl border border-blue-100 bg-white p-6 shadow-sm transition hover:border-blue-200 hover:shadow-md"
              >
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-blue-50 text-blue-600">
                  <Icon className="h-5 w-5" />
                </div>
                <h3 className="mt-4 text-base font-semibold text-slate-900">
                  {feature.title}
                </h3>
                <p className="mt-2 text-sm leading-relaxed text-slate-600">
                  {feature.description}
                </p>
              </div>
            );
          })}
        </div>
      </section>

      {/* 3-Step Strip */}
      <section
        id="how-it-works"
        className="border-t border-blue-100 bg-blue-50/50 py-14"
      >
        <div className="mx-auto max-w-6xl px-4 sm:px-6">
          <div className="flex flex-col items-start justify-between gap-4 sm:flex-row sm:items-end">
            <div>
              <h2 className="text-2xl font-bold tracking-tight text-slate-900">
                How LoanSafe works in 3 simple steps
              </h2>
              <p className="mt-1 text-sm text-slate-600">
                Go from a confusing agreement to a clear breakdown in under a
                minute.
              </p>
            </div>
            <Link
              to="/analyze"
              className="inline-flex items-center gap-1.5 text-sm font-semibold text-blue-600 hover:text-blue-700"
            >
              Open Loan Checker <ArrowRight className="h-4 w-4" />
            </Link>
          </div>

          <div className="mt-8 grid grid-cols-1 gap-5 md:grid-cols-3">
            {STEPS.map((item) => (
              <div
                key={item.step}
                className="rounded-2xl border border-blue-100 bg-white p-6 shadow-sm"
              >
                <span className="inline-flex h-8 w-8 items-center justify-center rounded-full bg-blue-600 text-sm font-bold text-white">
                  {item.step}
                </span>
                <h3 className="mt-4 text-base font-semibold text-slate-900">
                  {item.title}
                </h3>
                <p className="mt-1.5 text-sm text-slate-600">{item.detail}</p>
              </div>
            ))}
          </div>
        </div>
      </section>
    </div>
  );
}
