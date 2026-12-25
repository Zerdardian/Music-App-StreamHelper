// Stream helper – Stream Deck plugin.
// Runs inside the Stream Deck app. It talks to the Music Player app through the app's local control server
// (the plugin Stream helper answers there, see deck.py in Stream helper), and draws every key and touch strip itself.

const API = "http://127.0.0.1:8765/api/";
const PREFIX = "com.musicplayer.streamhelper.";
const POLL_MS = 1000;
const HERE_MS = 5 * 60 * 1000;    // tells Stream helper again which keys there are (it asks Twitch for what they need)
const HOLD_MS = 600;

const ACCENT = "#9b6bff", GREEN = "#1db954", GOLD = "#e0a030", BG = "#181a20", PANEL = "#22252d", FG = "#ffffff",
      MUTED = "#8a8f9c", DIM = "#555a66", RED = "#ff6b6b";
const ICON_FONT = '"Segoe Fluent Icons", "Segoe MDL2 Assets"';
const TEXT_FONT = '"Segoe UI", system-ui, sans-serif';
const G = {
  command: "\uE945", shield: "\uEA18", pause: "\uF8AE", skipread: "\uE8BD", ads: "\uE916", marker: "\uE7C1",
  reward: "\uF133", timer: "\uE72C", replay: "\uEA8F", chatobs: "\uE8F2", break: "\uEC32", soon: "\uE93E", credits: "\uE714", requests: "\uE8D6",
  volume: "\uE995", mute: "\uE74F", check: "\uE73E", screenshot: "\uE722", vcam: "\uE8B8", ready: "\uE73E", nextclip: "\uE893",
};
const KINDS = { follow: "Follow", sub: "Sub", gift: "Gift", bits: "Bits", raid: "Raid", reward: "Reward", sound: "Sound",
                command: "Command", hype: "Hype train", goal: "Goal", first: "First message" };

let ws = null;
const actions = new Map();  // context -> { kind, settings, controller, image, feedback, ... }
let state = null;           // the whole state of the app; null while it can't be reached
let pollTimer = null, polling = false;
const lists = { data: null, loading: false, chat_n: -1, event: -1, at: 0 };  // what read/streamhelper gave
let hereSent = "", hereAt = 0;
let pressed = { context: "", at: 0 };          // the last key pressed (it shows what went wrong, for a moment)

const sh = () => (state && state.plugins && state.plugins.streamhelper) || null;

// ------------------------------------------------------------ Stream Deck
function send(event, context, payload) {
  if (!ws || ws.readyState !== WebSocket.OPEN) return;
  const msg = { event };
  if (context) msg.context = context;
  if (payload !== undefined) msg.payload = payload;
  ws.send(JSON.stringify(msg));
}

function log(message) { send("logMessage", null, { message: "[Stream helper] " + message }); }

// Called by the Stream Deck app when it loads the plugin.
function connectElgatoStreamDeckSocket(port, pluginUUID, registerEvent) {
  ws = new WebSocket("ws://127.0.0.1:" + port);
  ws.onopen = () => ws.send(JSON.stringify({ event: registerEvent, uuid: pluginUUID }));
  ws.onmessage = (e) => {
    try { onMessage(JSON.parse(e.data)); } catch (err) { log("error: " + err); }
  };
}

function onMessage({ event, action, context, payload }) {
  const a = actions.get(context);
  switch (event) {
    case "willAppear":
      actions.set(context, {
        kind: action.slice(PREFIX.length), settings: (payload && payload.settings) || {},
        controller: payload && payload.controller, image: null, feedback: null,
        index: 0, queued: 0, busy: false, hold: null, held: false, browse: 0,
      });
      render(context);
      updatePolling();
      tellHere(true);
      break;
    case "willDisappear":
      if (a) clearTimeout(a.hold);
      actions.delete(context);
      updatePolling();
      break;
    case "didReceiveSettings":
      if (a) {
        a.settings = payload.settings || {};
        a.image = a.feedback = null;
        render(context);
        tellHere(true);
      }
      break;
    case "keyDown": if (a) keyDown(context, a); break;
    case "keyUp": if (a) keyUp(context, a); break;
    case "dialRotate": if (a) dialRotate(context, a, payload.ticks); break;
    case "dialDown": if (a) dialPress(context, a); break;
    case "touchTap": if (a) touchTap(context, a, payload.hold); break;
  }
}

// ------------------------------------------------------------ the app
async function api(command, params, method = "POST") {
  const query = params ? "?" + new URLSearchParams(params) : "";
  const abort = new AbortController();
  const timer = setTimeout(() => abort.abort(), 3000);
  try {
    const r = await fetch(API + command + query, { method, signal: abort.signal, cache: "no-store" });
    const data = await r.json();
    return { ok: r.ok && data.ok !== false, data };
  } catch (err) {
    return { ok: false, offline: true };
  } finally {
    clearTimeout(timer);
  }
}

// A command of the app itself (break, starting-soon) or of Stream helper (plugin/streamhelper).
async function run(context, command, params) {
  pressed = { context, at: Date.now() };
  const r = await api(command, params);
  if (r.ok) {
    applyState(r.data.state);
  } else {
    send("showAlert", context);
    if (r.offline) applyState(null);
    else if (r.data && r.data.error) log(command + ": " + r.data.error);
  }
  return r;
}

const helper = (context, params) => run(context, "plugin/streamhelper", params);

async function poll() {
  if (polling) return;
  polling = true;
  try {
    const r = await api("state", null, "GET");
    applyState(r.ok ? r.data.state : null);
  } finally {
    polling = false;
  }
}

function updatePolling() {
  if (actions.size && !pollTimer) {
    pollTimer = setInterval(poll, POLL_MS);
    poll();
  } else if (!actions.size && pollTimer) {
    clearInterval(pollTimer);
    pollTimer = null;
  }
}

function applyState(s) {
  const was = !!sh();
  state = s || null;
  const now = sh();
  if (now && !was) { hereSent = ""; tellHere(false); }
  if (now) loadLists(false);
  for (const context of actions.keys()) render(context);
}

// Which keys are there: Stream helper asks Twitch for the permissions they need (ads, markers).
function tellHere(soon) {
  const kinds = new Set();
  for (const a of actions.values()) {
    kinds.add(a.kind === "ads" && a.settings.how === "run" ? "ads:run" : a.kind);
  }
  const list = [...kinds].sort().join(",");
  if (!list || !sh() || (list === hereSent && Date.now() - hereAt < HERE_MS)) return;
  hereSent = list;
  hereAt = Date.now();
  setTimeout(() => api("plugin/streamhelper", { do: "here", kinds: list }), soon ? 300 : 0);
}
setInterval(() => tellHere(false), 60 * 1000);

// The lists of the dials, again when something new came in.
async function loadLists(force) {
  const now = sh();
  const dials = [...actions.values()].some((a) => a.kind === "chatdial" || a.kind === "eventsdial");
  if (!now || !dials || lists.loading) return;
  const event = now.event ? now.event.id : 0;
  if (!force && lists.data && lists.chat_n === now.chat_n && lists.event === event) return;
  if (!force && Date.now() - lists.at < 700) return;
  lists.loading = true;
  try {
    const r = await api("read/streamhelper", null, "GET");
    if (r.ok) {
      lists.data = r.data;
      lists.chat_n = now.chat_n;
      lists.event = event;
      lists.at = Date.now();
    }
  } finally {
    lists.loading = false;
  }
  for (const [context, a] of actions) if (a.kind.endsWith("dial")) render(context);
}

// ------------------------------------------------------------ keys
function keyDown(context, a) {
  const s = a.settings;
  a.held = false;
  switch (a.kind) {
    case "command":
      if (!s.name) return send("showAlert", context);
      return helper(context, { do: "command", name: s.name, text: s.text || "" });
    case "shield": return helper(context, { do: "shield" });
    case "pause": return helper(context, { do: "pause" });
    case "skipread":         // hold: stop all reading
      a.hold = setTimeout(() => { a.held = true; helper(context, { do: "stopread" }); }, HOLD_MS);
      return;
    case "ads":
      return helper(context, s.how === "run" ? { do: "ad", how: "run", seconds: s.seconds || 30 } : { do: "ad", how: "snooze" });
    case "marker": return helper(context, { do: "marker", text: s.text || "" });
    case "reward":
      if (!s.id) return send("showAlert", context);
      return helper(context, { do: "reward", id: s.id });
    case "timer":
      if (!s.id) return send("showAlert", context);
      return helper(context, { do: "timer", id: s.id });
    case "replay": return helper(context, { do: "replay", kind: s.kind || "any" });
    case "chatobs": return helper(context, { do: "chatobs" });
    case "credits": return helper(context, { do: "credits" });
    case "screenshot": return helper(context, { do: "screenshot" });
    case "vcam": return helper(context, { do: "vcam" });
    case "ready": return helper(context, { do: "ready" });
    case "nextclip": return helper(context, { do: "nextclip" });
    case "requests": return helper(context, { do: "requests" });
    case "break": {
      const minutes = s.minutes || "last";
      const on = !(state && state.break != null);
      return run(context, "break", on && minutes !== "last" ? { on: 1, minutes } : { on: on ? 1 : 0 });
    }
    case "soon": {
      const minutes = s.minutes || "last";
      const on = !(state && state.starting_soon != null);
      return run(context, "starting-soon", on && minutes !== "last" ? { on: 1, minutes } : { on: on ? 1 : 0 });
    }
  }
}

function keyUp(context, a) {
  if (a.kind === "skipread") {
    clearTimeout(a.hold);
    if (!a.held) helper(context, { do: "skipread" });
  }
  a.hold = null;
}

// ------------------------------------------------------------ dials
function dialItems(a) {
  const data = lists.data;
  if (!data) return [];
  return a.kind === "chatdial" ? data.chat : data.events.filter((e) => !["command", "reward", "sound"].includes(e.kind));
}

function dialRotate(context, a, ticks) {
  if (a.kind === "readdial") {
    const step = Math.max(1, Math.min(20, Number(a.settings.step) || 5));
    a.queued += ticks * step;
    render(context);
    sendVolume(context, a);
    return;
  }
  const items = dialItems(a);
  if (!items.length) return;
  a.index = Math.max(0, Math.min(items.length - 1, a.index + ticks));
  a.browse = Date.now();
  render(context);
}

// Turning fires many events: send them as one change.
async function sendVolume(context, a) {
  if (a.busy) return;
  a.busy = true;
  try {
    while (a.queued) {
      const change = a.queued;
      a.queued = 0;
      const r = await api("plugin/streamhelper", { do: "readvolume", change });
      if (r.ok) applyState(r.data.state);
    }
  } finally {
    a.busy = false;
    render(context);
  }
}

function chosen(a) {
  const items = dialItems(a);
  return items[Math.min(a.index, items.length - 1)] || null;
}

function dialPress(context, a) {
  const it = chosen(a), now = sh();
  if (a.kind === "readdial") return helper(context, { do: "skipread" });
  if (!it) return send("showAlert", context);
  if (a.kind === "chatdial") {
    return now && now.one === it.n ? helper(context, { do: "unhighlight" }) : helper(context, { do: "highlight", n: it.n });
  }
  return helper(context, { do: "replay", id: it.id });
}

function touchTap(context, a, hold) {
  if (a.kind === "readdial") return helper(context, { do: hold ? "stopread" : "skipread" });
  if (a.kind === "chatdial") return hold ? helper(context, { do: "unhighlight" }) : dialPress(context, a);
  const it = chosen(a);
  if (!it) return send("showAlert", context);
  helper(context, { do: "thank", id: it.id, text: a.settings.thanks || "Thank you {user}!" });
}

// Back to the newest after a while without turning.
setInterval(() => {
  for (const [context, a] of actions) {
    if ((a.kind === "chatdial" || a.kind === "eventsdial") && a.index && Date.now() - a.browse > 20000) {
      a.index = 0;
      render(context);
    }
  }
}, 2000);

// ------------------------------------------------------------ drawing
function render(context) {
  const a = actions.get(context);
  if (!a) return;
  const draw = DRAW[a.kind];
  if (draw) draw(context, a);
}

function setImage(context, a, url) {
  if (a.image === url) return;
  a.image = url;
  send("setImage", context, { image: url, target: 0 });
}

function setFeedback(context, a, payload) {
  const key = JSON.stringify(payload);
  if (a.feedback === key) return;
  a.feedback = key;
  send("setFeedback", context, payload);
}

function canvas(w, h = w) {
  const c = document.createElement("canvas");
  c.width = w;
  c.height = h;
  const g = c.getContext("2d");
  g.textAlign = "center";
  g.textBaseline = "middle";
  return [c, g];
}

function ellipsize(g, text, maxWidth) {
  text = String(text);
  if (g.measureText(text).width <= maxWidth) return text;
  while (text.length > 1 && g.measureText(text + "…").width > maxWidth) text = text.slice(0, -1);
  return text.trimEnd() + "…";
}

function wrap(g, text, maxWidth, maxLines) {
  const lines = [];
  let line = "";
  for (const word of String(text).split(/\s+/).filter(Boolean)) {
    const tryLine = line ? line + " " + word : word;
    if (!line || g.measureText(tryLine).width <= maxWidth) line = tryLine;
    else { lines.push(line); line = word; }
  }
  if (line) lines.push(line);
  if (lines.length > maxLines) lines.splice(maxLines - 1, lines.length, lines.slice(maxLines - 1).join(" "));
  return lines.map((l) => ellipsize(g, l, maxWidth));
}

function fmtTime(seconds) {
  seconds = Math.max(0, Math.floor(seconds || 0));
  const m = Math.floor(seconds / 60), s = seconds % 60;
  return m >= 60 ? `${Math.floor(m / 60)}:${String(m % 60).padStart(2, "0")}:${String(s).padStart(2, "0")}`
                 : `${m}:${String(s).padStart(2, "0")}`;
}

// A key: one big icon, a label underneath, and a ring in a colour if wanted.
function drawKey(ctx, { glyph, color = FG, label, labelColor = MUTED, ring, needsHelper = true }) {
  const [c, g] = canvas(144);
  g.fillStyle = BG;
  g.fillRect(0, 0, 144, 144);
  if (!state) { color = DIM; label = "Player closed"; labelColor = MUTED; ring = null; }
  else if (needsHelper && !sh()) { color = DIM; label = "Plugin is off"; labelColor = MUTED; ring = null; }
  else if (sh() && sh().told && pressed.context === ctx && Date.now() - pressed.at < 6000) {
    label = sh().told; labelColor = RED;
  }
  if (ring) {
    g.strokeStyle = ring;
    g.lineWidth = 8;
    g.strokeRect(4, 4, 136, 136);
  }
  g.fillStyle = color;
  g.font = `${label ? 60 : 70}px ${ICON_FONT}`;
  const y = label ? 56 : 72;
  g.fillText(glyph, 72, y);
  if (label) {
    const lines = String(label).split("\n");
    for (const size of [21, 19, 17]) {
      g.font = `600 ${size}px ${TEXT_FONT}`;
      if (lines.every((l) => g.measureText(l).width <= 132)) break;
    }
    g.fillStyle = labelColor;
    if (lines.length > 1) {
      g.fillText(ellipsize(g, lines[0], 132), 72, 108);
      g.fillText(ellipsize(g, lines[1], 132), 72, 129);
    } else {
      g.fillText(ellipsize(g, label, 132), 72, 118);
    }
  }
  return c.toDataURL("image/png");
}

const key = (ctx, a, look) => setImage(ctx, a, drawKey(ctx, look));
const short = (text, n = 14) => (text.length > n ? text.slice(0, n - 1) + "…" : text);

const DRAW = {
  command: (ctx, a) => key(ctx, a, { glyph: G.command, color: a.settings.name ? FG : DIM,
                                     label: a.settings.name ? (a.settings.label || a.settings.name) : "Choose one",
                                     labelColor: a.settings.name ? MUTED : RED }),

  shield: (ctx, a) => {
    const now = sh();
    if (now && !now.can_shield) return key(ctx, a, { glyph: G.shield, color: DIM, label: "Allow it first" });
    const on = now && now.shield;
    key(ctx, a, { glyph: G.shield, color: on ? RED : FG, label: on ? "Chat is closed" : "Shield", labelColor: on ? RED : MUTED });
  },

  pause: (ctx, a) => {
    const on = sh() && sh().paused;
    key(ctx, a, { glyph: G.pause, color: on ? RED : FG, label: on ? "All paused" : "Pause all", labelColor: on ? RED : MUTED });
  },

  skipread: (ctx, a) => {
    const reading = sh() && sh().reading, on = reading && reading.on;
    const label = on ? (reading.waiting ? `Skip · ${reading.waiting} wait` : short(`Skip ${reading.user || ""}`.trim(), 16)) : "Skip reading";
    key(ctx, a, { glyph: G.skipread, color: on ? ACCENT : FG, label, labelColor: on ? FG : MUTED });
  },

  ads: (ctx, a) => {
    const now = sh(), run = a.settings.how === "run";
    let label = run ? `Run ad · ${a.settings.seconds || 30} s` : "Snooze ad", color = FG, labelColor = MUTED;
    if (now) {
      if (now.ad_problem) { label = "Allow it first"; color = DIM; }
      else if (!now.live) { label = run ? label : "When live"; color = DIM; }
      else if (now.ad != null) {
        label = `Ad in ${fmtTime(now.ad)}`;
        color = labelColor = now.ad < 120 ? RED : GOLD;
        if (!run && now.snoozes != null) label += `\n${now.snoozes} snooze${now.snoozes === 1 ? "" : "s"}`;
      }
    }
    key(ctx, a, { glyph: G.ads, color, label, labelColor });
  },

  marker: (ctx, a) => {
    const now = sh(), marked = now && now.marked;
    if (marked && Date.now() / 1000 - marked[0] < 10) {
      return key(ctx, a, { glyph: G.marker, color: GREEN, label: `Marked\n${fmtTime(marked[1])}`, labelColor: GREEN });
    }
    key(ctx, a, { glyph: G.marker, color: now && !now.live ? DIM : FG, label: now && !now.live ? "When live" : "Marker" });
  },

  reward: (ctx, a) => {
    const id = a.settings.id, one = sh() && id ? sh().rewards[id] : null;
    if (!id) return key(ctx, a, { glyph: G.reward, color: DIM, label: "Choose one", labelColor: RED });
    if (sh() && !one) return key(ctx, a, { glyph: G.reward, color: DIM, label: "It's gone", labelColor: RED });
    const on = one && one[0], name = one ? one[1] : a.settings.name || "Reward";
    key(ctx, a, { glyph: G.reward, color: on ? FG : DIM, label: on ? name : `${name}\noff`, labelColor: on ? MUTED : DIM,
                  ring: on ? (one[2] ? ACCENT : GREEN) : null });
  },

  timer: (ctx, a) => {
    const id = a.settings.id, one = sh() && id ? sh().timers[id] : null;
    if (!id) return key(ctx, a, { glyph: G.timer, color: DIM, label: "Choose one", labelColor: RED });
    if (sh() && !one) return key(ctx, a, { glyph: G.timer, color: DIM, label: "It's gone", labelColor: RED });
    const on = one && one[0], name = one ? one[1] : a.settings.name || "Timer";
    key(ctx, a, { glyph: G.timer, color: on ? FG : DIM, label: `${name}\n${on ? one[2] : "off"}`, labelColor: on ? MUTED : DIM });
  },

  replay: (ctx, a) => {
    const kind = a.settings.kind || "any", last = sh() && sh().event;
    const label = kind === "any" ? (last ? `${KINDS[last.kind] || last.kind} · ${last.user}` : "Last alert") : `Last ${(KINDS[kind] || kind).toLowerCase()}`;
    key(ctx, a, { glyph: G.replay, color: ACCENT, label, labelColor: FG });
  },

  credits: (ctx, a) => {
    const now = sh(), off = now && now.credits === false;
    key(ctx, a, { glyph: G.credits, color: off ? DIM : FG, label: off ? "OBS overlay off" : "Credits" });
  },

  screenshot: (ctx, a) => {
    const now = sh(), shots = now && now.shots;
    key(ctx, a, { glyph: G.screenshot, color: now && now.vcam === null ? DIM : FG,
                  label: now && now.vcam === null ? "No OBS" : shots ? `Screenshot · ${shots}` : "Screenshot" });
  },

  vcam: (ctx, a) => {
    const now = sh(), on = now && now.vcam;
    if (now && now.vcam == null) return key(ctx, a, { glyph: G.vcam, color: DIM, label: "No OBS" });
    key(ctx, a, { glyph: G.vcam, color: on ? GREEN : FG, ring: on ? GREEN : null, label: on ? "Virtual cam on" : "Virtual cam off",
                  labelColor: on ? GREEN : MUTED });
  },

  ready: (ctx, a) => {
    const now = sh(), r = now && now.ready;
    if (!r) return key(ctx, a, { glyph: G.ready, color: DIM, label: "Ready?" });
    const color = { ok: GREEN, look: GOLD, bad: RED }[r[0]] || DIM;
    key(ctx, a, { glyph: r[0] === "bad" ? "\uE711" : r[0] === "look" ? "\uE7BA" : G.ready, color, ring: r[0] === "wait" ? null : color,
                  label: r[1], labelColor: r[0] === "ok" ? GREEN : r[0] === "wait" ? MUTED : color });
  },

  nextclip: (ctx, a) => {
    const now = sh(), clip = now && now.clip;
    key(ctx, a, { glyph: G.nextclip, color: clip ? FG : DIM, label: clip ? clip : "No clip" });
  },

  requests: (ctx, a) => {
    const now = sh(), open = now && now.requests;
    if (now && now.requests === null) return key(ctx, a, { glyph: G.requests, color: DIM, label: "Twitch off" });
    key(ctx, a, { glyph: G.requests, color: !now ? DIM : open ? GREEN : RED,
                  label: !now ? "Song requests" : open ? "Requests open" : "Requests paused", labelColor: open ? FG : MUTED });
  },

  chatobs: (ctx, a) => {
    const now = sh(), shown = now && now.chat_shown, why = now && now.chat_why;
    key(ctx, a, { glyph: G.chatobs, color: shown ? (why ? GOLD : ACCENT) : FG,
                  label: !now ? "Chat on stream" : !shown ? "Chat hidden" : why ? "Hidden for now" : "Chat on stream",
                  labelColor: shown && !why ? FG : MUTED });
  },

  break: (ctx, a) => {
    const on = state && state.break != null;
    const minutes = a.settings.minutes && a.settings.minutes !== "last" ? a.settings.minutes : (state && state.break_minutes) || 5;
    key(ctx, a, { glyph: G.break, color: on ? ACCENT : FG, label: on ? fmtTime(state.break) : `Break · ${minutes} min`,
                  labelColor: on ? ACCENT : MUTED, needsHelper: false });
  },

  soon: (ctx, a) => {
    const on = state && state.starting_soon != null;
    const minutes = a.settings.minutes && a.settings.minutes !== "last" ? `${a.settings.minutes} min` : "Starting soon";
    key(ctx, a, { glyph: G.soon, color: on ? ACCENT : FG, label: on ? fmtTime(state.starting_soon) : minutes,
                  labelColor: on ? ACCENT : MUTED, needsHelper: false });
  },

  chatdial: (ctx, a) => strip(ctx, a, (g) => {
    const items = dialItems(a), it = chosen(a), now = sh();
    if (!it) return message(g, G.chatobs, "Chat", lists.data ? "Nothing said yet" : "…");
    const onStream = now && now.one === it.n;
    g.textAlign = "left";
    g.font = `700 15px ${TEXT_FONT}`;
    g.fillStyle = readable(it.color);
    g.fillText(ellipsize(g, it.user, 186), 8, 14);
    g.font = `14px ${TEXT_FONT}`;
    g.fillStyle = FG;
    wrap(g, it.text, 186, 3).forEach((line, i) => g.fillText(line, 8, 34 + i * 17));
    footer(g, `${a.index + 1} of ${items.length}`, onStream ? "on stream" : "press: on stream", onStream ? ACCENT : MUTED);
  }),

  eventsdial: (ctx, a) => strip(ctx, a, (g) => {
    const items = dialItems(a), it = chosen(a);
    if (!it) return message(g, G.replay, "Events", lists.data ? "Nothing yet" : "…");
    g.textAlign = "left";
    g.font = `700 15px ${TEXT_FONT}`;
    g.fillStyle = ACCENT;
    g.fillText(ellipsize(g, KINDS[it.kind] || it.kind, 186), 8, 14);
    g.font = `14px ${TEXT_FONT}`;
    g.fillStyle = FG;
    wrap(g, `${it.user}: ${it.short}`, 186, 2).forEach((line, i) => g.fillText(line, 8, 34 + i * 17));
    g.fillStyle = MUTED;
    g.font = `12px ${TEXT_FONT}`;
    g.fillText(ago(it.at), 8, 70);
    footer(g, `${a.index + 1} of ${items.length}`, "press: again", MUTED);
  }),

  readdial: (ctx, a) => strip(ctx, a, (g) => {
    const reading = sh() && sh().reading;
    const volume = reading ? Math.max(0, Math.min(100, reading.volume + a.queued)) : 0;
    g.textAlign = "left";
    g.font = `700 15px ${TEXT_FONT}`;
    g.fillStyle = reading && reading.on ? ACCENT : FG;
    g.fillText(reading && reading.on ? "Reading aloud" : "Read aloud", 8, 14);
    g.font = `14px ${TEXT_FONT}`;
    g.fillStyle = reading && reading.on ? FG : MUTED;
    g.fillText(ellipsize(g, reading && reading.on ? reading.user : "Nothing is read now", 186), 8, 36);
    g.fillStyle = "rgba(255,255,255,0.18)";
    g.fillRect(8, 56, 184, 6);
    g.fillStyle = ACCENT;
    g.fillRect(8, 56, Math.round(184 * volume / 100), 6);
    footer(g, `Volume ${volume}%`, reading && reading.waiting ? `${reading.waiting} waiting` : "", MUTED);
  }),
};

function strip(ctx, a, draw) {
  const [c, g] = canvas(200, 100);
  g.fillStyle = BG;
  g.fillRect(0, 0, 200, 100);
  if (!state) message(g, G.chatobs, "Stream helper", "Player closed");
  else if (!sh()) message(g, G.chatobs, "Stream helper", "Plugin is off");
  else draw(g);
  setFeedback(ctx, a, { canvas: c.toDataURL("image/png") });
}

function message(g, glyph, title, text) {
  g.textAlign = "left";
  g.fillStyle = DIM;
  g.font = `34px ${ICON_FONT}`;
  g.fillText(glyph, 10, 50);
  g.fillStyle = FG;
  g.font = `600 16px ${TEXT_FONT}`;
  g.fillText(title, 56, 40);
  g.fillStyle = MUTED;
  g.font = `14px ${TEXT_FONT}`;
  g.fillText(text, 56, 62);
}

function footer(g, left, right, color) {
  g.font = `12px ${TEXT_FONT}`;
  g.textAlign = "left";
  g.fillStyle = MUTED;
  g.fillText(left, 8, 90);
  g.textAlign = "right";
  g.fillStyle = color;
  g.fillText(right, 192, 90);
  g.textAlign = "left";
}

function ago(at) {
  const s = Math.max(0, Date.now() / 1000 - at);
  return s < 60 ? "just now" : s < 3600 ? `${Math.round(s / 60)} min ago` : `${Math.round(s / 3600)} h ago`;
}

// Names in dark colours are hard to read on black.
function readable(color) {
  const m = /^#?([0-9a-f]{6})$/i.exec(color || "");
  if (!m) return "#c9a0ff";
  const n = parseInt(m[1], 16), r = n >> 16, gr = (n >> 8) & 255, b = n & 255;
  return 0.299 * r + 0.587 * gr + 0.114 * b < 90 ? "#c9a0ff" : "#" + m[1];
}

// Redraw what counts down (ads, break) and the "told" texts going away.
setInterval(() => { for (const context of actions.keys()) render(context); }, 1000);

if (document.fonts && document.fonts.load) {
  document.fonts.load(`40px ${ICON_FONT}`, G.command).then(() => {
    for (const a of actions.values()) a.image = a.feedback = null;
    for (const context of actions.keys()) render(context);
  }).catch(() => {});
}
