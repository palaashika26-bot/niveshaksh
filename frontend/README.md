# Niveshaksh frontend

Frontend foundation for **Niveshaksh**, an AI-powered financial verification and
risk-intelligence platform for Indian retail investors.

This phase establishes the design system, reusable interface primitives, the shared
application shell, and the complete front-end screens. It does **not** connect to the
backend, a database, market data, or any analysis engine, so it contains no financial
metrics, generated analysis, or generated reports.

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
npm install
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

No environment variables are required. The root `.env.example` records the planned
`NEXT_PUBLIC_API_BASE_URL`; nothing consumes it yet.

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
    │   ├── claims/             AI claim analyser preview
    │   ├── markets/            Stock & mutual fund explorer
    │   ├── reports/            Report composition preview
    │   ├── risk/               Risk & anomalies placeholder
    │   ├── verify/             Financial verification preview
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
| Overview | Dashboard | `/` | Built; front-end preview only |
| Analysis | Stock & Mutual Funds | `/markets` | Explorer built; `/stocks/[symbol]` and `/funds/[code]` detail routes built |
| Analysis | Financial Verification | `/verify` | Interface built; backend not connected |
| Analysis | AI Claim Analyser | `/claims` | Interface built; backend not connected |
| Analysis | Risk & Anomalies | `/risk` | Placeholder |
| Workspace | Reports | `/reports` | Report composition interface built; backend not connected |

Behaviour:

- **Desktop (≥ 1024 px):** a fixed 256 px sidebar; the main column is offset by the
  same amount, so content never sits underneath it.
- **Tablet and mobile (< 1024 px):** the sidebar becomes a modal drawer. The header
  menu button opens it; the close button, Escape key, backdrop click or any nav link
  closes it. Focus moves into the drawer, is trapped while open, and returns to the
  menu button on close. Background scrolling is locked while the drawer is open.
- **Header:** mobile menu control, current section and page title, and an honest
  “Engines not connected” / “Demo” indicator. There are no fake users, notifications
  or balances.
- **Active state:** `aria-current="page"` plus a navy-tinted background and left rule.
  Child routes such as `/stocks/TCS.NS` and `/reports/[id]` keep their parent section
  active through `matchPaths`.

All shell routes render the application shell. Feature screens that are not backed by
an engine show explicit interface-preview states; no financial data, chart, API call or
engine output is present.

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
shows no financial figures and invents no activity; engine status is explicitly a
front-end preview.

Feature components live under `src/components/markets`, `instruments`, `verify`,
`claims` and `reports`. The instrument inventory (real symbols and scheme codes, with no
metric values) is defined in `src/lib/instruments.ts`. Each feature screen documents its
backend contract and shows an honest preview or empty state until the engine is
connected.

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

- The shared sidebar, header, navigation and theme (light/dark, persisted and applied
  before paint) are implemented. The dashboard, markets explorer, instrument detail
  routes, verification, claim analyser and report composition screens are built as
  front-end previews; `/risk` remains a placeholder.
- No analysis functionality: screens contain no financial figures, no charts, no live
  status and no fabricated activity. Forms validate input locally and state clearly that
  the backend is not connected.
- No API client and no **`NEXT_PUBLIC_*`** secret values.
- No fabricated market data, sample financial metrics, generated claims or reports.
- No authentication, user profiles or notifications.

See the repository-level `README.md` and `docs/01_ARCHITECTURE.md` for the broader plan.
