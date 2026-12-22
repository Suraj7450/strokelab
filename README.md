# StrokeLab

Watch art take shape, one mark at a time. StrokeLab is a browser-only AI vector painting studio, built for [Pollinations quest #23937](https://github.com/pollinations/pollinations/issues/23937).

[![Made with pollinations.ai](https://raw.githubusercontent.com/pollinations/pollinations/main/packages/ui/src/brand/badge-made-with.svg)](https://pollinations.ai/)

## Experience

Type a scene, choose Gouache, Ink, Abstract or Minimal, then press **Paint my scene**. One text request to GPT-5.4 Nano returns an ordered drawing plan. The browser validates colors, finite coordinates, point and stroke counts, widths and fill flags, then renders only data onto its Canvas API. Each line or polygon boundary is drawn progressively, filling closed shapes at completion. No generated HTML, JavaScript or external images execute. Pause, resume, restart, scrub through the timeline, change speed and export the current frame to PNG. The included hand-authored alpine sample runs without signing in or using credits.

## Pollinations Pay

The app uses the [OAuth authorization-code + PKCE flow](https://github.com/pollinations/pollinations/blob/main/BRING_YOUR_OWN_POLLEN.md) with a single-model grant, $1 prefilled budget and seven-day expiry. No App Key, developer markup, profile/usage scope, external backend, API key paste or hardcoded secret. Each generation first fetches the public model catalog and requires `openai/gpt-5.4-nano` to have `paid_only: false` and `/v1/chat/completions` support. Otherwise it sends no generation. Quest-eligible does not mean unlimited or zero-cost; each user pays from their own approved balance. A user can revoke their key in the Pollinations dashboard. Keys and OAuth verifier are tab-scoped sessionStorage; callback state is checked and callback parameters are removed. No long-term tracking.

## Run and deploy

Use the supplied static files (`index.html`, `favicon.svg`) with GitHub Pages or any HTTPS static host. For local development use `python3 -m http.server 8000` and visit `http://localhost:8000` (PKCE requires secure context). No build or installation required for the app itself. Pollinations is the only application backend.

## Verification

Run `python3 tests.py` with Playwright installed; optionally set `TEST_CHROMIUM` to a local Chromium executable. The browser tests intercept all OAuth and generation requests; the public model catalog was verified independently. Live model generation isn't performed by the test suite. The sample is hand-authored, not represented as an AI result.
