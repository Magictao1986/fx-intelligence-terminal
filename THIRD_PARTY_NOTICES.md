# Third-Party Notices

FX Intelligence Terminal V1.0 project code is licensed under the MIT License
(see `LICENSE`). The application bundles the following third-party open-source
components. Each component remains the property of its respective copyright
holders and is licensed under the terms shown below.

> License identifiers follow the [SPDX](https://spdx.org/) convention. Versions
> are pinned in `backend/requirements.txt` and `frontend/package-lock.json`.
> If any entry below conflicts with the license declared in the component's own
> package metadata, the package metadata takes precedence.

## Backend (Python)

| Component | Version | License | Notes |
|---|---|---|---|
| FastAPI | 0.115.6 | MIT | Web framework |
| Uvicorn | 0.34.0 | BSD-3-Clause | ASGI server |
| Pydantic | 2.10.4 | MIT | Data validation |
| pydantic-settings | 2.7.0 | MIT | Settings management |
| SQLAlchemy | 2.0.36 | MIT | ORM / SQL toolkit |
| httpx | 0.28.1 | BSD-3-Clause | Async HTTP client |
| pandas | 2.2.3 | BSD-3-Clause | Data frames |
| NumPy | 2.2.1 | BSD-3-Clause | Numerical arrays |
| SciPy | 1.15.0 | BSD-3-Clause | Scientific algorithms |
| APScheduler | 3.11.0 | MIT | Background scheduling |
| websockets | 14.1 | BSD-3-Clause | WebSocket protocol |
| python-dotenv | 1.0.1 | BSD-3-Clause | `.env` loading |
| pytest | 8.3.4 | MIT | Test framework |
| pytest-asyncio | 0.25.0 | Apache-2.0 | Async test support |

## Frontend (JavaScript / TypeScript)

| Component | Version | License | Notes |
|---|---|---|---|
| React | 18.3.1 | MIT | UI library |
| react-dom | 18.3.1 | MIT | React DOM renderer |
| Apache ECharts | 5.5.1 | Apache-2.0 | Charting library |
| lightweight-charts | 4.2.0 | Apache-2.0 | Trading charting library, © TradingView, Inc. |
| @tanstack/react-query | 5.62.0 | MIT | Data fetching / caching |
| react-router-dom | 6.28.0 | MIT | Routing |
| zustand | 5.0.2 | MIT | State management |
| react-grid-layout | 2.4.0 | MIT | Draggable grid layout |
| Vite | 5.4.11 | MIT | Build tool |
| TypeScript | ~5.6.3 | Apache-2.0 | Typed JavaScript |

## Required attribution

### lightweight-charts — TradingView, Inc.

The `lightweight-charts` library is licensed under the Apache License, Version
2.0. Copyright © TradingView, Inc. All rights reserved.

- License text: <https://www.apache.org/licenses/LICENSE-2.0>
- The product includes software developed at TradingView
  (<https://www.tradingview.com/>).

### Apache-2.0 components (ECharts, lightweight-charts, TypeScript)

Per the Apache 2.0 license, redistributions must retain the original copyright
notice, license text, and any NOTICE file supplied upstream. Source code for
these components is available from their respective public repositories.

## License compatibility statement

As of V1.0, **no AGPL-licensed component is bundled** with this project. The
MIT, BSD-3-Clause, Apache-2.0 and ISC licenses used by the dependencies are
permissive and compatible with the MIT license applied to the project code.
Before any future commercial redistribution, re-run a dependency license scan
and verify every direct and transitive dependency against this table.
