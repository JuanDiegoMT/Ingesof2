# AgroDecide visual overhaul — 2026-12-02

## Implemented frontend

The active presentation entry is `frontend/js/desktop/professional-environments.js`, loaded by `frontend/js/mobile-layout.js`. It replaces the procedural Three.js presentation with seven distinct, locally stored, detailed agricultural dioramas. The old `scene3d.js` is no longer imported. The existing vanilla JavaScript stack is retained: there is no React migration, authentication rewrite or database migration.

Each scene has textured buildings, varied vegetation, warm sunlight, terrain detail and consistent miniature art direction. Cream surfaces, olive selected states, licensed navigation icons and pressed-button shadows replace the primitive scene controls. The panda keeps the existing theme-dependent appearance. Charts and forms remain live HTML, separate from illustrative artwork.

Desktop places the scene between left navigation and data. Mobile places it first inside the active vertically scrollable section. Existing six-section horizontal snap navigation and previous/next controls remain available. The same login form moves between the desktop dialog and mobile account section. Each environmental action is an accessible HTML link. A same-section action scrolls to the actual records or form below the art.

Image exploration is deliberately labeled **Explorar imagen**: it supports bounded image translation and zoom, with a keyboard alternative. Ambient image motion respects the pause control and reduced-motion preference. These are rendered illustrations, not independently movable real-time 3D objects, in accordance with the latest brief's preferred Priority A strategy.

## Sources, licenses and selection

The detailed inventory is `frontend/assets/licenses/asset-manifest.json`. It records sources, creators where known, licenses, attribution, sections, paths, byte sizes and image hashes. No purchase was made and no download restriction was bypassed.

| Source | Evaluation and use |
|---|---|
| [Poly Haven](https://polyhaven.com/license) | Researched its CC0 library and [synthetic wood asset](https://polyhaven.com/a/synthetic_wood). The universal scraper encountered an access challenge and returned zero records. Scraping stopped; no Poly Haven files were downloaded or incorporated. |
| [Sketchfab farmhouse](https://sketchfab.com/3d-models/farmhouse-stylized-82eedc5296bd42b5a4410a2f44e092c7) | Considered farmhouse assets. Stylized/low-poly candidates did not meet the requested finish. No files incorporated; no unverified asset license is asserted. |
| [ambientCG Wood066](https://ambientcg.com/view?id=Wood066) | Selected and downloaded the public 1K JPG archive. Its valid color texture is locally integrated in the navigation action trays. Individual asset page and [license documentation](https://docs.ambientcg.com/license/) establish CC0. |
| [Blendkit](https://www.blendkit.com/docs/licenses/) | Reviewed CC0 and Royalty Free options. No individual asset was selected or downloaded. General commercial-use permission is not treated as permission to redistribute arbitrary source models. |
| [Fab](https://dev.epicgames.com/documentation/en-us/fab/purchasing-and-downloading-assets-in-fab) | Reviewed download flow and [irrigation equipment candidate](https://www.fab.com/listings/1fadecd0-cd47-4af3-a64e-3b70b521bf57). No purchase, EULA acceptance or asset download. |
| [CGTrader](https://www.cgtrader.com/free-3d-models/exterior/house/farmhouse--3) | Researched farmhouse candidates. No individual license was verified for incorporation; no download or purchase. |
| [Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Paisaje_Colombiano_-_Colombian_Landscape.jpg) | Considered Colombian landscape photography. It does not supply the consistent seven-scene miniature compositions. No image incorporated. |
| [Lucide](https://lucide.dev/license) | Six locally integrated SVG navigation icons from `lucide-static@0.468.0`. Original ISC/MIT notices retained in `frontend/assets/licenses/lucide-LICENSE`. |
| OpenAI image generation tool | Generated seven original project-specific compositions. These are clearly identified as AI-generated output under applicable service terms, not mislabeled as CC0, purchased models or real photographs of the user's farms. |

Searches covered miniature farm dioramas, realistic isometric agricultural landscapes, Colombian Andean farms, textured farmhouses, photogrammetry vegetation, potato plantations, avocado trees, irrigation GLTF, rural market dioramas and tactile/skeuomorphic interface references. Complete compositions were selected over assembling inconsistent individual models.

The requested universal-web-scraper workflow was actually executed. The ambientCG license job succeeded with one relevant record. The Poly Haven job failed with zero records and was not bypassed. The skill's original Python launcher referenced a removed interpreter; an isolated project research environment was used with the same router, robots checks and usage accounting. It did not change application dependencies.

## Performance

- Each environment has a 768px WebP, a larger WebP and a JPEG fallback.
- Mobile WebP files are 161,738–211,952 bytes; all fourteen WebP variants together total 4,292,938 bytes.
- Only the active scene is assigned to the main picture element. The separate login image uses lazy loading.
- All runtime artwork, icons and texture files are local. No asset-site hotlink or external rendering dependency is required.
- `frontend/art-worker.js` caches only local environment requests. It never caches API responses, credentials or user records. Previously visited artwork can be reused; this does **not** establish offline application or synchronization support.
- The active presentation creates zero WebGL canvases and does not load the previous Three.js scene.

## Visual and functionality checks

| Check | Result |
|---|---|
| Mobile 430 × 932 viewport | Measured in the live browser; six section scenes inspected; no document-level horizontal overflow. |
| Mobile 393 × 852 viewport | Measured in the live browser; no document-level horizontal overflow; native previous/next paging works. |
| Desktop 1440 × 1000 | Live composition and login dialog inspected. |
| Screenshots | Actual browser captures of Inicio, Mis fincas, Sensores, Mercado, Asistente, Mi cuenta and login were emitted inline in the task conversation. They were not exported as standalone screenshot files. `environment-contact-sheet.jpg` is an artwork contact sheet, not a UI screenshot. |
| Contrast/navigation corrections | Fixed dark-theme account text on cream surfaces, the active account navigation state, the login artwork size and stale mobile paging timers during layout changes. |
| Assistant draft | A typed question remained after navigating to account and back. Existing submit handler preserved; LLM remains explicitly disconnected. |
| Exploration | Keyboard ArrowRight changed image translation to 8px at zoom 1.16; ending exploration restored the control. |
| Runtime console | No warnings/errors returned by the final inspected browser log query. |
| Assets | All 28 manifest files matched recorded sizes and returned HTTP 200 from the local app. All 22 raster files decoded successfully. |
| JavaScript syntax | `node --check` passed for professional-environments.js, mobile-layout.js and art-worker.js. |
| Frontend tests | `node --test frontend/tests/*.test.js`: 16 passed, zero failed. Covers API mapping, authentication events, state handling, farm routing, market calculations and backend-host selection. |
| Diff whitespace | `git diff --check` passed; only existing LF/CRLF conversion warnings. |

## Limits and follow-up acceptance

Physical iPhone Safari, touch gestures, browser speech permissions, real-device frame rates and offline behavior were not tested. Browser viewport checks use the available desktop browser, not Safari emulation. The earlier Taste automated browser gate failed because its Chrome launcher could not start; it is not represented as passing. Direct browser visual checks above succeeded.

Authenticated CRUD operations and PostgreSQL connectivity were not re-exercised during this presentation change. Existing backend, API, authentication and data handlers remain in place. The user's four pre-existing tracked modifications were left unchanged by this overhaul. The current app explicitly reports its missing LLM connection; no model replies or RAG capability were fabricated.

The new compositions provide image exploration rather than object-level 3D rotation. Original reference assets are not copied. The provided licensed line icons sit on tactile button surfaces; they are not photorealistic 3D icon models. These distinctions should remain explicit in acceptance review.
