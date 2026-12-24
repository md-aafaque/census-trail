# web

The Census Trail site: Next.js (App Router) with TypeScript and Tailwind CSS.

Run these from the repository root with `pnpm --filter web <script>`. The root also has shortcuts
for `dev`, `build`, `lint`, `typecheck` and `test`.

| Script                      | What it does                                                                                       |
| --------------------------- | -------------------------------------------------------------------------------------------------- |
| `data:sync`                 | Copies the site's data from `POP_MAP_DATA` into `public/data/`, checking every file. Run it first. |
| `dev`                       | Starts the app on http://localhost:3000                                                            |
| `build`, `start`            | Makes the finished site in `out/`, as plain files, and serves it on this computer                  |
| `lint`, `typecheck`, `test` | ESLint; route types and `tsc`; Vitest                                                              |
| `a11y <url>`                | Checks accessibility, the map's credit and the top bar in Chrome, against a production build       |
| `measure <url>`             | Times first visits on simulated 4G in Chrome, against a production build                           |
| `screenshots <url>`         | Retakes the main README's screenshots                                                              |
| `preview-picture <url>`     | Retakes the picture that shows when a link to the site is shared, `src/app/opengraph-image.png`    |

The main README explains [how to build the data](../../README.md#run-it-locally).

This Next.js version differs from older releases: read `AGENTS.md` and the guides in
`node_modules/next/dist/docs/` before changing framework code.
