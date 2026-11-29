# Combined UI verification

Run `node tests/ui.cjs` with Playwright available to Node and Microsoft Edge
installed. The test routes serve the real HTML/CSS/JS with simulated camera and
recognition API responses. The app's Python environment remains unchanged.

## Delivery gate

- Hard gate PASS: welcome/back/workspace navigation works; camera requests stay
  at zero until Start camera. Heading focus follows screen changes.
- Controls PASS: exercised camera start/stop, both modes, mirror, detection,
  record/cancel, sign acceptance, Help/close, shortcut switch, Space, Backspace,
  Clear, and Copy (including the clipboard selection fallback).
- Keyboard PASS: Space applies accepted events before the separator; Enter
  accepts a reviewed sign once; repeated Enter does not duplicate it. Draft
  typing remains native. Help closes on Escape and restores focus.
- States PASS: preparation progress, prediction review, camera errors, and
  connection loss were exercised through simulated API responses.
- Responsive PASS: all three screens checked for overflow at narrow/tablet/wide
  sizes; workspace checked at 375, 768, 1024, and 1440 pixels. Enlarged root text
  at a 640-pixel viewport and reduced-motion styles also passed.
- Runtime PASS: no browser JavaScript exceptions. Node and Python syntax checks
  passed. Flask test client rendered the actual template and verified timing
  fields, camera initially off, mode changes, and rejected stale acceptance.
- Purpose gate PASS: teal marks actions, preview and text surfaces distinguish
  input/output, typography uses local system fonts. Reasons recorded in DESIGN.md.
- Liveliness PASS: Energy 1 / Rhythm 2 / Motion 1; welcome headline, instructional
  sections, and camera/draft workspace have distinct content-driven compositions.
- Honesty PASS: no fabricated metrics or generated assets. Sign margins stay
  separate from letter confidence; lighting guidance makes no accuracy promise.
- Quality PASS: owner-selected light theme; no new framework, fonts, or runtime
  dependencies; draft localStorage key and server generation checks retained.

Physical webcam capture and real model predictions were not exercised in this
UI verification. Existing recognizers and preprocessing were not changed.
