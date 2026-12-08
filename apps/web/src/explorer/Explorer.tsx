"use client";

/**
 * The Phase 1 explorer (F-01, F-02, F-04, F-05). Everything shown comes from the india-web
 * bundle; the URL holds the shareable state.
 */
import dynamic from "next/dynamic";
import { useCallback, useEffect, useMemo, useState } from "react";
import type { FeatureCollection, Point } from "geojson";
import type { Topology } from "topojson-specification";
import { circleRadiusPx } from "@/design/scales";
import { layerVar, NO_FIGURE_TEXT, VAR_UNIT, VAR_TITLE, kindOfFigure } from "./copy";
import {
  fetchJson,
  observation,
  valuesPath,
  type Locators,
  type Manifest,
  type Note,
  type Source,
  type Unit,
  type ValuesDoc,
} from "./data";
import { formatVar } from "./format";
import { onScale, paintDistricts } from "./paint";
import { unitBounds, type Bounds } from "./bounds";
import { buildGeometry, CLAIM_BASE, type MapGeometry } from "./map/geometry";
import type { HoverInfo, Padding } from "./map/MapView";
import { useViewState } from "./state";
import { useTheme } from "./theme";
import { Legend } from "./components/Legend";
import { PlacePanel } from "./components/PlacePanel";
import { SourcesPanel } from "./components/SourcesPanel";
import { TableView } from "./components/TableView";
import { Timeline } from "./components/Timeline";
import { Tooltip, type TooltipContent } from "./components/Tooltip";
import { TopBar } from "./components/TopBar";

const MapView = dynamic(() => import("./map/MapView"), { ssr: false });

interface Core {
  manifest: Manifest;
  units: Unit[];
  geometry: MapGeometry;
  bounds: Map<string, Bounds>;
  notes: Record<string, Note>;
  sources: Record<string, Source>;
}

function useMedia(query: string): boolean {
  const [match, setMatch] = useState(() => window.matchMedia(query).matches);
  useEffect(() => {
    const m = window.matchMedia(query);
    const on = () => setMatch(m.matches);
    m.addEventListener("change", on);
    return () => m.removeEventListener("change", on);
  }, [query]);
  return match;
}

export default function Explorer() {
  const [state, update] = useViewState();
  const [theme, setTheme] = useTheme();
  const mobile = !useMedia("(min-width: 1024px)");
  const reducedMotion = useMedia("(prefers-reduced-motion: reduce)");
  const [core, setCore] = useState<Core | null>(null);
  const [docs, setDocs] = useState<Record<string, ValuesDoc>>({});
  const [locators, setLocators] = useState<Locators | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [hover, setHover] = useState<HoverInfo | null>(null);
  const [sourcesOpen, setSourcesOpen] = useState(false);
  const [focus, setFocus] = useState<{ bounds: Bounds; key: string } | null>(null);
  const [size, setSize] = useState({ width: 0, height: 0 });

  const varId = layerVar(state.layer, state.growth);
  const closeSources = useCallback(() => setSourcesOpen(false), []);
  // The link the page was opened with: its place is zoomed to once the shapes are in, and its
  // variable is fetched together with them.
  const [linkedPlace] = useState(state.place);
  const [firstVar] = useState(varId);
  const [mapReady, setMapReady] = useState(false);
  const onMapReady = useCallback(() => setMapReady(true), []);

  // Everything the first view needs, all at once: the map code, the shapes and the variable shown.
  useEffect(() => {
    void import("./map/MapView");
    const abort = new AbortController();
    (async () => {
      performance.mark("popmap:data-requested");
      const [manifest, unitsDoc, topology, notes, sources, first] = await Promise.all([
        fetchJson<Manifest>("manifest.json", abort.signal),
        fetchJson<{ units: Unit[] }>("units.json", abort.signal),
        fetchJson<Topology>("geo.topo.json", abort.signal),
        fetchJson<Record<string, Note>>("notes.json", abort.signal),
        fetchJson<Record<string, Source>>("sources.json", abort.signal),
        fetchJson<ValuesDoc>(valuesPath(firstVar), abort.signal),
      ]);
      performance.mark("popmap:data-received");
      const geometry = buildGeometry(topology, unitsDoc.units, manifest.geometry.claims);
      const bounds = unitBounds(unitsDoc.units, geometry);
      performance.mark("popmap:geometry-built");
      setDocs((d) => ({ ...d, [firstVar]: first }));
      setCore({ manifest, units: unitsDoc.units, geometry, bounds, notes, sources });
      const linked = linkedPlace ? bounds.get(linkedPlace) : undefined;
      if (linked) setFocus({ bounds: linked, key: `link-${linkedPlace}` });
    })().catch((e: unknown) => {
      if (!abort.signal.aborted) setError(e instanceof Error ? e.message : String(e));
    });
    return () => abort.abort();
  }, [linkedPlace, firstVar]);

  // A variable the reader switches to, at once; the others, and the cell locations, only once
  // the map is drawn, so they never slow the first view down.
  useEffect(() => {
    if (!core) return;
    const abort = new AbortController();
    const wanted = mapReady
      ? [varId, ...core.manifest.variables.filter((v) => v !== varId)]
      : [varId];
    (async () => {
      for (const v of wanted) {
        if (docs[v]) continue;
        const doc = await fetchJson<ValuesDoc>(valuesPath(v), abort.signal);
        setDocs((d) => ({ ...d, [v]: doc }));
      }
      if (mapReady && !locators) {
        setLocators(await fetchJson<Locators>("locators.json", abort.signal));
      }
    })().catch((e: unknown) => {
      if (!abort.signal.aborted) setError(e instanceof Error ? e.message : String(e));
    });
    return () => abort.abort();
    // Docs and locators already loaded are skipped inside, so they are not dependencies.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [core, varId, mapReady]);

  const doc = docs[varId];
  const index = useMemo(() => new Map((core?.units ?? []).map((u, i) => [u.id, i])), [core]);
  const selected = state.place ? (index.get(state.place) ?? null) : null;

  const painted = useMemo(
    () => (core && doc ? paintDistricts(doc, state.round, core.units, theme) : null),
    [core, doc, state.round, theme],
  );

  const circleMaxPx = mobile ? 10 : 18;
  const symbols = useMemo<FeatureCollection<Point, { r: number }> | null>(() => {
    if (!core || !doc || state.layer !== "population") return null;
    return {
      type: "FeatureCollection",
      features: core.units.flatMap((u, i) => {
        const obs = observation(doc, state.round, i);
        if (u.level !== "district" || !u.label || obs.value === null) return [];
        return [
          {
            type: "Feature" as const,
            geometry: { type: "Point" as const, coordinates: u.label },
            properties: { r: circleRadiusPx(obs.value, circleMaxPx) },
          },
        ];
      }),
    };
  }, [core, doc, state.layer, state.round, circleMaxPx]);

  const india = useMemo(() => {
    const persons = docs["pop.persons"];
    const out = new Map<number, { value: number | null; flags: string[] }>();
    if (!persons) return out;
    for (const r of persons.rounds) {
      const o = observation(persons, r, 0);
      out.set(r, { value: o.value, flags: o.flags });
    }
    return out;
  }, [docs]);

  const offRound = useMemo(() => {
    if (!core || !doc) return null;
    const byYear = new Map<number, Set<string>>();
    core.units.forEach((u, i) => {
      if (u.level !== "district") return;
      const o = observation(doc, state.round, i);
      if (o.status === "absent" || o.year === state.round) return;
      const parent = core.units[index.get(u.parent ?? "") ?? -1];
      if (!byYear.has(o.year)) byYear.set(o.year, new Set());
      byYear.get(o.year)?.add(parent?.name ?? "");
    });
    if (byYear.size === 0) return null;
    return [...byYear.entries()]
      .sort(([a], [b]) => a - b)
      .map(([y, names]) => `Counted in ${y}: ${[...names].sort().join(", ")}.`)
      .join(" ");
  }, [core, doc, index, state.round]);

  const rank = useMemo(() => {
    if (!core || !doc || selected === null || core.units[selected]?.level !== "district")
      return null;
    const values = core.units
      .map((u, i) => ({ u, o: observation(doc, state.round, i), i }))
      .filter((r) => r.u.level === "district" && onScale(varId, r.o))
      .sort((a, b) => (b.o.value as number) - (a.o.value as number));
    const at = values.findIndex((r) => r.i === selected);
    return at < 0 ? null : { rank: at + 1, of: values.length };
  }, [core, doc, selected, state.round, varId]);

  const choose = useCallback(
    (i: number | null, fly: boolean) => {
      if (!core) return;
      const unit = i === null ? null : core.units[i];
      update({ place: unit?.id ?? null });
      if (unit && fly) {
        const b = core.bounds.get(unit.id);
        if (b) setFocus({ bounds: b, key: `${unit.id}-${Date.now()}` });
      }
    },
    [core, update],
  );

  useEffect(() => {
    const on = () => setSize({ width: window.innerWidth, height: window.innerHeight });
    on();
    window.addEventListener("resize", on);
    return () => window.removeEventListener("resize", on);
  }, []);

  if (error) {
    return (
      <div className="grid h-full place-items-center p-8 text-center">
        <div>
          <p className="font-serif text-2xl font-semibold">The data could not be loaded</p>
          <p className="mt-2 text-sm text-ink-2">{error}</p>
        </div>
      </div>
    );
  }
  if (!core || !doc || !painted) {
    return (
      <div className="grid h-full place-items-center" aria-busy="true">
        <p className="text-sm text-ink-2">Loading the census data…</p>
      </div>
    );
  }

  // Keep India (or the open place) clear of the legend strip, the bottom sheet and the panel.
  const padding: Padding = mobile
    ? {
        top: 16,
        right: 12,
        bottom: selected !== null ? Math.round(size.height * 0.62) : 150,
        left: 12,
      }
    : { top: 28, right: selected !== null ? 428 : 28, bottom: 28, left: 28 };

  let tooltip: TooltipContent | null = null;
  if (hover && hover.id !== null && !mobile) {
    if (hover.id >= CLAIM_BASE) {
      tooltip = {
        title: "Territory claimed by India",
        value: null,
        unit: "",
        meta: "Not enumerated by the census",
        extra: "The census could not count this territory, so the map shows no figure here.",
      };
    } else {
      const unit = core.units[hover.id];
      const parent = core.units[index.get(unit.parent ?? "") ?? -1];
      const o = observation(doc, state.round, hover.id);
      const shown = onScale(varId, o);
      const note = o.notes[0] ? core.notes[o.notes[0]]?.summary : null;
      tooltip = {
        title: `${unit.name} · ${parent?.name ?? ""}`,
        value: o.value !== null ? formatVar(varId, o.value) : null,
        unit: VAR_UNIT[varId],
        meta:
          o.status === "value"
            ? `${o.year}${o.year !== state.round ? ` (census round ${state.round})` : ""} · ${kindOfFigure(o.valueClass, doc.derived)}`
            : `${state.round} · ${NO_FIGURE_TEXT[o.status]}`,
        extra:
          o.status === "value" && !shown && o.baseYear !== null
            ? `Growth over ${o.year - o.baseYear} years (${o.baseYear}–${o.year}): not on the per-census scale, which compares 10-year changes.${note ? ` ${note}` : ""}`
            : o.valueClass === "source-estimated" || o.status !== "value"
              ? note
              : null,
      };
    }
  }

  const bundle = { units: core.units, docs, notes: core.notes, sources: core.sources, locators };
  const mapLabel = `Map of India by district: ${VAR_TITLE[varId].toLowerCase()} in ${state.round}. The table view lists the same figures.`;

  return (
    <div className="fixed inset-0 flex flex-col bg-paper text-ink">
      <TopBar
        layer={state.layer}
        onLayer={(layer) => update({ layer })}
        units={core.units}
        onPick={(i) => choose(i, true)}
        view={state.view}
        onView={(view) => update({ view })}
        onSources={() => setSourcesOpen(true)}
        theme={theme}
        onTheme={setTheme}
        mobile={mobile}
      />
      <main
        className={`relative min-h-0 flex-1 overflow-hidden ${selected !== null ? "panel-open" : ""}`}
        style={{ background: "var(--map-water)" }}
      >
        <MapView
          geometry={core.geometry}
          claims={core.manifest.geometry.claims}
          theme={theme}
          paints={painted.paints}
          symbols={symbols}
          selected={selected}
          focus={focus}
          maxZoom={core.manifest.geometry.maxZoom}
          padding={padding}
          reducedMotion={reducedMotion}
          label={mapLabel}
          onHover={setHover}
          onSelect={(i) => choose(i, false)}
          onReady={onMapReady}
        />
        {state.view === "table" && (
          <TableView
            doc={doc}
            units={core.units}
            round={state.round}
            paints={painted.paints}
            onSelect={(i) => choose(i, false)}
          />
        )}
        {state.view === "map" && (
          <div
            className={
              mobile
                ? "pointer-events-none absolute inset-x-2.5 bottom-2.5 z-10"
                : "pointer-events-none absolute bottom-4 left-4 z-10"
            }
          >
            <Legend
              varId={varId}
              round={state.round}
              theme={theme}
              facts={painted.facts}
              offRound={offRound}
              growth={state.layer === "growth" ? state.growth : null}
              onGrowth={(growth) => update({ growth })}
              onInfo={() => setSourcesOpen(true)}
              circleMaxPx={circleMaxPx}
              compact={mobile}
            />
          </div>
        )}
        {tooltip && hover && state.view === "map" && (
          <Tooltip
            x={hover.x}
            y={hover.y}
            content={tooltip}
            bounds={{ width: size.width - (selected !== null ? 400 : 0), height: size.height }}
          />
        )}
        {selected !== null && (
          <PlacePanel
            bundle={bundle}
            unitIndex={selected}
            varId={varId}
            round={state.round}
            theme={theme}
            paint={painted.paints.get(selected)}
            rank={rank}
            approximateNote={core.manifest.attribution.approximateNote}
            mobile={mobile}
            onClose={() => update({ place: null })}
          />
        )}
      </main>
      <Timeline
        round={state.round}
        onRound={(round) => update({ round })}
        india={india}
        compact={mobile}
      />
      {sourcesOpen && (
        <SourcesPanel sources={core.sources} manifest={core.manifest} onClose={closeSources} />
      )}
    </div>
  );
}
