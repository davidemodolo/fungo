# 0013: Screens update by themselves (server sent events)

Status: accepted.

## Context
Each screen loaded its data once. A card found by the background jobs, an approval asked by the
assistant, a job run from Activity or a change made on another device showed up only after a page
reload. Only the approvals badge was polled, every 30 seconds.

Options:

- **Polling every screen** every few seconds: simple, but most requests return nothing new, and
  the delay is the polling interval.
- **WebSocket**: two way, which Fungo does not need; one more protocol through Caddy and Tailscale.
- **Server sent events (SSE)**: one long lived HTTP response, one way, reconnects by itself in the
  browser (`EventSource`), sends the session cookie, already used by the chat stream.

## Decision
- `GET /api/events` (signed in only) is an SSE stream of hints: a word saying what changed
  (`cards`, `actions`, `job:collect`...), never data. The screen asks the API again with its own
  session, so the stream adds no new way to read anything.
- Core announces: every successful `POST`, `PUT` or `DELETE` under `/api/` (a small ASGI
  middleware, so a new endpoint is covered without remembering to), every finished job, every
  gatekeeper event (an approval asked or decided, also from a phone notification), the end of a
  chat turn. Marking a card as seen is not announced: the redraw would remove its "new" look at once.
- In the app, a page that can reload returns a function; the router calls it on a hint (debounced
  300 ms) and when the app comes back to the foreground, since phones drop the stream in the
  background. Pages draw again only when the data differs from what is on screen, so a reload that
  brings nothing new does not close what the user opened.
- Settings and the chat do not reload: they hold what the user is typing.

## Consequences
- One open HTTP connection per open app; a keepalive comment every 25 seconds. Uvicorn stops
  waiting for these streams 3 seconds after a shutdown request.
- Hints are in memory: a screen that misses some (stream down, app in the background) catches up
  with a full reload on reconnect or on coming back.
- The 30 second badge polling is gone; the two full page reloads (sign out, "Dream now") too.
