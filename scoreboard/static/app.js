"use strict";
const $ = id => document.getElementById(id);
const teams = ["Blue", "Orange"];
let current, busy = false, online = false, polling = false;
const ctx = $("matrix").getContext("2d");

function enable() {
  const locked = !online || busy;
  for (const control of document.querySelectorAll("button,input,select")) {
    control.disabled = locked;
  }
  $("undo").disabled = locked || !current?.undo;
  $("blue").disabled = $("orange").disabled = locked || current?.match?.winner != null;
  $("status").textContent = !online ? "Disconnected" : busy ? "Saving…" : "● Connected";
}

function show(data) {
  const m = data.match;
  const finished = m?.winner != null;
  if (!current || data.match_id !== current.match_id) $("setup").open = !m;
  current = data;
  online = true;
  $("login").hidden = !!data.token;
  $("controls").hidden = !data.token;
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
  if (busy || polling) return;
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
  if (busy || !online) return;
  busy = true;
  enable();
  $("error").textContent = "";
  const login = action === "login";
  const mutation = !login && action !== "logout";
  if (mutation) Object.assign(fields, {revision: current.revision, match_id: current.match_id,
    event_id: Array.from(crypto.getRandomValues(new Uint32Array(4))).join("-")});
  const options = {method:"POST", headers:{"Content-Type":"application/json","X-CSRF":current.token || ""},
    body:JSON.stringify(fields)};
  try {
    for (let attempt=0; attempt<2; attempt++) {
      try {
        const res = await fetch("/api/"+action, {...options, signal:AbortSignal.timeout(4000)});
        if (!res.ok) {
          const info = await res.json().catch(() => ({}));
          $("error").textContent = info.error || "Access denied. Sign in again.";
          break;
        }
        show(await res.json());
        break;
      } catch {
        if (attempt || !mutation) {
          online = false;
          $("error").textContent = "No response. Check the score before trying again.";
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
