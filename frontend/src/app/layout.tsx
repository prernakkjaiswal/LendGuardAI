import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "LendGuard AI — Indian Loan Risk Auditor & KFS Protection",
  description:
    "Audit Indian retail, gold, and MSME loan agreements against RBI KFS rules with deterministic True APR math and vernacular voice explanations.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body className="min-h-screen antialiased">{children}</body>
    </html>
  );
}
