import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Twiggy Genie — AI Food Ordering with MCP",
  description:
    "Order safely with natural language through Twiggy Genie, powered by an authenticated Streamable HTTP MCP server and server-side guardrails.",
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
