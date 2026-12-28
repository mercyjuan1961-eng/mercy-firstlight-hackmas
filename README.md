# MERCY FIRSTLIGHT ☀️
A personal maintainer agent for a focused 15-, 30-, or 60-minute work session. Built for Fly.io Hack-mas 2026 by Mercy Guadalupe Ibarra Mayor and Juan Carlos Ricart Cortés, Alicante, Spain, with ChatGPT assistance.

## What it does
FIRSTLIGHT reads public GitHub issue metadata through a real Fly Sprite Custom API connector. It filters pull requests, identifies potential duplicate reports, ranks issues by documented labels, and proposes a time-limited plan only when explicit estimates exist. Unestimated issues are deferred for human triage. The agent never sends updates to GitHub. Its demo fixture is explicitly fictional, and progress markers are saved locally in the browser.

## Run locally
Requires Python 3, no dependencies:

```sh
python3 firstlight.py
```

Open http://localhost:8080. The sample dataset runs without a connector. Run `python3 -m unittest -v test_firstlight.py` for the deterministic tests. Live mode is available inside a Fly Sprite with the configured custom connector.

## Fly deployment
Configure a Custom API connector named `github-public-firstlight`, with base URL `https://api.github.com`, public version header `X-GitHub-Api-Version: 2026-03-10`, no authentication credential, and authorization only for the target Sprite. Start `python3 firstlight.py` on port 8080 as a Sprite HTTP service. Only the public `github/docs` repository is accepted. No private GitHub access or issue mutations.

## Verified on December 28, 2026
- 19/19 automated tests pass inside the deployed Fly Sprite.
- Actual connector fetch: 50 public GitHub records, 28 issue records retained after normalization; none with supported explicit estimate labels, so FIRSTLIGHT correctly deferred all rather than manufacturing estimates.
- HTTP sample plan: 7 synthetic issues, 15/15 minutes allocated, 5 deferred. HTTP live plan: 28 issues, 0 minutes assigned, 28 deferred.
- Original source created during Hack-mas, no commercial code, account secrets, personal reports or proprietary assets.

Copyright 2026 Mercy Guadalupe Ibarra Mayor. All rights reserved. This repository is provided for contest review and inspection.
