// Settings panel shown in the Stream Deck app when one of the plugin's keys or dials is selected.

const API = "http://127.0.0.1:8765/api/";
let ws = null, uuid = null, kind = "", settings = {};
let data = null;  // what Stream helper gave (read/streamhelper); null until loaded

const HELP = {
  command: "Runs one of your commands, as if you typed it in chat. Text after it: such as a name for !so.",
  shield: "Turns Twitch's Shield Mode on, which closes your chat the way you set it up on Twitch. Press again to turn it off. Red while on.",
  pause: "Pauses Stream helper's commands, timers and rewards, and starts them again. Red means paused.",
  skipread: "Skips the message that's read aloud now. Hold the key: stop all reading. It shows how many wait.",
  ads: "Shows when your next ad comes, while you're live. Snooze: 5 minutes later (Twitch gives a few). Run: an ad now. " +
       "Twitch may ask you to log in again the first time, in the player.",
  marker: "A marker in the recording of your stream (only while you're live), to find the moment later on Twitch. " +
          "The text is what the marker says.",
  reward: "Turns the reward on or off on Twitch. A ring around it while it's on.",
  timer: "Turns the timer on or off. The key shows when it's sent next.",
  replay: "Plays an alert again in OBS: the last one, or the last of one kind.",
  chatobs: "Shows or hides your chat on stream (the source in OBS). Gold: it's on, but hidden for now (such as during a break).",
  break: "Press to start a break, press again when you're back. The text and the music are the ones you chose last in the app.",
  soon: "Press to start “Starting soon” with the music and settings you chose last in the app, press again to end it.",
  requests: "Pauses song requests (!sr) and opens them again, as !requests off and on. Green: open; red: paused. " +
            "What's in Up next already still plays.",
  credits: "Rolls the credits in OBS: the songs of this stream, and who followed, subbed, raided and gave Bits. " +
           "Choose what's in them on the page Credits of Stream helper.",
  screenshot: "Takes a screenshot of the scene that's on in OBS. It's kept in Stream helper › Alerts › Screenshots, " +
              "and the key counts those of this stream.",
  vcam: "Turns the virtual camera of OBS on or off. Green while it's on, also when you turn it on in OBS itself.",
  nextclip: "During a break or Starting soon, with clips of your channel on (Stream helper › Alerts › Clips): skips to the next clip. " +
            "Shows the title of the clip that plays.",
  ready: "Checks if everything is ready to go live: OBS and its sources, Twitch, the title and game, the sound, the microphone and more. " +
         "Green: ready; yellow: something to look at; red: a problem. Press it to open the check. Choose what it checks in Stream helper › Settings › General.",
  chatdial: "Turn through the latest chat messages. Press or tap: show it on stream (press again to take it off). Hold the screen: take it off.",
  eventsdial: "Turn through follows, subs, Bits and raids. Press: play its alert again. Tap the screen: thank them in chat.",
  readdial: "Turn: the volume of what's read aloud. Press or tap: skip it. Hold the screen: stop all reading.",
};

const MINUTES = (list) => list.map((n) => [String(n), `${n} minutes`]);
const FIELDS = {
  command: [
    { key: "name", label: "Command", lists: "commands", pick: "Choose a command…" },
    { key: "text", label: "Text after it", text: "(nothing)" },
    { key: "label", label: "On the key", text: "its name" },
  ],
  ads: [
    { key: "how", label: "Press", def: "snooze", options: [["snooze", "Snooze the next ad"], ["run", "Run an ad now"]] },
    { key: "seconds", label: "Run for", def: "30", only: (s) => s.how === "run",
      options: [["30", "30 seconds"], ["60", "1 minute"], ["90", "1 minute 30"], ["120", "2 minutes"], ["150", "2 minutes 30"], ["180", "3 minutes"]] },
  ],
  marker: [{ key: "text", label: "Text", text: "(none)" }],
  reward: [{ key: "id", label: "Reward", lists: "rewards", pick: "Choose a reward…" }],
  timer: [{ key: "id", label: "Timer", lists: "timers", pick: "Choose a timer…" }],
  replay: [{ key: "kind", label: "Which", def: "any", lists: "kinds", options: [["any", "The last alert, of any kind"]] }],
  break: [{ key: "minutes", label: "How long", def: "last", options: [["last", "As chosen in the app"], ...MINUTES([3, 5, 10, 15, 20, 30])] }],
  soon: [{ key: "minutes", label: "Starts in", def: "last", options: [["last", "As chosen in the app"], ...MINUTES([5, 10, 15, 20, 30, 45, 60])] }],
  eventsdial: [{ key: "thanks", label: "Thanks", text: "Thank you {user}!" }],
  readdial: [{ key: "step", label: "Step (%)", def: 5, number: [1, 20] }],
};
const KINDS = { follow: "Follows", sub: "Subs", gift: "Gifts", bits: "Bits", raid: "Raids", hype: "Hype trains", goal: "Goals",
                first: "First messages" };

// Called by the Stream Deck app when it opens this panel.
function connectElgatoStreamDeckSocket(port, inUUID, registerEvent, info, actionInfo) {
  uuid = inUUID;
  const action = JSON.parse(actionInfo);
  kind = action.action.split(".").pop();
  settings = (action.payload && action.payload.settings) || {};
  ws = new WebSocket("ws://127.0.0.1:" + port);
  ws.onopen = () => ws.send(JSON.stringify({ event: registerEvent, uuid }));
  ws.onmessage = (e) => {
    const msg = JSON.parse(e.data);
    if (msg.event === "didReceiveSettings") {
      settings = msg.payload.settings || {};
      build();
    }
  };
  document.getElementById("help").textContent = HELP[kind] || "";
  build();
  refresh();
}

function save() {
  if (ws && ws.readyState === WebSocket.OPEN) ws.send(JSON.stringify({ event: "setSettings", context: uuid, payload: settings }));
}

function listOf(name) {
  if (!data) return [];
  if (name === "commands") return data.commands.map((c) => [c, c]);
  if (name === "rewards") return data.rewards.map((r) => [r.id, `${r.name} (${r.price} ${r.bits ? "Bits" : "points"})`]);
  if (name === "timers") return data.timers.map((t) => [t.id, t.name]);
  if (name === "kinds") {
    const kinds = [...new Set(["follow", "sub", "bits", "raid", ...data.kinds])].filter((k) => !["command", "reward", "sound"].includes(k));
    return kinds.map((k) => [k, `The last of: ${KINDS[k] || k}`]);
  }
  return [];
}

function build() {
  const box = document.getElementById("fields");
  box.textContent = "";
  for (const f of FIELDS[kind] || []) {
    if (f.only && !f.only(settings)) continue;
    const row = document.createElement("div");
    row.className = "item";
    const label = document.createElement("div");
    label.className = "label";
    label.textContent = f.label;
    const field = document.createElement("div");
    field.className = "field";
    row.append(label, field);
    const value = settings[f.key] ?? f.def ?? "";

    if (f.number || f.text) {
      const input = document.createElement("input");
      input.type = f.number ? "number" : "text";
      if (f.number) [input.min, input.max] = f.number;
      else input.placeholder = f.text;
      input.value = value;
      input.onchange = () => {
        if (f.number) {
          const n = Math.max(f.number[0], Math.min(f.number[1], Math.round(Number(input.value) || f.def)));
          input.value = n;
          settings[f.key] = n;
        } else {
          settings[f.key] = input.value.trim();
        }
        save();
      };
      field.append(input);
    } else {
      const select = document.createElement("select");
      const add = (val, text) => {
        const o = document.createElement("option");
        o.value = val;
        o.textContent = text;
        select.append(o);
      };
      if (f.pick) add("", f.pick);
      for (const [val, text] of [...(f.options || []), ...listOf(f.lists)]) add(val, text);
      // Keep a saved choice while the app is closed (or after it was removed).
      if (value && ![...select.options].some((o) => o.value === value)) add(value, data ? `${settings.name || value} (gone)` : settings.name || value);
      select.value = value;
      select.onchange = () => {
        settings[f.key] = select.value;
        if (f.lists === "rewards" || f.lists === "timers") {
          const found = (data && data[f.lists].find((x) => x.id === select.value)) || null;
          settings.name = found ? found.name : "";
        }
        save();
        build();
      };
      field.append(select);
      if (f.lists) {
        const btn = document.createElement("button");
        btn.textContent = "↻";
        btn.title = "Reload the list from the app";
        btn.onclick = refresh;
        field.append(btn);
      }
    }
    box.append(row);
  }
}

async function refresh() {
  const status = document.getElementById("status");
  try {
    const r = await fetch(API + "read/streamhelper", { cache: "no-store" });
    const answer = await r.json();
    if (!r.ok || answer.ok === false) {
      data = null;
      status.className = "err";
      status.textContent = kind === "break" || kind === "soon"
        ? "✓ Connected to Music Player (this key works without Stream helper too)."
        : "Turn on the plugin Stream helper in the app: Settings › Plugins.";
      if (kind === "break" || kind === "soon") status.className = "ok";
    } else {
      data = answer;
      status.className = "ok";
      status.textContent = "✓ Connected to Music Player · Stream helper is on";
    }
  } catch (err) {
    data = null;
    status.className = "err";
    status.textContent = "Can't reach Music Player. Start the app and make sure Settings › Allow Stream Deck control is on.";
  }
  build();
}
