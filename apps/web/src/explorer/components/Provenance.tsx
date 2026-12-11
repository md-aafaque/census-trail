"use client";

import type { ProvenanceModel } from "../provenance";
import { Icon } from "./icons";

/** "Where this number comes from", opened inline under the number (two interactions from the map). */
export function Provenance({
  model,
  unit,
  onClose,
}: {
  model: ProvenanceModel;
  unit: string;
  onClose: () => void;
}) {
  return (
    <div
      role="region"
      aria-label="Where this number comes from"
      className="mt-3 rounded-[10px] border border-line-strong bg-paper px-3.5 pb-3.5 pt-3"
    >
      <div className="flex items-center justify-between">
        <span className="text-xs font-semibold uppercase tracking-[0.06em] text-ink-2">
          Where this number comes from
        </span>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close"
          className="-mr-1.5 grid h-8 w-8 place-items-center rounded-lg text-ink-3 hover:bg-sunken"
        >
          <Icon name="close" size={18} />
        </button>
      </div>
      <div className="mt-2">
        <span className="text-lg font-semibold">{model.exact}</span>{" "}
        <span className="text-sm text-ink-2">{unit}</span>
      </div>
      {model.formula && <div className="text-sm text-ink-2">{model.formula}</div>}
      <dl className="mt-2.5 grid grid-cols-[88px_1fr] gap-x-3 gap-y-1.5 text-sm">
        {model.cells.map((cell) => (
          <div key={cell.label + cell.text} className="contents">
            <dt className="text-xs leading-5 text-ink-3">{cell.label}</dt>
            <dd>
              {cell.text}
              {cell.links.map((l) => (
                <a
                  key={l.href}
                  href={l.href}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="ml-1.5 inline-flex items-center gap-0.5 underline underline-offset-2"
                >
                  {l.label}
                  <Icon name="ext" size={14} />
                </a>
              ))}
            </dd>
          </div>
        ))}
        {model.method && (
          <>
            <dt className="text-xs leading-5 text-ink-3">Method</dt>
            <dd>
              {model.method}
              {model.methodHref && (
                <>
                  {" "}
                  <a href={model.methodHref} className="underline underline-offset-2">
                    How this is worked out
                  </a>
                </>
              )}
            </dd>
          </>
        )}
        <dt className="text-xs leading-5 text-ink-3">Kind of figure</dt>
        <dd>{model.kind}</dd>
      </dl>
      {model.notes.map((n) => (
        <details key={n.text} className="mt-2.5 text-sm">
          <summary className="cursor-pointer text-ink-2">{n.summary}</summary>
          <p className="mt-1 text-xs text-ink-3">Census note, verbatim: “{n.text}”</p>
        </details>
      ))}
      <p className="mt-2.5 text-xs text-ink-3">{model.retrieval}</p>
    </div>
  );
}
