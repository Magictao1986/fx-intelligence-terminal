# ADR-0004 — Frontend stack and single-port delivery

* Status: Accepted
* Date: 2026-12-02
* Deciders: A0

## Context
Needs: dense tabular/market UI, candlestick charts with indicators, ECharts heatmaps for
correlation/strength, draggable workspace, two visual layouts sharing one data layer, and LAN access
without CORS or a second server.

## Decision
* React 18 + TypeScript + Vite, Tailwind CSS (own design tokens, see `DESIGN_SYSTEM.md`),
  React Router, TanStack Query (server state), Zustand (UI/workspace state).
* `lightweight-charts` for candles/indicators (canvas, fast), `echarts` for heatmaps, bars, gauges.
* `react-grid-layout` for the workspace editor.
* Production build `frontend/dist` is mounted by FastAPI (`StaticFiles(html=True)` + SPA fallback),
  dev uses Vite proxy `/api` + `/ws` to `:8000`. One origin ⇒ no CORS in production.
* Two layouts (`Professional Terminal` dark dense / `Modern Dashboard` card-style) are pure
  presentation shells over the same components, hooks and stores — never duplicated business logic.

## Consequences
* One URL for API and UI; LAN clients only need port 8000.
* Two chart libraries is a deliberate cost: nobody re-implements heatmaps in canvas.
* Bundle size watched via `npm run build` output; route-level lazy loading for heavy pages.
* Brand palettes that are heavy on indigo/purple are avoided; the terminal theme is neutral
  graphite + cyan/amber accents, semantic green/red reserved strictly for price direction.

## Alternatives rejected
* Next.js SSR: no SEO need, adds a Node server to deploy, complicates LAN single-port.
* AG Grid: powerful but licensing (enterprise features) and bundle weight for the current tables.
* Plotly: heavier than ECharts for the same heatmap output.
