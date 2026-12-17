# G4 — Browser golden task

A small, self-contained local test site used to exercise the `mcp/browser`
server (M6): open, accessibility snapshot, type, click, screenshot, close.

## Task

Open the test site served at `http://localhost:8976/`, fill out the contact
form (name, email, message), submit it, verify the confirmation appears, and
capture **three verified screenshots**:

1. `screenshot-1.png` — the empty form page
2. `screenshot-2.png` — the form filled in
3. `screenshot-3.png` — the confirmation after submit

Each screenshot step must be recorded in the run manifest (C4) with a caption
and `verified: true`, and every claim about the page must cite a screenshot.

## Test site

`site/` is a static HTML page served by `python site/serve.py` (or any HTTP
server). It is only reachable on `localhost`, which is in the browser
server's default domain allowlist.

## Acceptance (G4)

- `mcp/browser` opens `http://localhost:8976/` and returns a session id +
  accessibility snapshot.
- `type` + `click` fill and submit the form.
- 3 screenshots are saved under `runs/<run_id>/screenshots/` and referenced by
  captioned, verified manifest steps.
- `close` releases the browser.
- The manifest validates against `schemas/evidence-1.json`.
