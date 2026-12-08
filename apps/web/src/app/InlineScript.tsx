"use client";

/**
 * A script that runs while the HTML is parsed, before the first paint (Next.js guide "Preventing
 * flash before hydration"). On the client it renders inert, so React does not run it twice.
 */
export function InlineScript({ html }: { html: string }) {
  return (
    <script
      type={typeof window === "undefined" ? "text/javascript" : "text/plain"}
      suppressHydrationWarning
      dangerouslySetInnerHTML={{ __html: html }}
    />
  );
}
