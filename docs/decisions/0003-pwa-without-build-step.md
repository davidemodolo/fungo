# 0003: PWA in plain JavaScript modules, no framework, no build

Status: accepted. PLAN.md allowed SvelteKit or React with the decision to be recorded here.

## Decision
`services/web/public` is static files: ES modules, one CSS file, a service worker and a manifest.
Caddy serves them directly. All text goes through `textContent`, so content from emails or models
cannot inject HTML. The CSP is `script-src 'self'`.

## Why
Seven small pages, one user, no shared state beyond the API. A framework would add Node, a build
container and a dependency tree to audit, for no gain. The project is maintained by one person and
should still build in years without `npm install` surprises.

## Rejected
SvelteKit (static adapter): good choice if the UI grows a lot; migrating is mechanical because
pages are separate modules with a `(main) => void` signature.

## Consequences
No type checking and no component library. Accessibility is done by hand: labels tied to fields,
`aria-live` on the chat, 44 px touch targets (checked by `make ui-test`).
