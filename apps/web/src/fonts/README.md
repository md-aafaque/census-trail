# Fonts

Self-hosted, subset variable fonts. Both are licensed under the SIL Open Font License 1.1 (licence
texts alongside). They are loaded through `next/font/local` in `src/app/fonts.ts`.

| File                                            | Family         | Upstream file (google/fonts)                   | Upstream commit | Upstream SHA-256 |
| ----------------------------------------------- | -------------- | ---------------------------------------------- | --------------- | ---------------- |
| `noto-sans-latin-wght400-700.woff2`             | Noto Sans      | `ofl/notosans/NotoSans[wdth,wght].ttf`         | `2984c57`       | `bfb7bb69…6b3d`  |
| `source-serif-4-latin-opsz32-wght400-700.woff2` | Source Serif 4 | `ofl/sourceserif4/SourceSerif4[opsz,wght].ttf` | `7b203a6`       | `97b2d4da…ca0b`  |

Upstream versions: Noto Sans 2.015, Source Serif 4 4.004. Full commits:
`2984c575fdce412ee02b2baaba67672b9a9434d8` and `7b203a635ebe80801c80f29633d4fc467cd1214e`.

## Why these

- **Noto Sans** is the interface and number face. Its default figures are tabular, it has
  proportional figures (`pnum`), and the wider Noto family covers every Indian script, which the
  planned Hindi and regional-language interface needs. It lacks the `≤`, `≥` and arrow glyphs, so
  the interface uses words and SVG icons for those.
- **Source Serif 4** is used only for titles and place names. Numbers are never set in it.

## What was changed from upstream

- Noto Sans: width axis pinned to 100, weight range limited to 400–700.
- Source Serif 4: optical-size axis pinned to 32, weight range limited to 400–700.
- Both: subset to Latin (U+0000–00FF, U+0100–017F, U+0300–036F, U+1E00–1EFF), general punctuation
  (U+2000–206F), ₹ (U+20B9), € (U+20AC), ™ (U+2122), minus (U+2212), division slash (U+2215),
  U+FEFF and U+FFFD, keeping every OpenType layout feature.

## Rebuild

```sh
U="U+0000-00FF,U+0100-017F,U+0300-036F,U+1E00-1EFF,U+2000-206F,U+20B9,U+20AC,U+2122,U+2212,U+2215,U+FEFF,U+FFFD"
run() { uv run --no-project --with fonttools --with brotli "$@"; }
run fonttools varLib.instancer "NotoSans[wdth,wght].ttf" wdth=100 wght=400:700 -o noto.ttf
run pyftsubset noto.ttf --unicodes="$U" --layout-features='*' --flavor=woff2 \
  --output-file=noto-sans-latin-wght400-700.woff2
run fonttools varLib.instancer "SourceSerif4[opsz,wght].ttf" opsz=32 wght=400:700 -o serif.ttf
run pyftsubset serif.ttf --unicodes="$U" --layout-features='*' --flavor=woff2 \
  --output-file=source-serif-4-latin-opsz32-wght400-700.woff2
```
