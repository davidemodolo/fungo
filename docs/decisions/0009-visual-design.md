# 0009: Visual design in the spirit of Truffle

Status: accepted.

## Context
The first PWA was a generic tabbed web app. The goal is an assistant that feels calm and personal,
like the Truffle app (truffle.net): a soft fog background, floating white cards, very little
chrome, one black button for the action that matters, a warm glow while the assistant works.

## Decision
- **No tab bar.** A dock at the bottom of every screen: Home/Chat toggle on the left, the *Ask
  Fungo* pill in the middle (the only text input, with photo and voice), a Menu button on the
  right that opens a sheet with Approvals, Memory, Apps, Activity, Settings.
- **Home is loose, not a grid.** Cards float in up to three columns, each centred on its own so
  they start at different heights, with a slow drift (off with reduced motion). What needs the
  user (approvals, urgent cards) goes in the middle column, the rest in the shortest one. Action
  cards show only what they are about; feedback and "Why this?" open on tap. Pending approvals
  are cards too, with Deny and Approve.
- **Two kinds of card.** Low priority cards with nothing to do are *notes*: one glanceable line
  that opens on tap. Cards with something to do show their prompts; the black button is kept for
  Approve only. Card text may use `**bold**` and app tags (`[mail]`, `[calendar]`, `[notes]`) that
  the UI draws as small icons; it is never rendered as HTML, and notifications strip the markup.
  Cards may carry `people` (shown as initials) and up to 3 `facts` (side by side figures).
- **Chat** writes the assistant's answer on the page (no bubble); the user's messages sit in soft
  grey bubbles; tools and the model used are small pills.
- **Memory** is shown as the last nightly dream under an iridescent orb; files open in sheets.
- **Font**: Figtree (SIL OFL 1.1, `@fontsource-variable/figtree` 5.3.1), self hosted in
  `services/web/public/fonts/`. Truffle uses ABC Diatype Rounded, a commercial font we cannot ship.
- Only the style is taken as a reference. No Truffle assets, names or copy are used; icons and the
  orb are drawn in CSS and SVG in this repo.
- Light and dark themes, `prefers-reduced-motion` respected, touch targets of at least 36 px.

## Consequences
Every page must work with the dock overlay (bottom padding) and the sheet pattern. The UI test
(`make ui-test`) and the README screenshots (`make screenshots`) follow the new navigation.
