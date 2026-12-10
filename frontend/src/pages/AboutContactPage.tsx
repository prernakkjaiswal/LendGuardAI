import { useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Loader2,
  Mail,
  Send,
  ShieldCheck,
} from "lucide-react";
import { submitContactForm } from "@/services/api";
import type { ContactResponse } from "@/services/types";

export function AboutContactPage() {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [topic, setTopic] = useState("Agreement Question");
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submitted, setSubmitted] = useState<ContactResponse | null>(null);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitted(null);

    if (name.trim().length < 2) {
      setError("Please enter your name (at least 2 characters).");
      return;
    }
    if (!email.includes("@") || !email.includes(".")) {
      setError("Please enter a valid email address.");
      return;
    }
    if (message.trim().length < 10) {
      setError("Please describe your question in at least 10 characters.");
      return;
    }

    setLoading(true);
    try {
      const response = await submitContactForm({
        name: name.trim(),
        email: email.trim(),
        topic,
        message: message.trim(),
      });
      setSubmitted(response);
      setName("");
      setEmail("");
      setMessage("");
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Could not send your message. Please try again."
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="bg-slate-50/60 py-12">
      <div className="mx-auto grid max-w-6xl grid-cols-1 gap-8 px-4 sm:px-6 lg:grid-cols-5">
        {/* About LoanSafe */}
        <section className="space-y-5 lg:col-span-2">
          <div className="rounded-2xl border border-blue-100 bg-white p-6 shadow-sm">
            <div className="flex items-center gap-2.5">
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-600 text-white">
                <ShieldCheck className="h-5 w-5" />
              </span>
              <h1 className="text-xl font-bold text-slate-900">
                About Loan<span className="text-blue-600">Safe</span>
              </h1>
            </div>
            <p className="mt-4 text-sm leading-relaxed text-slate-600">
              LoanSafe is built to help everyday borrowers read past dense
              fine print. Before signing a gold loan, personal loan, vehicle
              loan, or business facility, you can inspect the real cash you will
              receive, the true effective APR, and any hidden penalty clauses.
            </p>
            <div className="mt-5 space-y-3 border-t border-slate-100 pt-4 text-xs text-slate-600">
              <div>
                <p className="font-semibold text-slate-900">
                  Deterministic Financial Math
                </p>
                <p className="mt-0.5">
                  All APR and total payback figures are computed with exact cash
                  flow formulas rather than guesswork.
                </p>
              </div>
              <div>
                <p className="font-semibold text-slate-900">
                  Privacy-First Handling
                </p>
                <p className="mt-0.5">
                  Names, IDs, and phone numbers are masked automatically before
                  running contract checks.
                </p>
              </div>
              <div>
                <p className="font-semibold text-slate-900">
                  Informational Guidance
                </p>
                <p className="mt-0.5">
                  LoanSafe provides educational risk insights and does not
                  replace formal legal counsel.
                </p>
              </div>
            </div>
          </div>
        </section>

        {/* Contact Form */}
        <section className="rounded-2xl border border-blue-100 bg-white p-6 shadow-sm lg:col-span-3">
          <div className="flex items-center gap-2">
            <Mail className="h-5 w-5 text-blue-600" />
            <h2 className="text-xl font-bold text-slate-900">Contact Us</h2>
          </div>
          <p className="mt-1 text-sm text-slate-600">
            Have a question about a loan term or feedback on LoanSafe? Send us a
            note below.
          </p>

          <form onSubmit={handleSubmit} className="mt-5 space-y-4">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <label className="block text-xs font-semibold text-slate-700">
                Full Name
                <input
                  type="text"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="Aarav Sharma"
                  required
                  className="mt-1.5 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm text-slate-900 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100"
                />
              </label>

              <label className="block text-xs font-semibold text-slate-700">
                Email Address
                <input
                  type="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="you@example.com"
                  required
                  className="mt-1.5 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm text-slate-900 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100"
                />
              </label>
            </div>

            <label className="block text-xs font-semibold text-slate-700">
              Topic
              <select
                value={topic}
                onChange={(e) => setTopic(e.target.value)}
                className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 text-sm text-slate-900 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100"
              >
                <option value="Agreement Question">Agreement Question</option>
                <option value="Report a Dark Pattern">
                  Report a Hidden Fee or Trap
                </option>
                <option value="Feature Feedback">Feature Feedback</option>
                <option value="General Support">General Support</option>
              </select>
            </label>

            <label className="block text-xs font-semibold text-slate-700">
              Message
              <textarea
                rows={4}
                value={message}
                onChange={(e) => setMessage(e.target.value)}
                placeholder="Tell us what you need help with..."
                required
                className="mt-1.5 w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm text-slate-900 focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-100"
              />
            </label>

            {error && (
              <div
                role="alert"
                className="flex items-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2.5 text-xs font-medium text-rose-800"
              >
                <AlertCircle className="h-4 w-4 shrink-0 text-rose-600" />
                {error}
              </div>
            )}

            {submitted && (
              <div className="flex items-start gap-2.5 rounded-xl border border-blue-200 bg-blue-50 px-4 py-3 text-xs text-blue-900">
                <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-blue-600" />
                <div>
                  <p className="font-semibold">
                    Message sent ({submitted.ticket_id})
                  </p>
                  <p className="mt-0.5">{submitted.message}</p>
                </div>
              </div>
            )}

            <button
              type="submit"
              disabled={loading}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-blue-700 disabled:opacity-60"
            >
              {loading ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin" />
                  Sending...
                </>
              ) : (
                <>
                  <Send className="h-4 w-4" />
                  Send Message
                </>
              )}
            </button>
          </form>
        </section>
      </div>
    </div>
  );
}
