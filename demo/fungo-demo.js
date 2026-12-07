// Fungo demo: the real web app (services/web/public), with this file standing in for the server.
// It answers the app's API calls from made up data kept in this browser tab (sessionStorage), and
// plays the server's live update hints. Nothing is sent anywhere. Loaded before the app by the
// demo's index.html (scripts/build-docs.sh); the app itself is not changed for the demo.
// data.json (presets and cloud models) is generated from the core sources at build time.
(() => {
  "use strict";
  const KEY = "fungo-demo-v1";
  const DEMO_PASSWORD = "fungo-demo";   // 8 characters at least, like every Fungo password
  const now = () => Date.now() / 1000;
  const wait = (ms) => new Promise((r) => setTimeout(r, ms));
  const id = () => Math.random().toString(16).slice(2, 14);
  const realFetch = window.fetch.bind(window);
  let shared = null;   // data.json, fetched once

  // ---- Made up data --------------------------------------------------------------------------
  function cover(a, b, c) {
    const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="300" height="300"><defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="${a}"/><stop offset="1" stop-color="${b}"/></linearGradient></defs>
      <rect width="300" height="300" fill="url(#g)"/><circle cx="210" cy="95" r="58" fill="${c}" opacity=".55"/></svg>`;
    return "data:image/svg+xml," + encodeURIComponent(svg);
  }
  const TRACKS = [
    { name: "Slow Tide", artists: "Marea Bassa", album: "Low Water", image: cover("#2f6f73", "#123238", "#9ee8ef") },
    { name: "Paper Lanterns", artists: "The Quiet Rooms", album: "Night Market", image: cover("#a0522d", "#3b1f14", "#fbc3a2") },
    { name: "Northern Window", artists: "Elsa Nord", album: "Winter Light", image: cover("#4b4f9e", "#1b1d3a", "#d6c8fb") },
  ];

  function seed() {
    const t = now(), h = 3600, d = 86400;
    const memory = "# Memory\n\n- Alex lives in Bologna and works as a product designer.\n- Partner: Sam. Sister: Giulia.\n" +
      "- Prefers short answers, in English.\n- Allergic to cats (the neighbour's cat is called Biscotto).\n" +
      "- Renovating the kitchen; the builder is Paolo Ferri.\n- Runs on Tuesday and Thursday mornings.\n";
    return {
      configured: true, signedIn: true, password: DEMO_PASSWORD, nextCard: 100, collected: false,
      settings: {
        language: "en",
        cloud: { enabled: false, model: "anthropic/claude-haiku-5.5", api_key: "", fallback: false },
        proactive: { enabled: true, collect_interval_min: 10, process_interval_min: 5, push_min_priority: 2, max_notifications_per_day: 20,
          quiet_hours: { start: "23:00", end: "07:00" }, digest_time: "08:00", sources: { mail: true, calendar: true, notes: true }, batch_size: 8 },
        dreaming: { enabled: true, time: "03:30" }, ui: { theme: "auto" },
      },
      memory: {
        profile: "# Profile\n\nMy name is Alex. I live in Bologna and work as a product designer.\n",
        instructions: "# Instructions\n\nShort answers. Be informal. Ask before booking anything.\n",
        memory,
        dreams: "# Dreams\n\nDiary of the memory consolidation passes.\n\n" +
          `## ${stamp(t - 2 * d)}\nRead two conversations about the kitchen. Kept the builder's name and the budget.\nAdded 2 facts.\n\n` +
          `## ${stamp(t - d)}\nYou asked to move the dentist twice: noted that late afternoons are hard for you this month.\nAdded 1 fact.\n`,
      },
      cards: [
        card(1, t - 0.4 * h, 3, "**Giulia Neri** asks to move tomorrow's 9:00 call to 11:00 [mail]",
          "The client changed their flight. She needs an answer today to tell them.",
          "She asked for a reply today, and your calendar is free at 11:00.", ["Reply that 11:00 works", "Suggest another time"],
          { people: ["Giulia Neri"], facts: [{ label: "Now", value: "9:00" }, { label: "Asked", value: "11:00" }] }, "giulia.neri@example.com"),
        card(2, t - 2 * h, 2, "**Marco Riva** sent the contract draft, version 3 [mail]",
          "Your comments are in. He would like it signed by Friday.", "A deadline in two days, and it waits for you.",
          ["Summarize the changes", "Reply that I will sign by Friday"], { people: ["Marco Riva"] }, "marco.riva@example.com"),
        card(3, t - 3 * h, 2, "Dentist at **17:30** tomorrow overlaps the **design review** [calendar]",
          "The review was moved to 17:00 this morning and lasts an hour.", "Two events at the same time.",
          ["What else is on tomorrow?"], { facts: [{ label: "Dentist", value: "17:30" }, { label: "Review", value: "17:00 to 18:00" }] }),
        card(4, t - 5 * h, 1, "Your parcel arrives **Thursday** between 9 and 13 [mail]", "", "", []),
        card(5, t - 7 * h, 1, "Invoice **2025-118** from **Ferri Costruzioni** is due in **10 days** [mail]", "Kitchen works, second instalment.",
          "", [], { facts: [{ label: "Amount", value: "€ 3,200" }, { label: "Due", value: "Dec 18" }] }),
        card(6, t - 9 * h, 1, "You wrote three notes this week about the **kitchen** [notes]", "Tiles, the oven, and the budget.", "", []),
      ],
      actions: [action(t - 1.2 * h, "mail", "send_message", "[mail] Send an email to anna@example.com with subject 'Re: Dinner on Saturday'",
        { to: "anna@example.com", subject: "Re: Dinner on Saturday", body: "Saturday at 20:30 is perfect, see you there!" })],
      audit: [],
      jobs: [job("collect", t - 0.2 * h), job("process", t - 0.15 * h), job("digest", t - 5 * h), job("dream", t - 20 * h)],
      llm: [llm("background", "proactive", t - 0.15 * h), llm("chat", "chat", t - 2.1 * h), llm("background", "dream", t - 20 * h)],
      connectors: [
        conn("mail", "review", ["search_messages", "get_message", "check_connection"], ["send_message", "move_message"], "personal"),
        conn("calendar", "review", ["list_events", "check_connection"], ["create_event"]),
        conn("notes", "review", ["list_notes", "read_note", "search_notes"], ["write_note"]),
        conn("files", "read_only", ["list_files", "read_file", "search_files"], []),
        conn("search", "read_write", ["web_search"], []),
        conn("fetch", "read_write", ["fetch"], []),
        conn("spotify", "read_write", ["now_playing", "list_devices", "search_music", "my_playlists", "recently_played", "check_connection"],
          ["play", "pause", "next_track", "previous_track", "set_volume", "add_to_queue", "transfer_playback"]),
      ],
      accounts: {
        mail: { connected: true, provider: "gmail", address: "alex@example.com" },
        calendar: { connected: true, provider: "gmail", kind: "ics", user: "", can_create_events: false },
        spotify: { connected: true, user: "Alex", client_id: "0123456789abcdef0123456789abcdef" },
      },
      music: { track: 0, playing: true, started: t - 40, device: "Kitchen speaker" },
      conversations: [{ id: "c-kitchen", title: "Kitchen budget", created_at: t - d - 2 * h, updated_at: t - d - 2 * h, channel: "pwa",
        messages: [
          msg("user", "How much have we spent on the kitchen so far?", t - d - 2 * h),
          msg("assistant", "From your notes and the two invoices from Ferri Costruzioni: **€ 6,400** of the **€ 11,000** budget. " +
            "The next instalment, € 3,200, is due on December 18.", t - d - 2 * h + 9, { answered_by: "local" }),
        ] }],
    };
  }
  function stamp(ts) { const d = new Date(ts * 1000); return d.toISOString().slice(0, 10) + " " + d.toTimeString().slice(0, 5); }
  function card(cid, t, priority, title, body, why, prompts, extra = {}, from = "") {
    return { id: cid, created_at: t, title, body, why, priority, status: cid === 1 ? "new" : "seen", feedback: null,
      suggested_prompts: prompts, people: extra.people || [], facts: extra.facts || [], from,
      sources: [(title.match(/\[(\w+)\]\s*$/) || [, "mail"])[1]] };
  }
  function action(t, connector, tool, summary, args, status = "pending") {
    return { id: id(), created_at: t, connector, tool, summary, status, decided_at: null, args, result: null };
  }
  const job = (name, t) => ({ id: Math.round(t), job: name, started_at: t, finished_at: t + 2, status: "ok", error: "" });
  const llm = (logical, purpose, t, target = "local") => ({ ts: t, logical, target, ok: 1, ms: 1800, purpose });
  const conn = (name, mode, reads, writes, account = "") => ({ name, account, mode, reachable: true,
    tools: [...reads.map((n) => ({ name: n, class: "read" })), ...writes.map((n) => ({ name: n, class: "write" }))] });
  const msg = (role, content, t, meta = {}) => ({ role, content, created_at: t, meta });

  // ---- State, kept for this tab only ------------------------------------------------------------
  let S = load();
  function load() { try { return JSON.parse(sessionStorage.getItem(KEY)) || seed(); } catch { return seed(); } }
  function save() { sessionStorage.setItem(KEY, JSON.stringify(S)); }
  function reset(firstRun) {
    S = seed();
    if (firstRun) {
      Object.assign(S, { configured: false, signedIn: false, cards: [], actions: [], conversations: [] });
      S.accounts = { mail: { connected: false }, calendar: { connected: false }, spotify: { connected: false } };
    }
    save(); location.hash = "#/home"; location.reload();
  }

  // ---- Live update hints, as the server's /api/events would send them -------------------------
  const streams = new Set();
  class DemoEventSource extends EventTarget {
    constructor(url) {
      super(); this.url = url; this.readyState = 0; this.onmessage = null; this.onopen = null; this.onerror = null;
      streams.add(this);
      setTimeout(() => { if (this.readyState === 2) return; this.readyState = 1; this.onopen?.(new Event("open")); }, 50);
    }
    close() { this.readyState = 2; streams.delete(this); }
    hint(topic) {
      const ev = new MessageEvent("message", { data: topic });
      this.onmessage?.(ev); this.dispatchEvent(ev);
    }
  }
  DemoEventSource.CONNECTING = 0; DemoEventSource.OPEN = 1; DemoEventSource.CLOSED = 2;
  const announce = (topic) => setTimeout(() => streams.forEach((s) => s.hint(topic)), 120);
  window.EventSource = DemoEventSource;

  // ---- Answers -----------------------------------------------------------------------------------
  const json = (data, status = 200) => new Response(JSON.stringify(data), { status, headers: { "content-type": "application/json" } });
  const fail = (status, detail) => json({ detail }, status);
  const audit = (connector, tool, cls, decision, args = {}) => S.audit.unshift({ id: S.audit.length + 1, ts: now(), endpoint: "interactive",
    connector, tool, class: cls, decision, result_status: decision, duration_ms: 40 + Math.round(Math.random() * 300), args_redacted: args });

  function nowPlaying() {
    const m = S.music, tr = TRACKS[m.track], dur = 214000;
    if (!S.accounts.spotify.connected) return { connected: false };
    const progress = m.playing ? Math.min(dur, (now() - m.started) * 1000) : m.progress || 0;
    return { connected: true, active: true, playing: m.playing, item: { ...tr, uri: `spotify:track:demo${m.track}` },
      device: m.device, progress_ms: progress, duration_ms: dur };
  }
  function control(action) {
    const m = S.music;
    if (action === "pause") { m.progress = (now() - m.started) * 1000; m.playing = false; }
    if (action === "play") { m.started = now() - (m.progress || 0) / 1000; m.playing = true; }
    if (action === "next_track" || action === "previous_track") {
      m.track = (m.track + (action === "next_track" ? 1 : TRACKS.length - 1)) % TRACKS.length; m.started = now(); m.progress = 0; m.playing = true;
    }
    audit("spotify", action, "write", "allowed");
  }
  function approve(a) {
    a.status = "executed"; a.decided_at = now(); a.result = { ok: true };
    audit(a.connector, a.tool, "write", "approved", a.args);
    const resolved = S.cards.filter((c) => c.from && a.args.to === c.from && c.status !== "done").map((c) => { c.status = "done"; return c.id; });
    return { status: "executed", resolved_cards: resolved };
  }
  // A background check that finds something new a few seconds later, like the real jobs do.
  function runJob(name) {
    S.jobs.unshift(job(name, now()));
    if ((name === "collect" || name === "process") && !S.collected) {
      S.collected = true;
      setTimeout(() => {
        S.cards.unshift(card(S.nextCard++, now(), 2, "**Paolo Ferri** says the tiles arrive **Monday** [mail]",
          "He needs someone at home between 8 and 10 to receive them.", "Monday morning is free in your calendar, but you usually run then.",
          ["Tell him 8 to 10 works", "Ask for the afternoon"], { people: ["Paolo Ferri"] }, "paolo@ferricostruzioni.example"));
        S.cards[0].status = "new";
        S.llm.unshift(llm("background", "proactive", now()));
        save(); announce("job:process");
      }, 2500);
    }
    if (name === "dream") return dream();
    return { new_cards: 0 };
  }
  function dream() {
    S.memory.memory += "- Tiles for the kitchen arrive on Monday; Paolo needs someone home from 8 to 10.\n";
    S.memory.dreams += `\n## ${stamp(now())}\nRead today's conversations. Kept what the builder needs on Monday.\nAdded 1 fact.\n`;
    S.jobs.unshift(job("dream", now()));
    S.llm.unshift(llm("background", "dream", now()));
    return { facts: 1 };
  }

  // ---- Chat: scripted answers, streamed like the server does -----------------------------------
  // context: the conversation so far, so "Tell him 8 to 10 works" under a card knows who "him" is.
  function script(text, images, context) {
    const q = text.toLowerCase(), all = `${context} ${text}`.toLowerCase();
    if (images?.length) return { reply: "It looks like a photo of a **receipt**. I can read totals and due dates on real photos; " +
      "in this demo I only pretend. Ask me to remember it and I will add it to your memory." };
    if (/summar/.test(q) && /marco|contract/.test(all)) return { tools: [["mail__get_message", "ok"]],
      reply: "Version 3 of the contract changes three things:\n\n- payment in **two instalments** instead of one\n" +
        "- the deadline moves to **March 31**\n- your comment on the penalty clause was accepted, the clause is gone\n\nMarco asks to sign by Friday." };
    if (/reply|rispondi|answer|tell (him|her)|ask (him|her|for)|another time/.test(q)) {
      const other = /afternoon|another time/.test(q);
      const target = /paolo|tile/.test(all)
        ? { to: "paolo@ferricostruzioni.example", name: "Paolo", subject: "Re: Tiles on Monday",
          body: other ? "Could the tiles come on Monday afternoon instead? I am out in the morning." : "8 to 10 on Monday works, I will be home." }
        : /marco|contract/.test(all) ? { to: "marco.riva@example.com", name: "Marco", subject: "Re: Contract draft v3", body: "Thanks Marco, I will read it and sign by Friday." }
          : { to: "giulia.neri@example.com", name: "Giulia", subject: "Re: Tomorrow's call",
            body: other ? "11:00 is hard for me, would 14:00 work?" : "11:00 works for me, see you then." };
      const a = action(now(), "mail", "send_message", `[mail] Send an email to ${target.to} with subject '${target.subject}'`,
        { to: target.to, subject: target.subject, body: target.body });
      return { tools: [["mail__send_message", "pending_confirmation", a]],
        reply: `I wrote the reply to ${target.name}. It is waiting for your approval below: nothing is sent until you approve it.` };
    }
    if (/mail|email|inbox|posta/.test(q)) return { tools: [["mail__search_messages", "ok"]],
      reply: "Three emails need you:\n\n- **Giulia Neri** asks to move tomorrow's call from 9:00 to 11:00, today if possible.\n" +
        "- **Marco Riva** sent the contract draft, to sign by Friday.\n- **Anna** confirmed dinner on Saturday at 20:30.\n\nThe rest are newsletters and a parcel notice." };
    if (/calendar|today|tomorrow|agenda|oggi|domani|schedule/.test(q)) return { tools: [["calendar__list_events", "ok"]],
      reply: "Tomorrow:\n\n- **9:00** call with Giulia (she asked to move it to 11:00)\n- **17:00** design review, one hour\n" +
        "- **17:30** dentist, which overlaps the review\n\nWant me to suggest a new time for the review?" };
    if (/remember|ricorda|note that/.test(q)) {
      const fact = text.replace(/^(please\s+)?(remember|ricorda)( that)?\s*/i, "").trim();
      S.memory.memory += `- ${fact.charAt(0).toUpperCase() + fact.slice(1)}\n`;
      return { tools: [["memory_save", "ok"]], reply: "Saved. You can read and edit it in Menu, Memory.", changed: "memory" };
    }
    if (/play|music|song|spotify|metti/.test(q)) {
      S.music.track = (S.music.track + 1) % TRACKS.length; S.music.playing = true; S.music.started = now();
      const tr = TRACKS[S.music.track];
      audit("spotify", "play", "write", "allowed", { what: tr.name });
      return { tools: [["spotify__search_music", "ok"], ["spotify__play", "ok"]],
        reply: `Playing **${tr.name}** by ${tr.artists} on the ${S.music.device}. Spotify can play without asking: you set it to Free in Menu, Apps.`, changed: "spotify" };
    }
    if (/search|web|news|cerca/.test(q)) return { tools: [["search__web_search", "ok"], ["fetch__fetch", "ok"]],
      reply: "I searched the web and read the two most relevant pages. In the real app the answer comes from them, with links; " +
        "this demo has no internet search behind it." };
    if (/who am i|about me|what do you know/.test(q)) return { tools: [["memory_search", "ok"]],
      reply: "You are **Alex**, a product designer in Bologna. You prefer short answers, you run on Tuesday and Thursday mornings, " +
        "and you are renovating the kitchen with Paolo Ferri." };
    return { reply: "This is the demo, so my answers are scripted. Try: *What is on my calendar tomorrow?*, *Anything important in my mail?*, " +
      "*Reply to Giulia that 11 works*, *Remember that I like jazz*, or *Play some music*." };
  }

  function chat(body) {
    const enc = new TextEncoder();
    const started = now();
    let conv = S.conversations.find((c) => c.id === body.conversation_id);
    if (!conv) {
      conv = { id: "c-" + id(), title: (body.message || "Photo").slice(0, 60), created_at: started, updated_at: started, channel: "pwa", messages: [] };
      S.conversations.unshift(conv);
    }
    conv.messages.push(msg("user", body.message, started));
    const plan = script(body.message || "", body.images, conv.messages.map((m) => m.content).join(" "));
    const answeredBy = body.force === "cloud" && S.settings.cloud.enabled ? "cloud" : "local";
    return new ReadableStream({
      async start(ctl) {
        const send = (ev) => ctl.enqueue(enc.encode(`data: ${JSON.stringify(ev)}\n\n`));
        send({ type: "start", conversation_id: conv.id });
        await wait(500);
        const actions = [];
        for (const [name, status, act] of plan.tools || []) {
          send({ type: "tool", name, status: "running" });
          await wait(700);
          const ev = { type: "tool", name, status };
          if (act) { S.actions.unshift(act); actions.push(act.id); ev.action_id = act.id; audit("mail", "send_message", "write", "pending", act.args); }
          else if (name.includes("__")) audit(name.split("__")[0], name.split("__")[1], "read", "allowed");
          send(ev);
        }
        for (const word of plan.reply.split(/(?<=\s)/)) { send({ type: "delta", text: word }); await wait(28); }
        conv.messages.push(msg("assistant", plan.reply, now(), { answered_by: answeredBy, actions }));
        conv.updated_at = now();
        S.llm.unshift(llm("chat", "chat", now(), answeredBy));
        send({ type: "done", conversation_id: conv.id, answered_by: answeredBy });
        save();
        if (actions.length) announce("actions");
        if (plan.changed) announce(plan.changed);
        announce("chat");
        ctl.close();
      },
    });
  }

  // ---- The API ------------------------------------------------------------------------------------
  const OPEN = new Set(["setup/status", "setup/checks", "setup/complete", "me", "login", "logout", "accounts", "cloud/check", "cloud/models"]);

  async function route(method, path, query, body) {
    shared ??= await realFetch(new URL("data.json", document.baseURI)).then((r) => r.json());
    if (!OPEN.has(path) && !path.startsWith("accounts/") && !S.signedIn) return fail(401, "Not signed in");
    const parts = path.split("/");
    const findAction = (aid) => S.actions.find((a) => a.id === aid);
    switch (`${method} ${parts[0]}`) {
      case "GET setup":
        if (parts[1] === "status") return json({ setup_done: S.configured, needs_setup_token: false, cloud_models: shared.cloud_models, default_language: "en" });
        return json({ services: services(), ram_mb: { MemTotal: 32768, MemAvailable: 24100 }, cloud_available: false,
          connectors: S.connectors, ntfy_topic: "fungo" });
      case "POST setup": {
        if (S.configured) return fail(403, "Setup is already done");
        if ((body.password || "").length < 8) return fail(400, "password must have at least 8 characters");
        Object.assign(S.settings, { language: body.language || "en" });
        if (body.proactive) Object.assign(S.settings.proactive, body.proactive);
        if (body.cloud) S.settings.cloud = { ...S.settings.cloud, ...body.cloud, enabled: !!body.cloud.api_key };
        if (body.profile_text?.trim()) S.memory.profile = "# Profile\n\n" + body.profile_text.trim() + "\n";
        if (body.instructions_text?.trim()) S.memory.instructions = "# Instructions\n\n" + body.instructions_text.trim() + "\n";
        for (const [n, m] of Object.entries(body.connector_modes || {})) { const c = S.connectors.find((x) => x.name === n); if (c) c.mode = m; }
        Object.assign(S, { configured: true, signedIn: true, password: body.password });
        return json({ ok: true });
      }
      case "GET me": return json({ signed_in: S.signedIn, setup_done: S.configured });
      case "POST login":
        await wait(300);
        if (body.password !== S.password) return fail(401, "Wrong password");
        S.signedIn = true; return json({ ok: true });
      case "POST logout": S.signedIn = false; return json({ ok: true });
      case "GET health": return json({ services: services(), ram_mb: { MemTotal: 32768, MemAvailable: 24100 }, cloud_available: !!S.settings.cloud.enabled });
      case "GET ntfy-info": return json({ server: "https://ntfy.your-machine.example.ts.net", topic: "fungo", user: "fungo", password: "demo-password" });
      case "GET cards": return json(S.cards.filter((c) => !["dismissed", "done"].includes(c.status)));
      case "POST cards": {
        const c = S.cards.find((x) => x.id === Number(parts[1]));
        if (!c) return fail(404, "No such card");
        if (parts[2] === "seen" && c.status === "new") c.status = "seen";
        if (parts[2] === "dismiss") c.status = "dismissed";
        if (parts[2] === "feedback") c.feedback = body.feedback;
        if (parts[2] === "ask") {
          const conv = { id: "c-" + id(), title: c.title.replace(/\*\*|\s*\[\w+\]/g, "").slice(0, 60), created_at: now(), updated_at: now(), channel: "pwa",
            messages: [msg("assistant", `${c.title.replace(/\s*\[\w+\]/g, "")}\n\n${c.body}${c.why ? `\n\nWhy: ${c.why}` : ""}`, now(), { card_id: c.id })] };
          S.conversations.unshift(conv);
          return json({ conversation_id: conv.id });
        }
        return json({ ok: true });
      }
      case "GET actions": {
        if (parts[1]) return findAction(parts[1]) ? json(findAction(parts[1])) : fail(404, "Unknown action");
        return json(query.get("status") ? S.actions.filter((a) => a.status === query.get("status")) : S.actions);
      }
      case "POST actions": {
        const a = findAction(parts[1]);
        if (!a) return fail(404, "Unknown action");
        if (a.status !== "pending") return json({ ok: false, error: "This action was already decided." });
        await wait(400);
        if (parts[2] === "approve") return json(approve(a));
        a.status = "denied"; a.decided_at = now(); audit(a.connector, a.tool, "write", "denied", a.args);
        return json({ status: "denied" });
      }
      case "GET audit": return json(S.audit);
      case "GET connectors": return json(S.connectors);
      case "PUT connectors": { const c = S.connectors.find((x) => x.name === parts[1]); if (c) c.mode = body.mode; return json(c || {}); }
      case "GET conversations": {
        if (!parts[1]) return json(S.conversations.map(({ messages, ...c }) => c));
        const c = S.conversations.find((x) => x.id === parts[1]);
        return json({ id: parts[1], messages: c ? c.messages : [] });
      }
      case "DELETE conversations": S.conversations = S.conversations.filter((c) => c.id !== parts[1]); return json({ ok: true });
      case "POST chat": return new Response(chat(body), { headers: { "content-type": "text/event-stream" } });
      case "POST transcribe": await wait(900); return json({ text: "What is on my calendar tomorrow?" });
      case "GET memory": return json({ text: S.memory[parts[1]] ?? "" });
      case "PUT memory":
        if (!["profile", "instructions", "memory"].includes(parts[1])) return fail(404, "this file cannot be edited");
        S.memory[parts[1]] = body.text; return json({ ok: true });
      case "POST memory": await wait(1800); return json(dream());
      case "GET memory-search": {
        const words = (query.get("q") || "").toLowerCase().split(/\s+/).filter((w) => w.length > 2);
        const lines = Object.entries(S.memory).flatMap(([k, text]) => text.split("\n").filter((l) => l.startsWith("- ") || (k === "profile" && l && !l.startsWith("#")))
          .map((l) => ({ chunk: l.replace(/^- /, ""), path: k.toUpperCase() + ".md" })));
        return json(lines.filter((l) => words.some((w) => l.chunk.toLowerCase().includes(w))).slice(0, 8));
      }
      case "GET jobs": return json(S.jobs);
      case "POST jobs": await wait(1200); return json({ result: runJob(parts[1]) });
      case "GET llm-log": return json(S.llm);
      case "GET settings": return json({ ...S.settings, cloud: { ...S.settings.cloud, api_key: S.settings.cloud.api_key ? "********" : "" } });
      case "PUT settings": {
        const { cloud, ...rest } = body;
        Object.assign(S.settings, rest);
        if (cloud) S.settings.cloud = { ...S.settings.cloud, ...cloud, api_key: cloud.api_key === "********" ? S.settings.cloud.api_key : cloud.api_key };
        return route("GET", "settings", query, null);
      }
      case "GET cloud": return json(shared.cloud_models);
      case "POST cloud": {
        await wait(600);
        const key = body.api_key === "********" ? S.settings.cloud.api_key : body.api_key;
        if (!key) return json({ ok: false, error: "Paste your OpenRouter API key." });
        if (!body.model) return json({ ok: false, error: "Choose a model." });
        return json({ ok: false, error: "This is the demo: it cannot check a real key, so nothing is saved." });
      }
      case "GET accounts": {
        const out = { demo: false, vault_ready: true, presets: shared.presets, mail: S.accounts.mail, calendar: S.accounts.calendar,
          spotify: { ...S.accounts.spotify, redirect_uri: "https://your-machine.example.ts.net/api/accounts/spotify/callback" } };
        return json(out);
      }
      case "PUT accounts": {
        await wait(1200);
        if (!(body.password || body.ics_url)) return fail(400, "Paste the app password.");
        S.accounts[parts[1]] = parts[1] === "mail" ? { connected: true, provider: body.provider, address: body.address }
          : { connected: true, provider: body.provider, kind: body.kind || (body.ics_url ? "ics" : "caldav"), user: body.user || "", can_create_events: !body.ics_url };
        return json(S.accounts[parts[1]]);
      }
      case "POST accounts":   // spotify/start: the real server sends the browser to Spotify and back
        if (!/^[0-9a-f]{32}$/.test((body.client_id || "").trim().toLowerCase())) return fail(400, "That is not a Client ID: it is 32 letters and digits, in your app's Settings on developer.spotify.com.");
        S.accounts.spotify = { connected: true, user: "Alex", client_id: body.client_id };
        return json({ url: "#/apps?spotify=connected" });
      case "DELETE accounts": S.accounts[parts[1]] = { connected: false }; return json({ connected: false });
      case "GET spotify": return json(nowPlaying());
      case "POST spotify": control(parts[1]); return json({ status: "ok", message: "" });
      default: return fail(404, "Not in the demo");
    }
  }
  const services = () => ({ sqush: true, embeddings: true, whisper: true, gatekeeper: true, ntfy: true });

  // Every change is announced, like the server's middleware does (events.py).
  const QUIET = ["chat", "transcribe", "login", "logout", "cloud"];
  window.fetch = async (input, init = {}) => {
    const url = new URL(typeof input === "string" ? input : input.url, document.baseURI);
    const at = url.pathname.lastIndexOf("/api/");
    if (url.origin !== location.origin || at < 0) return realFetch(input, init);
    const path = url.pathname.slice(at + 5).replace(/\/$/, "");
    const method = (init.method || "GET").toUpperCase();
    let body = null;
    if (typeof init.body === "string") { try { body = JSON.parse(init.body); } catch { body = null; } }
    await wait(80 + Math.random() * 120);
    const res = await route(method, path, url.searchParams, body || {});
    if (method !== "GET") {
      save();
      if (res.ok && !QUIET.includes(path.split("/")[0]) && !path.endsWith("/seen")) announce(path.split("/")[0]);
    }
    return res;
  };

  // No service worker in the demo: a cached copy would outlive the next version of the demo.
  if ("serviceWorker" in navigator) navigator.serviceWorker.register = () => Promise.resolve();

  // A strip above the app, in the page flow so it pushes the app down instead of covering it: what
  // this is, a way back to the docs, a reset.
  addEventListener("DOMContentLoaded", () => {
    const style = document.createElement("style");
    style.textContent = `.demo-strip{position:relative;z-index:1;display:flex;flex-wrap:wrap;gap:6px;align-items:center;justify-content:center;
      padding:calc(env(safe-area-inset-top) + 6px) 10px 6px;font:500 12.5px/1.2 Figtree,system-ui,sans-serif;background:#1d2022;color:#fff}
      .demo-strip p{margin:0 6px 0 0;opacity:.85}.demo-strip a,.demo-strip button{font:inherit;color:#fff;background:rgba(255,255,255,.14);border:0;
      border-radius:999px;padding:6px 11px;cursor:pointer;text-decoration:none}.demo-strip a:hover,.demo-strip button:hover{background:rgba(255,255,255,.26)}`;
    const bar = document.createElement("div");
    bar.className = "demo-strip"; bar.setAttribute("role", "note"); bar.setAttribute("aria-label", "About this demo");
    const text = document.createElement("p");
    text.textContent = `Demo with made up data, nothing leaves your browser. Password: ${DEMO_PASSWORD}, or the one you chose in First run.`;
    const btn = (label, title, fn) => { const b = document.createElement("button"); b.type = "button"; b.textContent = label; b.title = title; b.onclick = fn; return b; };
    const docs = document.createElement("a"); docs.href = "../"; docs.textContent = "Docs";
    bar.append(text, btn("First run", "Start again from the setup wizard", () => reset(true)), btn("Reset", "Back to the demo data", () => reset(false)), docs);
    document.head.append(style); document.body.prepend(bar);
  });
})();
