/* Mangahan animated pixel office */
const BASE = "";
let providers = [];
let selectedAgentId = null;
let autoplay = false;
let autoplayTimer = null;

// Agent runtime state
const AGENTS = {}; // id -> {el, wrap, sprite, bubble, cup, name, role, location, x, y, state, provider, model, history}

// ---- elements ----
const placeLabel = document.getElementById("place-label");
const provPill = document.getElementById("prov-pill");
const chatPanel = document.getElementById("chat-panel");
const closeChat = document.getElementById("close-chat");
const closeOrch = document.getElementById("close-orch");
const orchPanel = document.getElementById("orch-panel");
const panelName = document.getElementById("panel-agent-name");
const panelRole = document.getElementById("panel-agent-role");
const panelLoc = document.getElementById("panel-loc");
const panelState = document.getElementById("panel-state");
const panelProvider = document.getElementById("panel-provider");
const panelModel = document.getElementById("panel-model");
const panelMessages = document.getElementById("panel-messages");
const panelInput = document.getElementById("panel-input");
const panelSend = document.getElementById("panel-send");
const provList = document.getElementById("prov-list");
const orchRoutes = document.getElementById("orch-routes");
const btnAutoplay = document.getElementById("btn-autoplay");

async function fetchJson(path, opts) {
  const res = await fetch(`${BASE}${path}`, opts);
  if (!res.ok) throw new Error(await res.text().then((t) => t || res.status));
  return res.json();
}
function esc(t) { const d = document.createElement("div"); d.textContent = t; return d.innerHTML; }
function fmtTs(ts) { if (!ts) return ""; return new Date(ts * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }); }

// ---- providers ----
async function loadProviders() {
  try {
    const data = await fetchJson("/api/providers");
    providers = data.providers || [];
    provPill.textContent = `${providers.length} provider${providers.length !== 1 ? "s" : ""}`;
    renderProviderPick();
  } catch (e) { provPill.textContent = "providers offline"; }
}

function renderProviderPick() {
  provList.innerHTML = "";
  if (!selectedAgentId) return;
  const curProv = panelProvider.textContent;
  for (const p of providers) {
    const btn = document.createElement("button");
    btn.className = "prov-btn" + (curProv === p.name ? " selected" : "") + (p.has_key ? "" : " missing");
    btn.textContent = `${p.name} &middot; ${(p.models || []).slice(0, 3).join(", ") || "(no models)"}`;
    btn.disabled = !p.has_key;
    btn.title = p.has_key ? "Assign" : "No API key";
    btn.addEventListener("click", () => assignProvider(p));
    provList.appendChild(btn);
  }
}

async function assignProvider(p) {
  if (!p.has_key) return;
  const model = (p.models || [])[0] || null;
  if (!model) return;
  try {
    await fetchJson(`/api/agents/${selectedAgentId}`, {
      method: "PATCH", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ provider: p.id, model }),
    });
    panelProvider.textContent = p.name;
    panelModel.textContent = model;
    AGENTS[selectedAgentId].provider = p.id;
    AGENTS[selectedAgentId].model = model;
    renderProviderPick();
    addSysMsg(`Assigned ${p.name} &middot; ${model}`);
  } catch (e) { console.error(e); }
}

// ---- office / agent init ----
async function loadOffice() {
  try {
    const data = await fetchJson("/api/office");
    initAgents(data.agents);
    updateDots(data.agents);
  } catch (e) { console.error("office load failed", e); }
}

function initAgents(agents) {
  for (const a of agents) {
    const wrap = document.getElementById(`wrap-${a.id}`);
    const sprite = document.getElementById(`sprite-${a.id}`);
    const bubble = document.getElementById(`bubble-${a.id}`);
    const deskEl = document.querySelector(`[data-agent="${a.id}"]`);
    const x = deskEl ? parseInt(deskEl.dataset.x, 10) : 50;
    const y = deskEl ? parseInt(deskEl.dataset.y, 10) : 50;

    AGENTS[a.id] = {
      el: deskEl, wrap, sprite, bubble, name: a.name, role: a.role,
      location: a.location, x, y, state: a.state || "idle",
      provider: a.provider || null, model: a.model || null,
      history: [], targetX: x, targetY: y, moving: false,
    };
    setWrapPosition(AGENTS[a.id], x, y);
  }
}

function setWrapPosition(agent, x, y) {
  if (!agent.wrap) return;
  agent.wrap.style.left = x + "px";
  agent.wrap.style.bottom = y + "px";
}

function updateDots(agents) {
  for (const a of agents) {
    const dot = document.getElementById(`dot-${a.id}`);
    if (dot) dot.className = "status-dot " + (a.state || "idle");
    if (AGENTS[a.id]) AGENTS[a.id].state = a.state || "idle";
  }
}

// ---- animation primitives ----
function setAnim(agent, cls) {
  if (!agent.wrap) return;
  agent.wrap.classList.remove("idle", "walk-right", "walk-left", "talking", "drinking", "moving");
  if (cls) agent.wrap.classList.add(cls);
}

function showBubble(agent, text, ms = 2500) {
  if (!agent.bubble) return;
  agent.bubble.innerHTML = `<div class="chat-bubble-msg">${esc(text)}</div>`;
  agent.bubble.classList.add("show");
  setTimeout(() => { agent.bubble.classList.remove("show"); }, ms);
}

function showCoffee(agent, ms = 4000) {
  if (!agent.wrap) return;
  let cup = agent.wrap.querySelector(".coffee-cup");
  if (!cup) {
    cup = document.createElement("img");
    cup.className = "coffee-cup";
    cup.src = "/static/pixel-coffee.png";
    cup.alt = "coffee";
    agent.wrap.appendChild(cup);
  }
  cup.classList.add("show");
  setAnim(agent, "drinking");
  setTimeout(() => {
    cup.classList.remove("show");
    setAnim(agent, "idle");
  }, ms);
}

// ---- desk selection / manual chat ----
function selectDesk(agentId) {
  if (agentId === "you") {
    closeChatPanel();
    placeLabel.textContent = "Local Office";
    return;
  }
  selectedAgentId = agentId;
  openChatPanel(agentId);
}

async function openChatPanel(agentId) {
  try {
    const agent = await fetchJson(`/api/agents/${agentId}`);
    placeLabel.textContent = `Desk ${agent.desk} &middot; ${agent.name}`;
    panelName.textContent = agent.name;
    panelRole.textContent = agent.role;
    panelLoc.textContent = agent.location;
    panelState.textContent = agent.state;
    panelProvider.textContent = agent.provider || "none";
    panelModel.textContent = agent.model || "-";
    panelState.className = "chip desk-state " + agent.state;

    const a = AGENTS[agentId];
    if (a) { a.provider = agent.provider; a.model = agent.model; }

    chatPanel.classList.add("open");
    renderProviderPick();
    renderMessages(agent.history || []);
    const ready = Boolean(agent.provider && agent.model);
    panelInput.disabled = !ready;
    panelSend.disabled = !ready;
  } catch (e) { console.error(e); }
}

function closeChatPanel() {
  chatPanel.classList.remove("open");
  selectedAgentId = null;
  placeLabel.textContent = "Pixel Office";
}

function renderMessages(history) {
  panelMessages.innerHTML = "";
  if (!history || !history.length) {
    panelMessages.insertAdjacentHTML("beforeend", `<div class="msg empty">No messages yet at this desk.</div>`);
    return;
  }
  for (const m of history) {
    if (m.role === "system") continue;
    const isUser = m.role === "user";
    panelMessages.insertAdjacentHTML("beforeend",
      `<div class="msg ${isUser ? "user" : "agent"}">${esc(m.content)}</div>`
    );
  }
  panelMessages.scrollTop = panelMessages.scrollHeight;
}

function addSysMsg(text) {
  panelMessages.insertAdjacentHTML("beforeend", `<div class="msg empty">${esc(text)}</div>`);
  panelMessages.scrollTop = panelMessages.scrollHeight;
}

async function sendMessage() {
  const text = panelInput.value.trim();
  if (!text || !selectedAgentId) return;
  const p = providers.find((x) => x.name === panelProvider.textContent);
  const model = panelModel.textContent === "-" ? null : panelModel.textContent;

  panelInput.value = "";
  panelMessages.insertAdjacentHTML("beforeend", `<div class="msg user">${esc(text)}</div>`);
  panelMessages.scrollTop = panelMessages.scrollHeight;

  // show bubble on agent
  const a = AGENTS[selectedAgentId];
  if (a) { showBubble(a, text, 3000); setAnim(a, "talking"); }

  try {
    const res = await fetchJson("/api/chat", {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ agent_id: selectedAgentId, message: text, provider: p ? p.id : null, model }),
    });
    panelMessages.insertAdjacentHTML("beforeend", `<div class="msg agent">${esc(res.reply)}</div>`);
    panelMessages.scrollTop = panelMessages.scrollHeight;
    if (a) { showBubble(a, res.reply, 4000); }
    loadOffice();
    const dot = document.getElementById(`dot-${selectedAgentId}`);
    if (dot) dot.className = "status-dot idle";
  } catch (e) {
    panelMessages.insertAdjacentHTML("beforeend", `<div class="msg agent">Error: ${esc(String(e))}</div>`);
    panelMessages.scrollTop = panelMessages.scrollHeight;
  }
}

// ---- agent-to-agent chat ----
async function agentTalk(fromId, toId, message) {
  const from = AGENTS[fromId];
  const to = AGENTS[toId];
  if (!from || !to) return;

  // walk from agent to target agent briefly, talk, then return
  const origX = from.x, origY = from.y;
  const toX = to.x, toY = to.y;

  setAnim(from, "moving");
  from.wrap.style.transition = "left 0.8s linear, bottom 0.8s linear";
  setWrapPosition(from, toX - 10, toY + 10);
  await new Promise((r) => setTimeout(r, 800));

  showBubble(from, message, 3000);
  setAnim(from, "talking");
  await new Promise((r) => setTimeout(r, 1500));

  // target responds
  showBubble(to, "Got it.", 3000);
  setAnim(to, "talking");
  await new Promise((r) => setTimeout(r, 1500));

  // return
  setWrapPosition(from, origX, origY);
  setAnim(from, "idle");
  setAnim(to, "idle");
  loadOffice();
}

// ---- coffee drinking ----
async function agentDrink(agentId) {
  const a = AGENTS[agentId];
  if (!a) return;
  showCoffee(a, 4000);
  await new Promise((r) => setTimeout(r, 4000));
  loadOffice();
}

// ---- walking between desks ----
async function agentWalk(agentId, targetId) {
  const a = AGENTS[agentId];
  const t = AGENTS[targetId];
  if (!a || !t) return;
  a.moving = true;
  setAnim(a, "moving");
  a.wrap.style.transition = "left 1s linear, bottom 1s linear";
  setWrapPosition(a, t.x + (Math.random() * 20 - 10), t.y + (Math.random() * 20 - 10));
  a.x = t.x; a.y = t.y;
  await new Promise((r) => setTimeout(r, 1000));
  setAnim(a, "idle");
  a.moving = false;
  loadOffice();
}

// ---- autoplay behaviors ----
const BEHAVIORS = ["talk", "drink", "walk", "chat"];

function pickRandomAgent(excludeId) {
  const ids = Object.keys(AGENTS).filter((id) => id !== "you" && id !== excludeId);
  if (!ids.length) return null;
  return ids[Math.floor(Math.random() * ids.length)];
}

async function autoplayStep() {
  if (!autoplay) return;
  const behavior = BEHAVIORS[Math.floor(Math.random() * BEHAVIORS.length)];
  const ids = Object.keys(AGENTS).filter((id) => id !== "you");
  const actor = ids[Math.floor(Math.random() * ids.length)];

  try {
    if (behavior === "talk") {
      agentTalk(actor, actor, "Hello!");
    } else if (behavior === "drink") {
      await agentDrink(actor);
    } else if (behavior === "walk") {
      const target = pickRandomAgent(actor);
      if (target) await agentWalk(actor, target);
    } else if (behavior === "chat") {
      const target = pickRandomAgent(actor);
      if (target) await agentTalk(actor, target, "How's it going?");
    }
  } catch (e) { console.error("autoplay step failed", e); }

  autoplayTimer = setTimeout(autoplayStep, 3000 + Math.random() * 4000);
}

function toggleAutoplay() {
  autoplay = !autoplay;
  btnAutoplay.textContent = autoplay ? "&#10074;&#10074;" : "&#9654;";
  btnAutoplay.title = autoplay ? "Pause agents" : "Autoplay agents";
  if (autoplay) {
    clearTimeout(autoplayTimer);
    autoplayStep();
  } else {
    clearTimeout(autoplayTimer);
  }
}

// ---- orchestrator ----
async function loadOrchestrator() {
  try {
    const data = await fetchJson("/api/orchestrator");
    renderOrchestrator(data);
  } catch (e) { console.error(e); }
}
function renderOrchestrator(data) {
  const routes = (data.routes || []).slice().reverse();
  if (!routes.length) { orchRoutes.innerHTML = "<div>No routes yet.</div>"; return; }
  orchRoutes.innerHTML = routes.map((r) => {
    const t = new Date(r.ts * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    return `<div class="route">[${t}] ${esc(r.agent)} &rarr; ${esc(r.provider)} / ${esc(r.model)}</div>`;
  }).join("");
}

// ---- wire desks ----
document.querySelectorAll(".desk-stage").forEach((desk) => {
  desk.addEventListener("click", () => selectDesk(desk.dataset.agent));
});
closeChat.addEventListener("click", closeChatPanel);
closeOrch.addEventListener("click", () => { orchPanel.style.display = "none"; });
btnAutoplay.addEventListener("click", toggleAutoplay);

panelSend.addEventListener("click", sendMessage);
panelInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendMessage(); }
});
panelInput.addEventListener("input", () => {
  panelInput.style.height = "auto";
  panelInput.style.height = Math.min(panelInput.scrollHeight, 120) + "px";
});

// ---- boot ----
async function boot() {
  await loadProviders();
  await loadOffice();
  await loadOrchestrator();
  setInterval(loadOffice, 8000);
  setInterval(loadOrchestrator, 8000);
}
boot();
