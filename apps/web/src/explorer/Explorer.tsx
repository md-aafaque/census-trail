"use client";

/**
 * The Phase 1 explorer (F-01, F-02, F-04, F-05). Everything shown comes from the india-web
 * bundle; the URL holds the shareable state. The frame shows at once; the legend, table and
 * search follow with the bundle's small files, the map with the overview shapes, and the detail
 * after that.
 */
import dynamic from "next/dynamic";
import { useCallback, useEffect, useMemo, useState } from "react";
import type { FeatureCollection, Point } from "geojson";
import type { Topology } from "topojson-specification";
import { circleRadiusPx } from "@/design/scales";
import { CLAIM_TEXT, layerVar, NO_FIGURE_TEXT, VAR_UNIT, VAR_TITLE, kindOfFigure } from "./copy";
import {
  DETAIL_FILE,
  fetchJson,
  OVERVIEW_FILE,
  observation,
  valuesPath,
  type Locators,
  type Manifest,
  type Note,
  type Source,
  type Unit,
  type ValuesDoc,
} from "./data";
import { formatSignedPercent, formatVar } from "./format";
import { factsOfBoth, onScale, paintDistricts } from "./paint";
import { unitBounds, type Bounds } from "./bounds";
import { buildGeometry, buildGeometryInSteps, CLAIM_BASE, type MapGeometry } from "./map/geometry";
import type { HoverInfo, Padding } from "./map/MapView";
import { MAX_PINS, nearestRound, ROUNDS, useViewState } from "./state";
import { BETWEEN_NOTES, discontinuityIn, docsAtYear, interpAt } from "./between";
import { CHANGE_PERSONS, CHANGE_SEX_RATIO, changeDoc, changeVar, COMPARE_NOTES } from "./compare";
import { CompareBar, SwipeDivider } from "./components/CompareBar";

/** The census round at or before a year. */
const nearestBelow = (year: number) => [...ROUNDS].reverse().find((r) => r <= year) ?? ROUNDS[0];
import { useTheme } from "./theme";
import { Legend } from "./components/Legend";
import { PlacePanel } from "./components/PlacePanel";
import { SourcesPanel } from "./components/SourcesPanel";
import { TableView } from "./components/TableView";
import { Timeline } from "./components/Timeline";
import { Tooltip, type TooltipContent } from "./components/Tooltip";
import { TopBar } from "./components/TopBar";

const MapView = dynamic(() => import("./map/MapView"), { ssr: false });

/** The bundle's small files: everything but the shapes and the values. */
interface Meta {
  manifest: Manifest;
  units: Unit[];
  index: Map<string, number>;
  notes: Record<string, Note>;
  sources: Record<string, Source>;
}

/** The shapes on the map: the overview first, then the detail. */
interface Shapes {
  geometry: MapGeometry;
  bounds: Map<string, Bounds>;
  detail: boolean;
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

const message = (e: unknown) => (e instanceof Error ? e.message : String(e));

export default function Explorer() {
  const [state, update] = useViewState();
  const [theme, setTheme] = useTheme();
  // Below 1024 px the top bar has two rows; below 768 px (phones) the legend and timeline are
  // compact and a place opens as a bottom sheet. 768–1023 px: the panel lies over the map.
  const mobile = !useMedia("(min-width: 1024px)");
  const phone = !useMedia("(min-width: 768px)");
  const reducedMotion = useMedia("(prefers-reduced-motion: reduce)");
  const [meta, setMeta] = useState<Meta | null>(null);
  const [shapes, setShapes] = useState<Shapes | null>(null);
  // The overview stays: the map draws it at national zooms, the detail from zoom 5.5 (MapView).
  const [overview, setOverview] = useState<MapGeometry | null>(null);
  const [detailFailed, setDetailFailed] = useState(false);
  const [docs, setDocs] = useState<Record<string, ValuesDoc>>({});
  const [locators, setLocators] = useState<Locators | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [hover, setHover] = useState<HoverInfo | null>(null);
  const [sourcesOpen, setSourcesOpen] = useState(false);
  const [focus, setFocus] = useState<{ bounds: Bounds; key: string } | null>(null);
  const [size, setSize] = useState({ width: 0, height: 0 });

  /** The layer's own variable; when comparing as a change map, the change variable is shown. */
  const baseVar = layerVar(state.layer, state.growth);
  const cmpVar = state.compare === "change" ? changeVar(baseVar) : null;
  const varId = cmpVar ?? baseVar;
  const closeSources = useCallback(() => setSourcesOpen(false), []);
  // The link the page was opened with: its place is zoomed to once the shapes are in, and its
  // variable is fetched with the first view.
  const [linkedPlace] = useState(state.place);
  const [firstVar] = useState(baseVar);
  const [mapReady, setMapReady] = useState(false);
  const onMapReady = useCallback(() => setMapReady(true), []);
  const haveDetail = shapes?.detail ?? false;

  // 1. The first view, all at once: the small files, the values shown and the overview shapes.
  // The page started most of these downloads while its HTML was parsed (early-data.ts).
  useEffect(() => {
    void import("./map/MapView");
    const abort = new AbortController();
    performance.mark("popmap:data-requested");
    const small = Promise.all([
      fetchJson<Manifest>("manifest.json", abort.signal),
      fetchJson<{ units: Unit[] }>("units.json", abort.signal),
      fetchJson<Record<string, Note>>("notes.json", abort.signal),
      fetchJson<Record<string, Source>>("sources.json", abort.signal),
      fetchJson<ValuesDoc>(valuesPath(firstVar), abort.signal),
    ]);
    const overview = fetchJson<Topology>(OVERVIEW_FILE, abort.signal);
    overview.catch(() => {}); // awaited below; this only keeps an early failure from going unheard
    (async () => {
      const [manifest, unitsDoc, notes, sources, first] = await small;
      if (abort.signal.aborted) return;
      const files = [manifest.geometry.file, manifest.geometry.overview?.file];
      if (files[0] !== DETAIL_FILE || files[1] !== OVERVIEW_FILE) {
        throw new Error(`The data bundle (${manifest.version}) is not the version this page reads`);
      }
      const units = unitsDoc.units;
      setDocs((d) => ({ ...d, [firstVar]: first }));
      setMeta({ manifest, units, index: new Map(units.map((u, i) => [u.id, i])), notes, sources });
      const topology = await overview;
      if (abort.signal.aborted) return;
      performance.mark("popmap:data-received");
      const geometry = buildGeometry(topology, units, manifest.geometry.claims);
      const bounds = unitBounds(units, geometry);
      performance.mark("popmap:geometry-built");
      setOverview(geometry);
      setShapes({ geometry, bounds, detail: false });
      const linked = linkedPlace ? bounds.get(linkedPlace) : undefined;
      if (linked) setFocus({ bounds: linked, key: `link-${linkedPlace}` });
    })().catch((e: unknown) => {
      if (!abort.signal.aborted) setError(message(e));
    });
    return () => abort.abort();
  }, [linkedPlace, firstVar]);

  // 2. Once the map is drawn: the detailed shapes, decoded in steps so the map stays responsive.
  useEffect(() => {
    if (!meta || !mapReady || haveDetail) return;
    const abort = new AbortController();
    (async () => {
      const topology = await fetchJson<Topology>(DETAIL_FILE, abort.signal);
      const { units, manifest } = meta;
      const geometry = await buildGeometryInSteps(topology, units, manifest.geometry.claims);
      if (abort.signal.aborted) return;
      setShapes({ geometry, bounds: unitBounds(units, geometry), detail: true });
    })().catch((e: unknown) => {
      if (abort.signal.aborted) return;
      // The overview stays: coarser shapes, the same figures. Say so rather than fail.
      console.error(e);
      setDetailFailed(true);
    });
    return () => abort.abort();
  }, [meta, mapReady, haveDetail]);

  // 3. A variable the reader switches to, at once; the others, and the cell locations, only once
  // the map is drawn, so they never slow the first view down.
  useEffect(() => {
    if (!meta) return;
    const abort = new AbortController();
    // A change map is built from the counts and the growth figures (for comparability), so it
    // needs them at once; so do years between censuses.
    const now = [
      baseVar,
      ...(cmpVar || state.between ? ["pop.persons", "growth.pct"] : []),
      ...(cmpVar === CHANGE_SEX_RATIO || state.between
        ? ["sex_ratio.females_per_1000_males", "pop.males", "pop.females"]
        : []),
    ];
    const wanted = [...new Set(mapReady ? [...now, ...meta.manifest.variables] : now)];
    (async () => {
      for (const v of wanted) {
        if (docs[v]) continue;
        const doc = await fetchJson<ValuesDoc>(valuesPath(v), abort.signal);
        if (abort.signal.aborted) return;
        setDocs((d) => ({ ...d, [v]: doc }));
      }
      if (mapReady && !locators) {
        const found = await fetchJson<Locators>("locators.json", abort.signal);
        if (!abort.signal.aborted) setLocators(found);
      }
    })().catch((e: unknown) => {
      if (!abort.signal.aborted) setError(message(e));
    });
    return () => abort.abort();
    // Docs and locators already loaded are skipped inside, so they are not dependencies.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [meta, baseVar, cmpVar, state.between, mapReady]);

  const units = meta?.units;
  const index = meta?.index;
  // At a year between censuses (F-02), that year is added to every variable as one more round.
  const betweenYear = state.between && !ROUNDS.includes(state.round);
  const yearDocs = useMemo(
    () =>
      state.between && units
        ? docsAtYear(
            docs,
            state.round,
            units.map((u) => u.areaKm2),
          )
        : docs,
    [docs, state.between, state.round, units],
  );
  const change = useMemo(
    () => (cmpVar ? changeDoc(docs, cmpVar, state.from, state.round) : null),
    [cmpVar, docs, state.from, state.round],
  );
  const doc = change ? change.doc : yearDocs[varId];
  // Side by side: the earlier census on the left, in the same colours.
  const earlier = useMemo(
    () =>
      state.compare === "swipe" && units && docs[baseVar]
        ? paintDistricts(docs[baseVar], state.from, units, theme)
        : null,
    [state.compare, units, docs, baseVar, state.from, theme],
  );
  const cameraBus = useMemo(() => new EventTarget(), []);
  const [swipeAt, setSwipeAt] = useState(0.5);
  const notes = useMemo(
    () => ({ ...(meta?.notes ?? {}), ...BETWEEN_NOTES, ...COMPARE_NOTES }),
    [meta],
  );
  const blocked = betweenYear
    ? discontinuityIn(nearestBelow(state.round), nearestBelow(state.round) + 10)
    : undefined;
  const selected = state.place && index ? (index.get(state.place) ?? null) : null;

  const painted = useMemo(
    () => (units && doc ? paintDistricts(doc, state.round, units, theme) : null),
    [units, doc, state.round, theme],
  );

  const circleMaxPx = phone ? 10 : 18;
  const symbols = useMemo<FeatureCollection<Point, { r: number }> | null>(() => {
    if (!units || !doc || state.layer !== "population" || cmpVar) return null;
    return {
      type: "FeatureCollection",
      features: units.flatMap((u, i) => {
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
  }, [units, doc, state.layer, state.round, circleMaxPx, cmpVar]);

  const india = useMemo(() => {
    const persons = docs["pop.persons"];
    const out = new Map<number, { value: number | null; flags: string[] }>();
    if (!persons) return out;
    for (const r of persons.rounds) {
      const o = observation(persons, r, 0);
      out.set(r, { value: o.value, flags: o.flags });
    }
    const atYear = yearDocs["pop.persons"];
    if (state.between && atYear) {
      const o = observation(atYear, state.round, 0);
      out.set(state.round, { value: o.value, flags: o.flags });
    }
    return out;
  }, [docs, yearDocs, state.between, state.round]);

  const offRound = useMemo(() => {
    if (!units || !index || !doc) return null;
    const byYear = new Map<number, Set<string>>();
    units.forEach((u, i) => {
      if (u.level !== "district") return;
      const o = observation(doc, state.round, i);
      if (o.status === "absent" || o.year === state.round) return;
      const parent = units[index.get(u.parent ?? "") ?? -1];
      if (!byYear.has(o.year)) byYear.set(o.year, new Set());
      byYear.get(o.year)?.add(parent?.name ?? "");
    });
    if (byYear.size === 0) return null;
    return [...byYear.entries()]
      .sort(([a], [b]) => a - b)
      .map(([y, names]) => `Counted in ${y}: ${[...names].sort().join(", ")}.`)
      .join(" ");
  }, [units, doc, index, state.round]);

  const rank = useMemo(() => {
    if (!units || !doc || selected === null || units[selected]?.level !== "district") return null;
    const values = units
      .map((u, i) => ({ u, o: observation(doc, state.round, i), i }))
      .filter((r) => r.u.level === "district" && onScale(varId, r.o))
      .sort((a, b) => (b.o.value as number) - (a.o.value as number));
    const at = values.findIndex((r) => r.i === selected);
    return at < 0 ? null : { rank: at + 1, of: values.length };
  }, [units, doc, selected, state.round, varId]);

  const choose = useCallback(
    (i: number | null, fly: boolean) => {
      if (!units) return;
      const unit = i === null ? null : units[i];
      update({ place: unit?.id ?? null });
      if (unit && fly) {
        const b = shapes?.bounds.get(unit.id);
        if (b) setFocus({ bounds: b, key: `${unit.id}-${Date.now()}` });
      }
    },
    [units, shapes, update],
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
  // Keep India (or the open place) clear of the legend strip, the bottom sheet and the panel.
  const padding: Padding = phone
    ? {
        top: 16,
        right: 12,
        bottom: selected !== null ? Math.round(size.height * 0.62) : 150,
        left: 12,
      }
    : { top: 28, right: selected !== null ? (mobile ? 388 : 428) : 28, bottom: 28, left: 28 };

  let tooltip: TooltipContent | null = null;
  if (hover && hover.id !== null && !phone && meta && index && doc) {
    if (hover.id >= CLAIM_BASE) {
      const claim = CLAIM_TEXT[meta.manifest.geometry.claims[hover.id - CLAIM_BASE]];
      tooltip = {
        title: claim?.title ?? "Claimed by India, not counted by the census",
        value: null,
        unit: "",
        meta: "No figure: the census did not count this area",
        extra: claim?.text ?? null,
      };
    } else {
      const unit = meta.units[hover.id];
      const parent = meta.units[index.get(unit.parent ?? "") ?? -1];
      const o = observation(doc, state.round, hover.id);
      const shown = onScale(varId, o);
      const note = o.notes[0] ? notes[o.notes[0]]?.summary : null;
      const span = cmpVar ? undefined : interpAt(doc, state.round, hover.id).interp;
      const parts = change?.parts[hover.id];
      tooltip = {
        title: `${unit.name} · ${parent?.name ?? ""}`,
        value: o.value !== null ? formatVar(varId, o.value) : null,
        unit: VAR_UNIT[varId],
        meta:
          o.status !== "value"
            ? `${state.round} · ${NO_FIGURE_TEXT[o.status]}`
            : span
              ? `${state.round} · Interpolated by this site between the ${span.y0} and ${span.y1} censuses`
              : cmpVar
                ? `${state.from}–${state.round} · ${kindOfFigure(o.valueClass, doc.derived)}`
                : o.flags.includes("step")
                  ? `${o.baseYear}–${o.year}, the census interval containing ${state.round} · ${kindOfFigure(o.valueClass, doc.derived)}`
                  : `${o.year}${o.year !== state.round && !betweenYear ? ` (census round ${state.round})` : ""} · ${kindOfFigure(o.valueClass, doc.derived)}`,
        extra:
          parts && cmpVar === CHANGE_PERSONS
            ? `In all, ${formatSignedPercent(((parts.valueTo - parts.valueFrom) / parts.valueFrom) * 100, 1)} over ${parts.yearTo - parts.yearFrom} years (${formatVar("pop.persons", parts.valueFrom)} to ${formatVar("pop.persons", parts.valueTo)} people).`
            : parts
              ? `${formatVar("sex_ratio.females_per_1000_males", parts.valueFrom)} in ${parts.yearFrom}, ${formatVar("sex_ratio.females_per_1000_males", parts.valueTo)} in ${parts.yearTo}.`
              : o.status === "value" && !shown && o.baseYear !== null
                ? `Growth over ${o.year - o.baseYear} years (${o.baseYear}–${o.year}): not on the per-census scale, which compares 10-year changes.${note ? ` ${note}` : ""}`
                : o.valueClass === "source-estimated" || o.status !== "value"
                  ? note
                  : null,
      };
    }
  }

  const bundle = meta && {
    units: meta.units,
    docs: change && cmpVar ? { ...yearDocs, [cmpVar]: change.doc } : yearDocs,
    notes,
    sources: meta.sources,
    locators,
  };
  const mapLabel = `Map of India by district: ${VAR_TITLE[varId].toLowerCase()} in ${state.round}. The table view lists the same figures.`;

  return (
    <div className="fixed inset-0 flex flex-col bg-paper text-ink">
      <TopBar
        layer={state.layer}
        onLayer={(layer) => update({ layer })}
        units={units ?? []}
        onPick={(i) => choose(i, true)}
        view={state.view}
        onView={(view) => update({ view })}
        onSources={() => setSourcesOpen(true)}
        theme={theme}
        onTheme={setTheme}
        mobile={mobile}
        comparing={state.compare !== null}
        onCompare={() =>
          state.compare
            ? update({ compare: null })
            : update({
                compare: changeVar(baseVar) ? "change" : "swipe",
                between: false,
                round: nearestRound(state.round === 1901 ? 1911 : state.round),
                from: state.from < nearestRound(state.round) ? state.from : ROUNDS[0],
              })
        }
      />
      <main
        className={`relative min-h-0 flex-1 overflow-hidden ${selected !== null ? "panel-open" : ""}`}
        style={{ background: "var(--map-water)" }}
      >
        {meta && state.compare === "swipe" && earlier && (
          // The earlier census, left of the divider: a second map that follows the first.
          <div
            className="pointer-events-none absolute inset-0 z-[1]"
            style={{ clipPath: `inset(0 ${(1 - swipeAt) * 100}% 0 0)` }}
            aria-hidden="true"
          >
            <MapView
              geometry={overview}
              detail={shapes?.detail ? shapes.geometry : null}
              claims={meta.manifest.geometry.claims}
              theme={theme}
              paints={earlier.paints}
              symbols={null}
              selected={selected}
              focus={null}
              maxZoom={meta.manifest.geometry.maxZoom}
              padding={padding}
              reducedMotion
              label={`${VAR_TITLE[baseVar]} in ${state.from}`}
              onHover={() => {}}
              onSelect={() => {}}
              onReady={() => {}}
              cameraBus={cameraBus}
              worldview={state.borders}
              follow
              interactive={false}
            />
          </div>
        )}
        {state.compare === "swipe" && state.view === "map" && (
          <SwipeDivider
            at={swipeAt}
            onMove={setSwipeAt}
            left={String(state.from)}
            right={String(state.round)}
          />
        )}
        {state.compare && state.view === "map" && (
          <div
            className={
              phone
                ? "pointer-events-none absolute inset-x-2.5 top-2.5 z-20"
                : "pointer-events-none absolute left-4 top-4 z-20"
            }
          >
            <CompareBar
              mode={state.compare}
              onMode={(compare) => update({ compare })}
              from={state.from}
              onFrom={(from) => update({ from })}
              to={state.round}
              changeUnavailable={
                changeVar(baseVar)
                  ? null
                  : "Growth already measures change between censuses: it has no change map."
              }
              onClose={() => update({ compare: null })}
              compact={phone}
            />
          </div>
        )}
        {meta && (
          <MapView
            cameraBus={cameraBus}
            worldview={state.borders}
            geometry={overview}
            detail={shapes?.detail ? shapes.geometry : null}
            claims={meta.manifest.geometry.claims}
            theme={theme}
            paints={painted?.paints ?? null}
            symbols={symbols}
            selected={selected}
            focus={focus}
            maxZoom={meta.manifest.geometry.maxZoom}
            padding={padding}
            // Year by year the colours change a little at a time: no cross-fade.
            reducedMotion={reducedMotion || state.between}
            label={mapLabel}
            onHover={setHover}
            // On a phone the sheet covers the map's foot, so the map brings the place into view;
            // on a wide screen the map stays as it is (spec F-01).
            onSelect={(i) => choose(i, phone)}
            onReady={onMapReady}
          />
        )}
        {state.view === "map" && (!mapReady || detailFailed) && (
          <div className="pointer-events-none absolute inset-x-0 top-3 z-10 flex justify-center px-3">
            <p
              role="status"
              className="rounded-full bg-surface/95 px-3 py-1.5 text-xs text-ink-2 shadow-[var(--shadow-float)]"
            >
              {mapReady
                ? "The detailed district shapes could not be loaded. The map shows simplified shapes; the figures are not affected."
                : "Loading the district map…"}
            </p>
          </div>
        )}
        {state.view === "map" && mapReady && blocked && (
          <div className="pointer-events-none absolute inset-x-0 top-3 z-10 flex justify-center px-3">
            <p
              role="status"
              className="max-w-md rounded-xl bg-surface/95 px-3 py-2 text-center text-xs text-ink-2 shadow-[var(--shadow-float)]"
            >
              {BETWEEN_NOTES[`pop-map.between.${blocked.year}`].summary} A smooth curve would hide
              what happened, so these years have no values.
            </p>
          </div>
        )}
        {state.view === "table" && units && doc && painted && (
          <TableView
            doc={doc}
            units={units}
            round={state.round}
            paints={painted.paints}
            onSelect={(i) => choose(i, false)}
          />
        )}
        {state.view === "map" && painted && (
          <div
            className={
              phone
                ? "pointer-events-none absolute inset-x-2.5 bottom-2.5 z-10"
                : "pointer-events-none absolute bottom-4 left-4 z-10"
            }
          >
            <Legend
              varId={varId}
              round={state.round}
              between={betweenYear}
              compare={state.compare ? { mode: state.compare, from: state.from } : null}
              borders={state.borders}
              onBorders={(borders) => update({ borders })}
              theme={theme}
              facts={earlier ? factsOfBoth(earlier.facts, painted.facts) : painted.facts}
              offRound={offRound}
              growth={state.layer === "growth" ? state.growth : null}
              onGrowth={(growth) => update({ growth })}
              onInfo={() => setSourcesOpen(true)}
              circleMaxPx={circleMaxPx}
              compact={phone}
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
        {selected !== null && bundle && painted && meta && (
          <PlacePanel
            bundle={bundle}
            unitIndex={selected}
            varId={varId}
            round={state.round}
            between={betweenYear}
            theme={theme}
            paint={painted.paints.get(selected)}
            rank={rank}
            approximateNote={meta.manifest.attribution.approximateNote}
            mobile={phone}
            narrow={mobile && !phone}
            chartVar={baseVar}
            from={cmpVar ? state.from : undefined}
            onClose={() => update({ place: null })}
            pinned={state.pins.includes(meta.units[selected].id)}
            canPin={state.pins.length < MAX_PINS}
            onPin={() => {
              const id = meta.units[selected].id;
              update({
                pins: state.pins.includes(id)
                  ? state.pins.filter((p) => p !== id)
                  : [...state.pins, id],
              });
            }}
            pins={state.pins
              .filter((id) => id !== meta.units[selected].id)
              .map((id) => ({ unitIndex: index?.get(id) ?? -1, name: "" }))
              .filter((p) => p.unitIndex >= 0)
              .map((p) => ({ ...p, name: meta.units[p.unitIndex].name }))}
            onOpen={(i) => choose(i, true)}
            onUnpin={(i) => update({ pins: state.pins.filter((p) => p !== meta.units[i].id) })}
          />
        )}
      </main>
      <Timeline
        round={state.round}
        onRound={(round) =>
          // Comparing needs an earlier census: the later one is never the first, nor the earlier.
          state.compare
            ? update({
                round: Math.max(round, ROUNDS[1]),
                from: state.from < Math.max(round, ROUNDS[1]) ? state.from : ROUNDS[0],
              })
            : update({ round })
        }
        between={state.between}
        onBetween={(between) =>
          update({
            between,
            compare: between ? null : state.compare,
            round: between ? state.round : nearestRound(state.round),
          })
        }
        india={india}
        onIndia={() => choose(units?.findIndex((u) => u.level === "country") ?? null, false)}
        compact={phone}
        narrow={mobile && !phone}
      />
      {sourcesOpen && meta && (
        <SourcesPanel sources={meta.sources} manifest={meta.manifest} onClose={closeSources} />
      )}
    </div>
  );
}
