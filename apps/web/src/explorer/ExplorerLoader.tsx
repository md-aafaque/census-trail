"use client";

import dynamic from "next/dynamic";

/** The explorer reads the browser (map, URL, theme), so it renders only there. */
const Explorer = dynamic(() => import("./Explorer"), {
  ssr: false,
  loading: () => (
    <div className="grid h-full place-items-center" aria-busy="true">
      <p className="text-sm text-ink-2">Loading the census data…</p>
    </div>
  ),
});

export function ExplorerLoader() {
  return <Explorer />;
}
