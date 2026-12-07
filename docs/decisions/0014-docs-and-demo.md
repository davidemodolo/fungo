# 0014: Documentation site and live demo on GitHub Pages

Status: accepted.

## Context
The README had grown into the whole manual, and the only way to see the app was to install it,
which needs an NVIDIA GPU, Docker and Tailscale.

## Decision
- **MkDocs with the Material theme**, built in its official image
  (`squidfunk/mkdocs-material`, pinned by digest) by `make docs`, the same command locally and in
  the workflow. Material is the most used MkDocs theme, but it is in its final maintenance period
  (critical fixes and security updates only, until its end of life on May 5, 2027):
  its authors moved to Zensical, a successor that reads the same `mkdocs.yml` and Markdown. The
  site uses no plugins on purpose, so the exit is to switch the image to Zensical; plain MkDocs
  with another theme also works, since the pages are plain Markdown.
- **The README stays the front page on GitHub**, short, and points to the site for the details.
  ADRs and the user guide are the same files in both places.
- **The demo is the real app** (`services/web/public`, copied at build time) with
  `demo/fungo-demo.js` loaded first. It replaces `fetch` for `api/` paths and `EventSource` in
  that page and answers from made up data kept in the tab, so every screen works without a server
  and the demo never drifts from the app. Provider presets and cloud models are read from the core
  sources at build time.
- The app now uses **relative paths** for its files and API calls, so the same files work at the
  root of a server and under a sub-path such as `/fungo/demo/`.
- **Publishing**: a workflow builds on every push to `main` and deploys with the official Pages
  actions, pinned by commit. Pages must be set to "GitHub Actions" as source.

## Alternatives
- Mock Service Worker (MSW): the standard tool for faking an API in the browser, but one more
  dependency for what a hundred lines do here, and the demo would then need a service worker.
- A recorded video or screenshots only: nothing to try.
- A hosted backend with fake data: a server to run and secure for a demo.

## Consequences
- The demo's answers are scripted: it shows the app, not the model's quality.
- A new API endpoint needs a case in `demo/fungo-demo.js`, otherwise the demo answers 404 there.
