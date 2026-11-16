# OneTouch Audit — UI design system

Living contract for portal UI. Tokens live in `frontend/src/index.css`; primitives in `frontend/src/components/Atoms.jsx` and `frontend/src/components/kit/`.

## Brand stance

Warm paper + deep ink-navy corporate command center. Evolve hierarchy and reduce chrome; do not invent a new brand.

| Role | Family |
|------|--------|
| Body | DM Sans |
| Display / brand H1 | Instrument Serif |
| Eyebrows, CTAs, table headers | JetBrains Mono |

## Color roles

| Token | Use |
|-------|-----|
| `ink` / `foreground` | Primary text |
| `paper` / `card` / `background` | Surfaces |
| `primary` | Navy CTAs and active rails |
| `accent` | Teal live/system cues |
| `crit` / `warn` / `good` / `info` | Status strips and badges |
| `border` / `muted` | Dividers and secondary copy |

No raw hex in page code. Use Tailwind semantic classes or CSS variables.

## Type scale

| Alias | Size | Use |
|-------|------|-----|
| `text-eyebrow` | 10px mono uppercase | Labels, section cues |
| `text-cta` | 11px mono uppercase | Buttons |
| `text-body-sm` | 13–14px | Body, table cells |
| `text-title` | ~24px medium | Section titles |
| Display H1 | 3xl–4xl serif | `PageHeader` only |

## Spacing scale

Prefer 4 / 8 / 12 / 16 / 24 / 32 / 48 (`space-1` … via Tailwind). Page padding remains shell `px-8 py-6`.

## Elevation & radius

- Border-first cards (`border-border`); soft `card-lift` on hover only.
- `--radius: 0.3rem` — keep tight/corporate. Avoid large pills and multi-layer shadows.

## Motion budget

Allowed: `fade-up`, `kpi-strip-in`, `nav-active-rail`, soft pulse for live dots. No glow effects or decorative noise.

## Page kit (required for new UI)

| Component | When |
|-----------|------|
| `PageHeader` / `SectionHeader` | Every page chrome |
| `Field` / `TextArea` / `SelectField` | All forms |
| `PrimaryButton` / `SecondaryButton` / `GhostButton` / `DangerButton` | Actions |
| `Toolbar` | Sticky Save / Preview / Back rows |
| `SplitPane` | Editor + preview |
| `StatusBanner` | Inline load/error/info |
| `Skeleton` | Loading placeholders |
| `EmptyState` | Empty lists |
| `SectionEditorLayout` | Create/Edit audit report sections |
| `DataTable` / `.tbl` | Lists — prefer `DataTable` for search/filter/sort |

shadcn under `components/ui/` is substrate only; product UI goes through Atoms/kit.

## Async UX contract

1. **Loading** — skeleton in content; toolbar `aria-busy` / disabled.
2. **Empty** — `EmptyState` + one primary CTA.
3. **Error** — toast + recoverable inline banner; never wipe loaded data on failed refresh.
4. **Dirty** — warn before navigate when section editors have unsaved changes (where wired).

## PR checklist

- [ ] Uses kit Field/Button (no new local `inputCls` / hex)
- [ ] `PageHeader` or `SectionHeader` present
- [ ] Empty + loading states handled (`EmptyState`, `Loading` / `Skeleton`, `StatusBanner`)
- [ ] Create vs Edit labels correct when on report routes
- [ ] Long lists use `DataTable` or `VirtualList` when >100 rows
- [ ] New routes are `React.lazy` wrapped in `App.js` when heavy
- [ ] No new glow / rounded-full pill clusters / purple gradients
- [ ] Mobile: no horizontal overflow; shell nav works off-canvas

## Related files

- Tokens: `frontend/src/index.css`, `frontend/tailwind.config.js`
- Atoms: `frontend/src/components/Atoms.jsx`
- Kit: `frontend/src/components/kit/*`
- Shell: `frontend/src/components/AppShell.jsx`, `frontend/src/components/nav-config.js`
