# Shared visual contract • web and native Android

Use the existing [Qualivern Figma file](https://www.figma.com/design/L9vgeJKueBgxprlrwVyAwA) and the preserved local handoffs. TP-DES-002 governs parity. TP-DES-003 and its token collection (19:394) govern personal appearance, including settings frames 19:46, 19:310 and 19:380. Layout and typography use DESIGN.md in the historical freeze. Retain the Qualivern rename in QUAL-DES-004. QV-002 uses these records and prior metadata. No new live Figma fidelity audit or edits are claimed.

## Color resolution

The table reproduces the handoff's authored values. The alias table shows the Indigo default. Substitute the chosen matching accent and tint together. These are display tokens, never authorization, severity or approval data.

| Role | Light | Dark |
|---|---|---|
| surface/canvas | #F8FAFC | #0F172A |
| surface/card | #FFFFFF | #182235 |
| surface/subtle | #F1F5F9 | #243248 |
| text/default | #0F172A | #F8FAFC |
| text/muted | #475569 | #CBD5E1 |
| border/control | #64748B | #94A3B8 |
| border/divider | #E2E8F0 | #334155 |
| primary/on | #FFFFFF | #0F172A |
| status/pass | #14532D | #86EFAC |
| status/fail | #BA1A1A | #FDA4AF |
| status/warning | #92400E | #FCD34D |
| status/pending | #475569 | #CBD5E1 |
| status/validation | #93000A | #FCA5A5 |
| accent/Indigo | #3730A3 | #A5B4FC |
| accent/Blue | #1D4ED8 | #93C5FD |
| accent/Teal | #0F766E | #5EEAD4 |
| accent/Forest | #166534 | #86EFAC |
| accent/Plum | #7E22CE | #D8B4FE |
| accent/Rose | #9F1239 | #FDA4AF |
| accent/Amber | #92400E | #FCD34D |
| accent/Slate | #334155 | #CBD5E1 |
| tint/Indigo | #F0F2F8 | #1A2239 |
| tint/Blue | #EFF3FB | #182339 |
| tint/Teal | #EFF5F6 | #152636 |
| tint/Forest | #EFF4F4 | #172633 |
| tint/Plum | #F3F1FA | #1D2239 |
| tint/Rose | #F4F1F4 | #202133 |
| tint/Amber | #F4F3F2 | #20242C |
| tint/Slate | #F0F3F5 | #1C2437 |

| Alias | Default source |
|---|---|
| primary/base | accent/Indigo |
| navigation/active | primary/base |
| navigation/surface | surface/card |
| interactive/focus | primary/base |
| interactive/disabled | text/muted |
| interactive/selected | primary/base |
| interactive/hover | surface/subtle |
| interactive/pressed | primary/base |
| surface/minimal | surface/card |
| surface/default | surface/canvas |
| surface/softTint | tint/Indigo |
| navigation/text | text/default |
| interactive/onPressed | primary/on |

## Preference state and interaction

- Store exactly the four choices per account through GET and PUT /api/v1/me/appearance. Wire values are mode (system, light, dark), accent (indigo, blue, teal, forest, plum, rose, amber, slate), background (default, soft_tint, minimal) and deviceColor (boolean). Defaults system, indigo, default and false are proposed. Version writes with ETag. Keep the last confirmed choices, current draft and locally resolved colors distinct.
- System follows OS changes, Light if unknown. Explicit modes stay fixed. Default uses canvas. Soft Tint changes the page only. Minimal uses the card surface with separators. Preserve Indigo branding and independent status and chart meanings. Always show a status label and another cue beyond color.
- Only use device color on explicit request and a trusted platform palette. For device tint blend 4% light-mode or 7% dark-mode accent into canvas in sRGB. Require at least 4.5 to 1 text and 3 to 1 meaningful boundaries per TP-DES-003. Check every affected role and fall back as a unit on failure. Explain the fallback. Never infer a browser palette from page content or clear the stored request on an unsupported client. Keep manual accent editable.
- Place personal settings beside web project settings and under Android personal preferences. Also expose an account entry without project membership. Preview updates and announcements are isolated. Reset edits the draft only. Back offers discard or return. Failed save keeps draft and last confirmed choice. A stale save reloads the current profile for explicit comparison. Cache only confirmed choices by account, clear active state on sign-out and resolve OS settings on resume. Never synchronize brightness, device palettes or credentials.
- Map aliases once through a React provider above routes and portals with CSS variables and native color-scheme. In Compose use an app-level MaterialTheme and additional status roles, including dialogs and system bars. The preview uses a nested scope. Scrolling must keep save controls reachable above system insets. No demo state switchers or functional actions in previews.

## Typography, shape and behavior

Web sizes below are CSS px references, expressed as scalable rem in implementation. Android uses corresponding scalable sp text and dp spacing, adjusted for native font metrics. Use Inter with system sans fallback and Source Code Pro with monospace fallback for IDs and technical evidence. Verify redistribution rights before packaging fonts.

| Text roles in order | Size / line / weight |
|---|---|
| display-lg, display-lg-mobile | 36/44/700, 28/36/700 |
| headline-lg, headline-md, headline-sm | 24/32/600, 18/24/600, 15/20/600 |
| title-md, body-md, body-sm | 14/20/600, 14/20/400, 13/18/400 |
| label-lg, label-md, label-sm | 13/18/500, 12/16/500, 12/14/600 |
| mono-md, mono-sm | 13/18/500, 12/16/500 |

Use gaps 4, 8, 16, 24, 32 and section 48. Page margin 24 on desktop. Radii 4 for chips, 6 controls, 8 panels, 12 large containers and full for avatars. Use hairline separation, transient overlay shadows and the 3 px focus ring with 2 px gap. Respect reduced motion. Handoff timings are 100 ms for local feedback and 200 ms for panel changes.

Show idle, hover where available, keyboard focus, selected with check, pressed, disabled with reason, busy, empty, unsaved, saved, validation error, stale, offline and permission-denied states from actual server or interaction state. Do not turn historical examples into production metrics. Use keyboard radio groups, named switches and error associations on web. Use 48 dp Android touch targets, selected semantics, TalkBack labels and logical traversal. Restore focus after a dialog.

## Responsive contract and proposed checks

Use available width and content measurements. Test intermediate widths continuously, including just before and after each transition. The 390 dp Android frame depicts scrolling content, not a fixed screen height.

| Web viewport | Expected behavior |
|---|---|
| 360 px | Drawer, one content column and 16 px gutters. Stack labels and choices if enlarged text no longer fits. Keep primary actions visible. |
| 390 px | Retain drawer, compact preview above controls and two-column swatches where labels fit. Wrap rather than truncate decisions. |
| 391–767 px | Expand content fluidly. Preserve single-column reading order and locally scrollable evidence tables. |
| 768–1023 px | Tablet drawer. Pair short controls only if both remain readable. Show detail in a dedicated pane or drill-in without hiding Back. |
| 1024–1279 px | Laptop reflow to two half-width dashboard panels where possible. Collapse sidebar when needed. Keep filters and submit reachable. |
| 1280–1439 px | Expand the 12-column grid, reserve room for navigation and return to one panel if zoom reduces available width. |
| 1440 px and wider | Use authored 12-column grid, collapsible 256 px sidebar and 56 px utility bar. Extend tables without stretching form labels across the screen. |

At all sizes verify zoom, font scaling, portrait and landscape, long identifiers and conflicting-save messages. No page-wide overflow. Give scrollable data regions names and keyboard access. Check QR-01–03 and QR-08–09 against both clients. Width refinements beyond handoff constraints remain proposed under D9.
