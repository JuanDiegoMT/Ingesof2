# Presentation change report

The baseline is saved locally in `.venv/design-baseline/` (ignored by Git).

## Implemented
- Desktop-only typography, grids, readable panels and local illustrative farm scenes.
- Six mobile native scroll-snap sections, with per-section vertical scrolling.
- Previous/next navigation, account access, route synchronization and inert off-screen sections.
- Existing login form is moved on mobile and restored on desktop; no duplicated authentication.
- Password visibility toggle on mobile, preserved chat draft, responsive theme/farm controls.
- Distinct original SVG scenes for each mobile section; no network asset dependency or invented coordinates.

## Verification actually performed
- PASS: 16 existing frontend tests (`node --test frontend/tests/*.test.js`).
- PASS: `node --check frontend/js/mobile-layout.js` and `git diff --check`.
- PASS: browser layout at 320 and 430 px, six sections, route navigation, previous/next boundaries, account access, one non-inert section, chat draft preservation.
- PASS: 1440 px desktop restoration, original login dialog restored, mobile track removed; no page-level horizontal overflow at checked sizes.
- PASS: initial working-tree diffs preserved for index.html, app.js, config.js and iot_ui.js.
- Browser console inspection returned no error entries.
- Taste GATE: ERROR. Checker Chrome exited early; copy/consistency/layout checks were not completed. The separate interactive browser checks above did execute. No gate rerun or waiver applied.

## Not verified / pending
- Real iPhone Safari, WebKit, Firefox, 375/390/1024/1920 widths, 200% zoom and full screen-reader/contrast audit remain unverified.
- Actual finger swipes and keyboard opening need a real-device check; native snap layout and editing lock are implemented.
- No production or demo records were changed. Authenticated farm-switch/IoT/finance/market CRUD regression was not executed in this pass.
- Rich photorealistic 3D reference assets were not supplied. Lightweight original vector dioramas are the fallback, explicitly labeled illustrative.
- Dedicated desktop account route/sidebar link and shared identity/session improvements need approval under the supplied briefs. Proposed shared edit: add a #cuenta section and nav link in index.html, extend dashboard.js route labels/handling, and reuse existing account controls. Do not duplicate authentication or change the backend.

## Assets
Original SVG illustrations are in assets/desktop and assets/mobile. Per set: inicio 2494 B, fincas 2558 B, sensores 2622 B, mercado 2714 B, asistente 2648 B, cuenta 2558 B. Each set is under 16 KB. No external licenses or imagery. The desktop account asset is reserved for the pending shared account route.

## Preview
Use the project's existing frontend server and reload the browser. No new runtime dependencies, installation, migrations or server configuration are required.
