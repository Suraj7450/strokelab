# StrokeLab

Watch art take shape, one mark at a time. StrokeLab is a browser-only AI vector painting studio, built for [Pollinations quest #23937](https://github.com/pollinations/pollinations/issues/23937).

[![Made with pollinations.ai](https://raw.githubusercontent.com/pollinations/pollinations/main/packages/ui/src/brand/badge-made-with.svg)](https://pollinations.ai/)

## Experience

Type a scene, choose Gouache, Ink, Abstract or Minimal, then press **Paint my scene**. Choose **Detail** (GPT-5.4 Mini, default) or **Sketch** (GPT-5.4 Nano, lower cost). Each drawing uses one text-model request. The artist receives style-specific composition, silhouette, perspective, lighting and texture guidance and outputs a bounded JSON drawing plan using cubic/quadratic curves, ellipses, opacity, optional two-stop linear gradients, and procedural painterly brushes (ink, wash, dry, gouache) with pressure, taper, grain and clipped pigment texture. The browser validates the geometry and renders it through Canvas: outlines and strokes are drawn progressively, filling closed shapes at completion. Legacy polygon data remains supported. No generated HTML, JavaScript or external images execute. Pause, resume, restart, scrub through the timeline, change speed and export the current frame to PNG. Three authored studio demonstrations (Atlantic cliffs, kingfisher and the original alpine lake) run without signing in or credits and are clearly labeled as authored, not live Pollinations results.

An optional, explicit **Refine painting** action appears once a generated artwork is complete. It sends the current canvas JPEG and original prompt/style to the same authorized, currently Quest-eligible vision model, asking for up to 40 localized finishing marks. Large replacement shapes, excess coverage and invalid marks are rejected; the original background, title and strokes stay intact. The extra request is not automatic and requires a separate click with an approximate cost note (image tokens vary).

## Pollinations Pay

The app uses the [OAuth authorization-code + PKCE flow](https://github.com/pollinations/pollinations/blob/main/BRING_YOUR_OWN_POLLEN.md) with a single-model grant, $1 prefilled budget and seven-day expiry. No App Key, developer markup, profile/usage scope, external backend, API key paste or hardcoded secret. Each generation first fetches the public model catalog and requires the selected model (`openai/gpt-5.4-mini` or `openai/gpt-5.4-nano`) to have `paid_only: false`, `/v1/chat/completions` and JSON response-format support. The app displays an approximate credit estimate from the public catalog (snapshot before the first request, refreshed at validation); the estimate uses 2,000 prompt tokens and the selected output cap, and actual cost varies. Model-switching requires explicit reconnect to authorize the new model; existing v1 Nano keys retain their original scope. Otherwise it sends no generation. Quest-eligible does not mean unlimited or zero-cost; each user pays from their own approved balance. A user can revoke their key in the Pollinations dashboard. Keys and OAuth verifier are tab-scoped sessionStorage; callback state is checked and callback parameters are removed. No long-term tracking.

## Run and deploy

Use the supplied static files (`index.html`, `artwork-demos.js`, `favicon.svg`) with GitHub Pages or any HTTPS static host. For local development use `python3 -m http.server 8000` and visit `http://localhost:8000` (PKCE requires secure context). No build or installation required for the app itself. Pollinations is the only application backend.

## Verification

Run `python3 tests.py` with Playwright installed; optionally set `TEST_CHROMIUM` to a local Chromium executable. The browser tests intercept all OAuth and generation requests; the public model catalog was verified independently. Live model generation isn't performed by the test suite. The sample drawing plans are hand-authored/AI-assisted, not represented as live provider results. The real renderer is tested with pixel assertions for gradients, curves, rotated ellipses and opacity, invalid mark handling, deterministic timeline replay and model-specific key permissions. The browser verification also exercises painterly pressure/texture determinism and optional refinement via mocked provider responses. No live provider credits are used.
