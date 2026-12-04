# web

The pop-map web app: Next.js (App Router) with TypeScript and Tailwind CSS.

```sh
pnpm dev         # http://localhost:3000
pnpm build
pnpm lint
pnpm typecheck   # generates route types, then runs tsc
```

Run these from the repo root with `pnpm --filter web <script>`, or via the root scripts.
This Next.js version differs from older releases: read `AGENTS.md` and the guides in
`node_modules/next/dist/docs/` before changing framework code.
