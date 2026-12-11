import type { Manifest, Source } from "../data";

/**
 * Every source behind the map (F-05), shared by the sources panel and the /sources page. Each
 * source is a section whose id is its source ID, so provenance can link straight to it. With
 * `files`, every file is listed with its addresses, retrieval date and SHA-256.
 */
export function SourceList({
  sources,
  manifest,
  files = false,
}: {
  sources: Record<string, Source>;
  manifest: Manifest;
  files?: boolean;
}) {
  return (
    <>
      {Object.entries(sources).map(([id, s]) => (
        <section key={id} id={id} className="mt-5 scroll-mt-20 border-t border-line pt-4">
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
          {files && s.files && (
            <div className="mt-3 overflow-x-auto">
              <table className="w-full min-w-[560px] border-collapse text-xs">
                <thead>
                  <tr className="text-left text-ink-3">
                    <th scope="col" className="border-b border-line py-1.5 pr-3 font-medium">
                      File
                    </th>
                    <th scope="col" className="border-b border-line py-1.5 pr-3 font-medium">
                      Where it came from
                    </th>
                    <th scope="col" className="border-b border-line py-1.5 pr-3 font-medium">
                      Retrieved
                    </th>
                    <th scope="col" className="border-b border-line py-1.5 font-medium">
                      SHA-256
                    </th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(s.files).map(([key, f]) => (
                    <tr key={key} className="align-top">
                      <td className="border-b border-line py-1.5 pr-3">
                        {f.name}
                        {f.area && <span className="block text-ink-3">{f.area}</span>}
                      </td>
                      <td className="border-b border-line py-1.5 pr-3">
                        <a href={f.officialUrl} className="underline underline-offset-2">
                          Census website
                        </a>
                        {f.archiveUrl && (
                          <>
                            {" · "}
                            <a href={f.archiveUrl} className="underline underline-offset-2">
                              archived copy we used
                            </a>
                          </>
                        )}
                      </td>
                      <td className="border-b border-line py-1.5 pr-3">{f.retrievedAt}</td>
                      <td className="border-b border-line py-1.5 font-mono text-[11px] text-ink-2 [word-break:break-all]">
                        {f.sha256}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      ))}
      <section id="map" className="mt-5 border-t border-line pt-4 text-sm">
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
    </>
  );
}
