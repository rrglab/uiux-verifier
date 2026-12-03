# UI/UX Verifier

A standalone browser acceptance gate for static UI prototypes, extracted from the REHT Research Group UI/UX Factory. Acceptance criteria stay outside the candidate.

Python 3.11+, Playwright 1.61–1.62 and Chromium. Node is optional for non-executing inline JavaScript syntax preflight.

```sh
python -m pip install -e .
python -m playwright install chromium
python -m uiux_verify demo ./demo-results
python -m uiux_verify verify brief.json ./candidate ./evidence --trusted-local
python -m unittest discover -s tests -v
```

Use a new evidence directory outside the candidate. The demo uses a deterministic synthetic prototype. For your own prototype, write a JSON brief containing nonempty product, audience, outcome and checks. Each check has a kind and selector. Supported kinds: visible, click_visible, fill_visible (value), keyboard_visible (key: Enter, Space, Escape, Tab). Interaction checks also require an initially hidden expect selector; at least one interaction is required. See examples/brief.json.

The verifier runs Chromium at mobile, tablet and desktop sizes, tests interaction transitions, checks horizontal overflow, page errors and basic accessible control names, and stores screenshots plus SHA-256 hashes and receipt.json. Local static file serving supports media byte ranges. HTTP routing rejects nonlocal requests and non-read methods; WebSockets are blocked. These controls are **not** a security sandbox or guaranteed network isolation. Use only trusted prototypes, and use external isolation when appropriate. Evidence can contain candidate content, selectors and diagnostics; keep sensitive evidence private. No external agent, deployment, full WCAG audit, subjective design assessment or production readiness claim is included.

Apache-2.0. Original extracted components and public adaptations; no private repository history, provider integration, installed-skill inventory or product assets.
