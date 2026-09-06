import type { Metadata } from "next";
import Link from "next/link";
import "./globals.css";

export const metadata: Metadata = {
  title: "SignFlow — Production Planning",
  description: "Human-reviewed, agent-assisted production planning for architectural signage.",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>
        <header className="topbar">
          <Link href="/" className="brand" aria-label="SignFlow dashboard">
            <span className="brand-mark">SF</span>
            <span><strong>SignFlow</strong><small>Production planning</small></span>
          </Link>
          <nav>
            <Link href="/">Projects</Link>
            <Link href="/new" className="button button-primary">New project</Link>
          </nav>
        </header>
        <main>{children}</main>
      </body>
    </html>
  );
}

