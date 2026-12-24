"use client";

import { useEffect, useRef } from "react";
import type { Manifest, Source } from "../data";
import { Icon } from "./icons";
import { SourceList } from "./SourceList";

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
      <p className="mt-2 text-sm">
        <a href="/sources" className="underline underline-offset-2">
          Every file, with its addresses and checksums
        </a>
        {" · "}
        <a href="/methodology" className="underline underline-offset-2">
          How this site works out its figures
        </a>
      </p>
      <SourceList sources={sources} manifest={manifest} />
    </aside>
  );
}
