"use client";

import { useEffect, useState } from "react";
import { fetchJson, type Manifest, type Source } from "@/explorer/data";
import { SourceList } from "@/explorer/components/SourceList";

/** The sources, read from the same data bundle as the map, so the two never disagree. */
export function SourcesBody() {
  const [data, setData] = useState<{
    sources: Record<string, Source>;
    manifest: Manifest;
  } | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    Promise.all([
      fetchJson<Record<string, Source>>("sources.json"),
      fetchJson<Manifest>("manifest.json"),
    ])
      .then(([sources, manifest]) => {
        setData({ sources, manifest });
        // Opened from a provenance link: go to that source once it is on the page.
        const target = window.location.hash.slice(1);
        if (target) requestAnimationFrame(() => document.getElementById(target)?.scrollIntoView());
      })
      .catch((e: unknown) => setError(e instanceof Error ? e.message : String(e)));
  }, []);
  if (error)
    return <p className="mt-6 text-sm text-ink-2">The sources could not be loaded: {error}</p>;
  if (!data) return <p className="mt-6 text-sm text-ink-2">Loading the sources…</p>;
  return <SourceList sources={data.sources} manifest={data.manifest} files />;
}
