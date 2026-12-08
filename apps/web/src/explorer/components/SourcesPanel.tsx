"use client";

import { useEffect, useRef } from "react";
import type { Manifest, Source } from "../data";
import { Icon } from "./icons";

/** Every source behind the map, its licence status, and the attributions the licences require. */
export function SourcesPanel({
  sources,
  manifest,
  onClose,
}: {
  sources: Record<string, Source>;
  manifest: Manifest;
  onClose: () => void;
}) {
  const close = useRef<HTMLButtonElement>(null);
  useEffect(() => {
    close.current?.focus();
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);
  return (
    <aside
      aria-label="Sources"
      className="fixed inset-y-0 right-0 z-50 w-full max-w-[440px] overflow-y-auto border-l border-line bg-surface px-6 pb-8 pt-4 shadow-[var(--shadow-float)]"
    >
      <div className="flex items-center justify-between">
        <h2 className="font-serif text-2xl font-semibold">Sources</h2>
        <button
          ref={close}
          type="button"
          onClick={onClose}
          aria-label="Close sources"
          className="-mr-2 grid h-11 w-11 place-items-center rounded-lg text-ink-2 hover:bg-sunken"
        >
          <Icon name="close" />
        </button>
      </div>
      <p className="mt-2 text-sm text-ink-2">
        Every number on the map comes from the census tables below, re-expressed by the census
        office on 2011 districts. Open any place and select ⓘ to see the exact cell.
      </p>
      {Object.entries(sources).map(([id, s]) => (
        <section key={id} className="mt-5 border-t border-line pt-4">
          <h3 className="text-sm font-semibold">
            {s.census ? `${s.census}, ${s.title}` : s.title}
          </h3>
          <dl className="mt-1.5 grid grid-cols-[96px_1fr] gap-x-3 gap-y-1 text-sm">
            <dt className="text-xs leading-5 text-ink-3">Publisher</dt>
            <dd>{s.publisher}</dd>
            <dt className="text-xs leading-5 text-ink-3">Licence</dt>
            <dd>{s.licence}</dd>
            {s.files && (
              <>
                <dt className="text-xs leading-5 text-ink-3">Files</dt>
                <dd>
                  {Object.keys(s.files).length} file{Object.keys(s.files).length === 1 ? "" : "s"},
                  retrieved{" "}
                  {[...new Set(Object.values(s.files).map((f) => f.retrievedAt))].join(", ")}
                </dd>
              </>
            )}
            {s.use && (
              <>
                <dt className="text-xs leading-5 text-ink-3">Used for</dt>
                <dd>{s.use}</dd>
              </>
            )}
          </dl>
        </section>
      ))}
      <section className="mt-5 border-t border-line pt-4 text-sm">
        <h3 className="font-semibold">Map</h3>
        <p className="mt-1 text-ink-2">{manifest.attribution.boundaries}</p>
        <p className="mt-1 text-ink-2">{manifest.attribution.approximateNote}</p>
        <p className="mt-1 text-ink-2">
          Basemap: © OpenStreetMap contributors, via Protomaps. It shows land, water and town names
          only; every border is drawn from the sources above.
        </p>
        <p className="mt-1 text-ink-3">
          Data bundle {manifest.bundle}@{manifest.version} (code {manifest.code}).
        </p>
      </section>
    </aside>
  );
}
