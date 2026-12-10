import { Link } from "react-router-dom";
import { ShieldCheck } from "lucide-react";

export function Footer() {
  return (
    <footer className="border-t border-blue-100 bg-slate-50">
      <div className="mx-auto flex max-w-6xl flex-col gap-4 px-4 py-8 sm:flex-row sm:items-center sm:justify-between sm:px-6">
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-5 w-5 text-blue-600" />
          <span className="text-sm font-bold text-slate-900">
            Loan<span className="text-blue-600">Safe</span>
          </span>
          <span className="text-xs text-slate-500">
            — Helping borrowers spot hidden loan risks before signing.
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-5 text-xs font-medium text-slate-600">
          <Link to="/" className="hover:text-blue-600">
            Home
          </Link>
          <Link to="/analyze" className="hover:text-blue-600">
            Check Agreement
          </Link>
          <Link to="/about" className="hover:text-blue-600">
            About & Contact
          </Link>
        </div>
      </div>
    </footer>
  );
}
