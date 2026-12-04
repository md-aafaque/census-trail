# pop-map

An accuracy-first atlas of population through time: a map and a timeline for exploring how
population density and composition have changed. It starts with India, using Census of India
data from 1901 to 2011.

> **Status:** early development. Nothing is published yet.

## Principles

- Every number traces to a registered source and a documented method.
- Nothing user-facing contains placeholder or illustrative data.
- Gaps, estimates and boundary changes are shown, not hidden.

## Repository layout

| Path       | What                                 |
| ---------- | ------------------------------------ |
| `apps/web` | Web app (Next.js, TypeScript)        |
| `pipeline` | Data pipeline (Python, `popmap` CLI) |

Data files are not stored in this repository. The pipeline reads and writes them under the
folder named by the `POP_MAP_DATA` environment variable.

## Development

Requirements: Node.js 24, pnpm 10 and [uv](https://docs.astral.sh/uv/) (uv installs Python 3.13).

```sh
pnpm install          # web dependencies
pnpm dev              # web app on http://localhost:3000
cd pipeline && uv sync  # pipeline dependencies
```

See [`pipeline/README.md`](pipeline/README.md) for pipeline commands.

## Checks

```sh
pnpm format:check && pnpm lint && pnpm typecheck && pnpm build
pnpm pipeline:check
```

## Licence

Not chosen yet. Until a licence is added, all rights are reserved.
