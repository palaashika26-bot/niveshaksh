# Niveshaksh frontend

Frontend foundation for **Niveshaksh**, an AI-powered financial verification and
risk-intelligence platform for Indian retail investors.

The frontend uses the FastAPI research backend for market data, analysis jobs, and reports. See [API integration](#api-integration) for local and hosted setup.

---

## Stack

| Concern | Choice |
|---|---|
| Framework | Next.js 16.4 (App Router, Turbopack) |
| UI runtime | React 19.3 |
| Language | TypeScript, strict mode |
| Styling | Tailwind CSS 4 with CSS design tokens |
| Icons | lucide-react |
| Linting | ESLint 9 + eslint-config-next |

Charts (`recharts`) are intentionally not installed yet. They will be added with the
first real chart, so the dependency is not carried unused through the foundation.

---

## Local development

```powershell
cd frontend
npm ci
npm run dev
```

Open <http://localhost:3000>.

| Script | Purpose |
|---|---|
| `npm run dev` | Start the development server |
| `npm run build` | Create a production build |
| `npm run start` | Serve the production build |
| `npm run lint` | Run ESLint |
| `npm run typecheck` | Run the TypeScript compiler with no output |

The dev server defaults to the local API. A production build needs `BACKEND_API_ORIGIN` to connect to the API.

---

## Structure

```text
frontend/
├── public/                     Static files (robots.txt)
└── src/
    ├── app/                    App Router
    │   ├── globals.css         Design tokens + base styles
    │   ├── layout.tsx          Fonts, metadata, AppShell
    │   ├── page.tsx            Dashboard (welcome, quick access, engine status)
    │   ├── claims/             AI claim analyser
    │   ├── markets/            Stock & mutual fund explorer
    │   ├── reports/            Report composition
    │   ├── risk/               Risk & anomalies
    │   ├── verify/             Financial verification
    │   ├── loading.tsx         Route loading state
    │   ├── error.tsx           Route error boundary
    │   ├── not-found.tsx       404 state
    │   └── icon.svg            Application icon
    ├── components/
    │   ├── claims/             Claim input, results and transparency panels
    │   ├── dashboard/          Dashboard sections (welcome, quick access, engines)
    │   ├── instruments/        Stock and mutual fund detail panels
    │   ├── layout/             App shell, sidebar, header, nav item
    │   ├── markets/            Explorer, search, tabs and instrument cards
    │   ├── reports/            Report composition and presentation panels
    │   ├── shared/             Reusable page-level placeholders and headings
    │   ├── theme/              Theme provider, toggle and pre-paint script
    │   ├── ui/                 Reusable design-system primitives
    │   └── verify/             Verification form, results and evidence panels
    ├── hooks/                  Client hooks (reserved)
    ├── lib/                    Navigation, utilities, formatting, site config
    └── types/                  Shared API contract types
```

Reusable primitives live in `components/ui`. Shell components live in
`components/layout`. Page-specific components should be added elsewhere under
`components/` in later tasks, never mixed into the UI layer.

---

## Application shell and navigation

`src/app/layout.tsx` wraps every route in `AppShell`, so pages never duplicate the
sidebar or header. Navigation is defined once in `src/lib/navigation.ts`.

| Section | Label | Route | State |
|---|---|---|---|
| Overview | Dashboard | `/` | Backend engine readiness |
| Analysis | Stock & Mutual Funds | `/markets` | Archived stock and fund catalogue |
| Analysis | Financial Verification | `/verify` | API-based filing verification |
| Analysis | AI Claim Analyser | `/claims` | API-based claim analysis |
| Analysis | Risk & Anomalies | `/risk` | Historical risk and anomalies |
| Workspace | Reports | `/reports` | API-based printable reports |

Behaviour:

- **Desktop (≥ 1024 px):** a fixed 256 px sidebar; the main column is offset by the
  same amount, so content never sits underneath it.
- **Tablet and mobile (< 1024 px):** the sidebar becomes a modal drawer. The header
  menu button opens it; the close button, Escape key, backdrop click or any nav link
  closes it. Focus moves into the drawer, is trapped while open, and returns to the
  menu button on close. Background scrolling is locked while the drawer is open.
- **Header:** mobile menu control, current section, page title, and theme toggle.
- **Active state:** `aria-current="page"` plus a navy-tinted background and left rule.
  Child routes such as `/stocks/TCS.NS` and `/reports/[id]` keep their parent section
  active through `matchPaths`.

All analytical screens use the shared shell and display API loading and failure states.

---

## Design system

The tokens are declared in `src/app/globals.css` under `@theme`.

| Token | Role |
|---|---|
| `canvas` | Application background (`#f4f6f9`) |
| `surface` / `surface-muted` | Cards and quiet section fills |
| `foreground` / `muted` / `subtle` | Primary, secondary and tertiary text |
| `border` / `border-strong` | Hairlines and interactive outlines |
| `brand-50…950` | Navy brand scale |
| `success-*` | Verified / positive indicators |
| `danger-*` | Contradicted / negative indicators |
| `warning-*` | Uncertain, partial or warning states |
| `info-*` | In-progress and informational states |

Rules of use:

- Navy carries brand and primary action. It is not used for data meaning.
- Green, red and amber are evidence states only. Do not use them decoratively.
- Prefer white surfaces, hairline borders and `shadow-card`; avoid heavy elevation.
- Border radii stay restrained: `rounded-md` for controls, `rounded-lg` for cards.
- Use `tabular` on numeric tables and metric values.
- All analytical screens must keep limitations and the educational disclaimer visible.

---

## Components

`src/components/layout/index.ts` exports the shell pieces: `AppShell`, `AppSidebar`,
`MobileSidebar`, `AppHeader`, `SidebarContent` and `NavigationItem`.

`src/components/dashboard/index.ts` exports the dashboard sections: `WelcomeSection`,
`QuickAccess`, `EngineReadiness`, `RecentActivity`, `TransparencyPanel` and
`SectionHeading`. Content definitions (engines, quick-access cards, transparency copy)
live in `src/lib/dashboard.ts`, separate from the presentation components. The dashboard
shows engine status returned by the backend.

Feature components live under `src/components/markets`, `instruments`, `verify`,
`claims` and `reports`. The instrument inventory (real symbols and scheme codes, with no
metric values) is defined in `src/lib/instruments.ts`. The shared API client and polling hooks live in `src/lib/`.

`src/components/ui/index.ts` exports:

- `Button` + `buttonVariants` — primary, secondary, outline, ghost, danger
- `Card` + header/title/description/content/footer, with `tone="inverse"` for navy panels
- `Badge`, `StatusBadge`, `VerdictBadge`, `SeverityBadge`
- `PageHeading`
- `LoadingState`, `Skeleton`
- `EmptyState`
- `ErrorState`

Status and verdict labels follow `docs/02_API_CONTRACT.md` exactly:
`queued | running | succeeded | failed` and
`SUPPORTED | CONTRADICTED | INCONCLUSIVE`.

---

## Scope boundaries

The app uses the historical research dataset and anonymous browser sessions. Report
references come from completed analyses in the same session.

## API integration

Run `npm ci` and `npm run dev` from `frontend/`. The development server forwards
`/api/v1/*` to `http://127.0.0.1:8000`, so start the seeded FastAPI backend first.
Set the server-side `BACKEND_API_ORIGIN` when using a different API origin, including
when building a local production preview. Use the same frontend origin throughout
a browser session so report generation can refer to previously completed analyses.

For a hosted demo, deploy the repository's `render.yaml` Blueprint to Render and
import the same branch into Vercel with `frontend` as the root directory. Add
`BACKEND_API_ORIGIN=https://<api-service>.onrender.com` to the Vercel environment
before building. The browser uses relative API URLs and receives the API's session
cookie through the rewrite.

Render runs the database migrations at startup. To seed the hosted database, grant
the operator's IP temporary access in Render, use the external PostgreSQL URL with
TLS in the operator's local `DATABASE_URL`, and run
`python -m scripts.seed_research <path-to-original-zip>` from `backend/`.
Remove the temporary IP rule after seeding. The ZIP and credentials stay out of
the repository. Check `/health` on Render and `/api/v1/system/status` through Vercel.

The hosted demo supports verification, risk, and reports after seeding. Live claim
analysis uses Ollama in local staging. Hosted claims require a separate eligible
inference endpoint. Free Render PostgreSQL expires after 30 days.
