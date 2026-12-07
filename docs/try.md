# Try the demo

The demo is the real Fungo web app running in your browser, with a stand-in for the server that
answers from made up data. Every screen works: Home, chat, approvals, memory, apps, activity,
settings and the first run wizard.

[Open the demo](../demo/){ .md-button .md-button--primary }

!!! info "What is different from the real thing"
    - Nothing leaves your browser. The data lives in this tab and is gone when you close it.
    - The assistant's answers are scripted, not written by a model, so it understands only a few
      kinds of request (below).
    - Connecting an account always succeeds and checking a cloud key never does: there is no
      server to talk to.
    - The sign in password is `fungo-demo`. If you start again from the first run wizard, the
      password you choose there (8 characters at least) replaces it.

## Things to try

- On **Home**, open a card and tap *Reply that 11:00 works*: the chat writes the email and waits
  for your approval. Approve it, go back to Home, and the card is gone.
- In the chat ask *What is on my calendar tomorrow?*, *Anything important in my mail?*,
  *Remember that I like jazz* or *Play some music*.
- In **Menu, Activity** tap *Look for news*: a few seconds later a new card shows up on Home by
  itself, the way the background engine works.
- In **Menu, Memory** tap *Dream now*, or open and edit the memory files.
- In **Menu, Apps** change what each app may do, or connect an account.
- The *First run* button at the top starts from the setup wizard, *Reset* goes back to the demo data.
