# Interactive farm diorama

**Superseded:** the current presentation loads `professional-environments.js` and locally rendered artwork. `scene3d.js` is retained as unused earlier work. See `docs/VISUAL-OVERHAUL.md` for the current implementation, asset licenses and verification. The following notes describe the previous procedural implementation, not the active UI.

Original procedural Three.js geometry (not an animated flat image). Local Three.js 0.180.0 and OrbitControls are vendored under vendor/ with the upstream MIT LICENSE. OrbitControls import is adjusted to the local module. No CDN runtime or API change.

The canvas renders the farmhouse, orchard trees, greenhouse, crop rows, tractor, monitoring station, terrain and water. Explore mode supports orbit/pan/dolly with mouse or touch. Move mode raycasts objects against the ground plane and moves the selected group. The object selector and labeled buttons provide a keyboard alternative for object translation/rotation and camera movement. Changes affect only the current illustrative scene and never PostgreSQL records. Restore resets object positions and the camera.

The existing pause control and reduced-motion preference disable automatic camera/vegetation motion; manual manipulation remains available. Pixel ratio is capped at 1.5 and rendering at about 30 FPS; hidden/offscreen scenes skip drawing. A failed WebGL initialization leaves the existing raster background and data views available. Context loss is announced. GPU resources are disposed on navigation away.

Verified: local browser WebGL rendering; tractor selection, translation and rotation controls; mobile 430px scene and no horizontal overflow; 16 existing frontend tests passed. Real-device Safari and direct finger dragging remain unverified. Assets are a stylized original 3D diorama, not photorealistic scanned models or the reference image's original assets.
