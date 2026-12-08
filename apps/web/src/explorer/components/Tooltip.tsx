"use client";

export interface TooltipContent {
  title: string;
  value: string | null;
  unit: string;
  meta: string;
  extra: string | null;
}

/** Hover readout (desktop). The value leads; the same numbers are in the panel and the table. */
export function Tooltip({
  x,
  y,
  content,
  bounds,
}: {
  x: number;
  y: number;
  content: TooltipContent;
  bounds: { width: number; height: number };
}) {
  const left = Math.min(x + 16, bounds.width - 300);
  const top = Math.min(y + 18, bounds.height - 140);
  return (
    <div
      role="tooltip"
      className="pointer-events-none absolute z-20 w-max max-w-[290px] rounded-lg border border-line bg-surface px-3 pb-2.5 pt-2 shadow-[var(--shadow-float)]"
      style={{ left, top }}
    >
      <div className="text-xs text-ink-2">{content.title}</div>
      <div className="text-lg font-semibold leading-[26px] [font-variant-numeric:proportional-nums]">
        {content.value ?? "No figure"}{" "}
        {content.value && <span className="text-sm font-normal text-ink-2">{content.unit}</span>}
      </div>
      <div className="text-xs text-ink-3">{content.meta}</div>
      {content.extra && (
        <p className="mt-1.5 border-t border-line pt-1.5 text-xs text-ink-2">{content.extra}</p>
      )}
    </div>
  );
}
