import Link from "next/link";
import type { ReactNode } from "react";

/** The frame of a reading page (sources, methodology): a quiet header and a single column. */
export function ContentPage({ children }: { children: ReactNode }) {
  return (
    <div className="min-h-full bg-paper text-ink">
      <header className="border-b border-line bg-surface">
        <nav
          aria-label="Site"
          className="mx-auto flex h-14 max-w-3xl items-center gap-5 px-5 text-sm"
        >
          <Link href="/" className="font-serif text-[21px] font-semibold tracking-tight">
            Census Trail
          </Link>
          <Link href="/" className="text-ink-2 hover:text-ink">
            Explorer
          </Link>
          <Link href="/sources" className="text-ink-2 hover:text-ink">
            Sources
          </Link>
          <Link href="/methodology" className="text-ink-2 hover:text-ink">
            Methodology
          </Link>
        </nav>
      </header>
      <main className="mx-auto max-w-3xl px-5 pb-16 pt-8">{children}</main>
    </div>
  );
}
