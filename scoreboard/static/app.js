"use strict";
const $ = id => document.getElementById(id);
const teams = ["Blue", "Orange"];
let current, busy = false, online = false, polling = false;
const ctx = $("matrix").getContext("2d");

function enable() {
  const locked = !online || busy || !!current?.shutdown;
  for (const control of document.querySelectorAll("button,input,select")) {
    control.disabled = locked;
  }
  $("undo").disabled = locked || !current?.undo;
  $("blue").disabled = $("orange").disabled = locked || current?.match?.winner != null;
  $("status").textContent = current?.shutdown ? "Scoring locked" :
    !online ? "Disconnected" : busy ? "Saving…" : "● Connected";
}

function show(data) {
  const m = data.match;
  const finished = m?.winner != null;
  if (!current || data.match_id !== current.match_id) $("setup").open = !m;
  current = data;
  online = true;
  $("login").hidden = !!data.token || !!data.shutdown;
  $("controls").hidden = !data.token || !!data.shutdown;
  $("clickers").hidden = !data.clickers;
  if (data.clickers) {
    $("clickers").textContent = teams.map((name, i) =>
      name + (data.clickers.connected.includes(i) ? " connected" : " offline")
    ).join(" · ") + (data.clickers.warning ? " — Check the score. A press may have been missed." :
      " — Tap to score. Hold 1.5 s and release to undo the last point if it was yours.");
  }
  if (data.shutdown) {
    $("error").textContent = "";
    $("powerNotice").hidden = false;
    $("powerNotice").textContent = {
      simulation: "Shutdown simulated. Power stays on. Restart the app to resume scoring.",
      scheduled: "Shutdown requested. Your score is saved. Keep power connected until the Pi has shut down. A blank panel or lost Wi-Fi alone cannot confirm this.",
      unknown: "Shutdown could not be confirmed. Leave power connected and check the Pi."
    }[data.shutdown];
  }
  $("live").hidden = !m;
  $("rules").hidden = finished;
  $("stage").textContent = !m ? "Ready to play" : finished ? teams[m.winner] + " wins" :
    "Set " + (m.sets.length + 1) + (m.tiebreak ? " • Tie-break" : m.golden ? " • Golden point" : " • Advantage");
  $("summary").textContent = !m ? "Start a match to score" : finished ? "Final score" :
    teams[m.server] + " serving · " + m.labels.join("–") + " points · " + m.games.join("–") + " games";
  $("sets").textContent = m?.sets.map(pair => pair.join("–")).join("  /  ") || "";
  if (m) $("threshold").value = m.at;
  if (document.activeElement !== $("brightness")) {
    $("brightness").value = data.brightness;
    $("percent").value = data.brightness + "%";
  }
  data.frame.forEach((row,y) => row.forEach((pixel,x) => {
    ctx.fillStyle = data.palette[pixel];
    ctx.fillRect(x,y,1,1);
  }));
  enable();
}

async function poll() {
  if (busy || polling || (current?.shutdown && !current.goodbye)) return;
  polling = true;
  const prior = current;
  try {
    const res = await fetch("/api/state", {signal: AbortSignal.timeout(3500)});
    if (!res.ok) throw Error();
    const data = await res.json();
    if (!busy && current === prior) show(data);
  } catch {
    if (!busy && current === prior) { online = false; enable(); }
  } finally { polling = false; }
}

async function send(action, fields = {}) {
  if (busy || !online || current?.shutdown) return;
  busy = true;
  enable();
  $("error").textContent = "";
  const login = action === "login";
  const shutdown = action === "shutdown";
  const mutation = !login && action !== "logout" && !shutdown;
  if (shutdown) Object.assign(fields, {revision: current.revision, match_id: current.match_id});
  if (mutation) Object.assign(fields, {revision: current.revision, match_id: current.match_id,
    event_id: Array.from(crypto.getRandomValues(new Uint32Array(4))).join("-")});
  const options = {method:"POST", headers:{"Content-Type":"application/json","X-CSRF":current.token || ""},
    body:JSON.stringify(fields)};
  try {
    for (let attempt=0; attempt<2; attempt++) {
      try {
        const res = await fetch("/api/"+action, {...options, signal:AbortSignal.timeout(shutdown ? 5500 : 4000)});
        if (!res.ok) {
          const info = await res.json().catch(() => ({}));
          $("error").textContent = info.error || "Access denied. Sign in again.";
          if (shutdown) $("error").scrollIntoView();
          break;
        }
        show(await res.json());
        break;
      } catch {
        if (attempt || !mutation) {
          online = false;
          $("error").textContent = shutdown ? "Shutdown unconfirmed. Keep power connected and check the Pi." :
            "No response. Check the score before trying again.";
          if (shutdown) $("error").scrollIntoView();
          break;
        }
      }
    }
  } finally {
    busy = false;
    enable();
    poll();
  }
}

$("login").onsubmit = e => {
  e.preventDefault();
  send("login", {password:$("password").value});
  $("password").value = "";
};
$("new").onsubmit = e => {
  e.preventDefault();
  if (confirm(current.match ? "Replace this match and its undo history?" : "Start this match?"))
    send("match/new", {first_server:+$("server").value, best_of:+$("format").value,
      golden:$("deuce").value === "gold", default_at:+$("defaultAt").value, confirm:true});
};
$("blue").onclick = () => send("point", {team:0});
$("orange").onclick = () => send("point", {team:1});
$("undo").onclick = () => send("undo");
$("logout").onclick = () => send("logout");
if ($("shutdown")) $("shutdown").onclick = () => {
  const preview = $("shutdown").hasAttribute("data-simulation");
  if (confirm(preview ? "Simulate shutdown? Scoring will lock until the app restarts." :
      "Shut down the Pi? Your match is saved. Scoring will stop and court Wi-Fi will disconnect.")) {
    send("shutdown", {confirm:true});
  }
};
$("threshold").onchange = e => {
  const at = +e.target.value;
  e.target.value = current.match.at;
  if (confirm("At " + current.match.games.join("–") + ", set this set’s tie-break to " + at + "–" + at + "?"))
    send("match/tiebreak", {at});
};
$("brightness").oninput = e => $("percent").value = e.target.value + "%";
$("brightness").onchange = e => send("brightness", {brightness:+e.target.value});
enable();
poll();
setInterval(poll, 1000);
