/* Mangahan agent office frontend */
const BASE = "";
let selectedAgentId = null;
let providers = [];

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

async function fetchJson(path, opts) {
  const res = await fetch(`${BASE}${path}`, opts);
  if (!res.ok) throw new Error(await res.text().then((t) => t || res.status));
  return res.json();
}

function esc(t) {
  const d = document.createElement("div"); d.textContent = t; return d.innerHTML;
}
function fmtTs(ts) {
  if (!ts) return "";
  return new Date(ts * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}

// ---- providers ----
async function loadProviders() {
  try {
    const data = await fetchJson("/api/providers");
    providers = data.providers || [];
    provPill.textContent = `${providers.length} provider${providers.length !== 1 ? "s" : ""}`;
    renderProviderPick();
  } catch (e) {
    provPill.textContent = "providers offline";
  }
}

function renderProviderPick() {
  provList.innerHTML = "";
  if (!selectedAgentId) return;
  const agent = document.querySelector(`[data-agent="${selectedAgentId}"]`);
  const curProv = panelProvider.textContent;
  const curModel = panelModel.textContent;
  for (const p of providers) {
    const btn = document.createElement("button");
    btn.className = "prov-btn" + (curProv === p.name ? " selected" : "") + (p.has_key ? "" : " missing");
    const models = (p.models || []).slice(0, 3).join(", ");
    btn.textContent = `${p.name} &middot; ${models || "(no models)"}`;
    btn.disabled = !p.has_key;
    btn.title = p.has_key ? "Assign" : "No API key";
    btn.addEventListener("click", () => assignProvider(p));
    provList.appendChild(btn);
  }
}

async function assignProvider(p) {
  if (!p.has_key) return;
  // pick first model
  const model = (p.models || [])[0] || null;
  if (!model) return;
  try {
    await fetchJson(`/api/agents/${selectedAgentId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ provider: p.id, model }),
    });
    panelProvider.textContent = p.name;
    panelModel.textContent = model;
    renderProviderPick();
    addSysMsg(`Assigned ${p.name} &middot; ${model}`);
  } catch (e) {
    console.error(e);
  }
}

// ---- office ----
async function loadOffice() {
  try {
    const data = await fetchJson("/api/office");
    renderOffice(data.agents);
    updateDots(data.agents);
  } catch (e) {
    console.error("office load failed", e);
  }
}

function renderOffice(agents) {
  // status dots updated separately; desks already in HTML
  for (const a of agents) {
    const dot = document.getElementById(`dot-${a.id}`);
    if (dot) dot.className = "status-dot " + a.state;
  }
}

function updateDots(agents) {
  for (const a of agents) {
    const dot = document.getElementById(`dot-${a.id}`);
    if (dot) dot.className = "status-dot " + a.state;
  }
}

function selectDesk(agentId) {
  if (agentId === "you") {
    // your desk — no chat, just your place
    closeChatPanel();
    placeLabel.textContent = "Local Munder Difflin";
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

    chatPanel.classList.add("open");
    renderProviderPick();
    renderMessages(agent.history || []);
    panelInput.disabled = !(agent.provider && agent.model);
    panelSend.disabled = !(agent.provider && agent.model);
  } catch (e) {
    console.error(e);
  }
}

function closeChatPanel() {
  chatPanel.classList.remove("open");
  selectedAgentId = null;
  placeLabel.textContent = "Local Munder Difflin";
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

// ---- send message ----
async function sendMessage() {
  const text = panelInput.value.trim();
  if (!text || !selectedAgentId) return;
  const prov = panelProvider.textContent === "none" ? null : null;
  // resolve provider id from name
  const p = providers.find((x) => x.name === panelProvider.textContent);
  const model = panelModel.textContent === "-" ? null : panelModel.textContent;

  panelInput.value = "";
  panelMessages.insertAdjacentHTML("beforeend", `<div class="msg user">${esc(text)}</div>`);
  panelMessages.scrollTop = panelMessages.scrollHeight;

  try {
    const res = await fetchJson("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ agent_id: selectedAgentId, message: text, provider: p ? p.id : null, model }),
    });
    panelMessages.insertAdjacentHTML("beforeend", `<div class="msg agent">${esc(res.reply)}</div>`);
    panelMessages.scrollTop = panelMessages.scrollHeight;
    // refresh state
    loadOffice();
    const dot = document.getElementById(`dot-${selectedAgentId}`);
    if (dot) dot.className = "status-dot idle";
  } catch (e) {
    panelMessages.insertAdjacentHTML("beforeend", `<div class="msg agent">Error: ${esc(String(e))}</div>`);
    panelMessages.scrollTop = panelMessages.scrollHeight;
  }
}

// ---- orchestrator ----
async function loadOrchestrator() {
  try {
    const data = await fetchJson("/api/orchestrator");
    renderOrchestrator(data);
  } catch (e) {
    console.error(e);
  }
}

function renderOrchestrator(data) {
  const routes = (data.routes || []).slice().reverse();
  if (!routes.length) {
    orchRoutes.innerHTML = "<div>No routes yet.</div>";
    return;
  }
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

panelSend.addEventListener("click", sendMessage);
panelInput.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); sendMessage(); }
});
panelInput.addEventListener("input", () => {
  panelInput.style.height = "auto";
  panelInput.style.height = Math.min(panelInput.scrollHeight, 90) + "px";
});

// ---- boot ----
async function boot() {
  await loadProviders();
  await loadOffice();
  await loadOrchestrator();
  // keep desk states fresh
  setInterval(loadOffice, 8000);
  setInterval(loadOrchestrator, 8000);
}
boot();
