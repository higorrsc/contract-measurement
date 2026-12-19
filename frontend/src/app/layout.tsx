import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Contract Measurement & Cost Allocation",
  description: "Contract balance ledger, measurement bulletins, and hierarchical cost allocation",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
