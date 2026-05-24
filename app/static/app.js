const state = {
  runId: null,
  world: null,
  scenarios: [],
  selectedAgentId: null,
};

const $ = (id) => document.getElementById(id);

async function request(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json" },
    ...options,
  });
  if (!response.ok) {
    throw new Error(`${response.status} ${response.statusText}`);
  }
  return response.json();
}

async function loadScenarios() {
  state.scenarios = await request("/api/scenarios");
  const select = $("scenarioSelect");
  select.innerHTML = state.scenarios
    .map((scenario) => `<option value="${scenario.id}">${scenario.name}</option>`)
    .join("");
}

async function startSimulation() {
  const scenario = $("scenarioSelect").value;
  const seed = Number($("seedInput").value || 42);
  const world = await request("/api/simulations/start", {
    method: "POST",
    body: JSON.stringify({ scenario, seed }),
  });
  setWorld(world);
}

async function stepSimulation(steps = 10) {
  if (!state.runId) {
    await startSimulation();
  }
  const world = await request("/api/simulations/step", {
    method: "POST",
    body: JSON.stringify({ run_id: state.runId, steps }),
  });
  setWorld(world);
}

async function runSimulation() {
  const scenario = $("scenarioSelect").value;
  const seed = Number($("seedInput").value || 42);
  const world = await request("/api/simulations/run", {
    method: "POST",
    body: JSON.stringify({ scenario, seed, steps: 100 }),
  });
  setWorld(world);
}

async function compareScenarios() {
  $("comparisonTable").innerHTML = `<div class="comparison-row header"><span>Scenario</span><span>Pop.</span><span>Peak</span><span>Tech</span><span>War</span><span>Risk</span></div>`;
  const rows = await request("/api/experiments/compare?steps=80&seed=42");
  $("comparisonTable").innerHTML += rows
    .map(
      (row) => `
        <div class="comparison-row">
          <strong>${row.name}</strong>
          <span>${row.population}</span>
          <span>${row.population_peak}</span>
          <span>${Number(row.technology).toFixed(2)}</span>
          <span>${Number(row.war_average).toFixed(2)}</span>
          <span>${Number(row.collapse_risk_average).toFixed(2)}</span>
        </div>
      `,
    )
    .join("");
}

async function generateChronicle() {
  if (!state.runId) {
    await startSimulation();
  }
  $("chronicleOutput").textContent = "Generating chronicle...";
  const result = await request("/api/ai/chronicle", {
    method: "POST",
    body: JSON.stringify({ run_id: state.runId }),
  });
  const prefix = result.ok ? `Model: ${result.model}` : result.warning || "Local fallback";
  $("chronicleOutput").textContent = `${prefix}\n\n${result.chronicle}`;
}

function setWorld(world) {
  state.world = world;
  state.runId = world.run_id;
  render();
}

function render() {
  if (!state.world) return;
  renderHeader();
  renderMetrics();
  renderMap();
  renderPolities();
  renderEvents();
  renderDetail();
  renderTrends();
}

function renderHeader() {
  const world = state.world;
  const latest = world.latest;
  const scenario = state.scenarios.find((item) => item.id === world.scenario);
  $("runTitle").textContent = `${scenario?.name || world.scenario} / ${world.run_id}`;
  $("stepBadge").textContent = `step ${world.step}`;
  $("populationBadge").textContent = `population ${latest.population}`;
  $("polityBadge").textContent = `polities ${latest.polities}`;
}

function renderMetrics() {
  const latest = state.world.latest;
  const metrics = [
    ["Complexity", latest.civilization_complexity.toFixed(1)],
    ["Technology", latest.average_technology.toFixed(3)],
    ["Trade", latest.trade_volume.toFixed(2)],
    ["War", latest.war_intensity.toFixed(2)],
    ["Stability", latest.stability.toFixed(2)],
    ["Gini", latest.gini_wealth.toFixed(2)],
    ["Belief concentration", latest.belief_concentration.toFixed(2)],
    ["Collapse risk", latest.collapse_risk.toFixed(2)],
  ];
  $("metricList").innerHTML = metrics
    .map(([label, value]) => `<div><dt>${label}</dt><dd>${value}</dd></div>`)
    .join("");
}

function renderMap() {
  const world = state.world;
  const grid = $("worldGrid");
  grid.style.setProperty("--world-width", world.width);
  const agentsByCell = new Map();
  for (const agent of world.agents) {
    const key = `${agent.x},${agent.y}`;
    if (!agentsByCell.has(key)) agentsByCell.set(key, []);
    agentsByCell.get(key).push(agent);
  }
  const warCells = new Set(
    world.events
      .filter((event) => event.event_type === "war" && event.position)
      .map((event) => `${event.position.x},${event.position.y}`),
  );
  grid.innerHTML = world.resources
    .map((patch) => {
      const key = `${patch.x},${patch.y}`;
      const lightness = Math.max(30, Math.min(83, 32 + patch.fertility * 48));
      const agents = (agentsByCell.get(key) || []).slice(0, 5);
      const dots = agents
        .map((agent, index) => {
          const x = 18 + ((index * 17) % 64);
          const y = 22 + ((index * 23) % 58);
          return `<span class="dot ${agent.belief}" data-agent-id="${agent.id}" style="left:${x}%;top:${y}%" title="Agent ${agent.id}"></span>`;
        })
        .join("");
      return `<div class="cell ${warCells.has(key) ? "war" : ""}" style="--fertility:${lightness}%">${dots}</div>`;
    })
    .join("");
  grid.querySelectorAll("[data-agent-id]").forEach((element) => {
    element.addEventListener("click", (event) => {
      event.stopPropagation();
      state.selectedAgentId = Number(element.dataset.agentId);
      renderDetail();
    });
  });
}

function renderPolities() {
  const polities = state.world.polities;
  $("polityList").innerHTML =
    polities.length === 0
      ? `<p class="item-body">No stable polity has formed yet.</p>`
      : polities
          .map(
            (polity) => `
              <article class="polity-item">
                <div class="item-title">
                  <span>${polity.name}</span>
                  <span>${polity.kind}</span>
                </div>
                <p class="item-body">
                  ${polity.member_ids.length} agents / ${polity.dominant_belief} /
                  tech ${polity.technology ? averageTech(polity.technology).toFixed(2) : "0.00"} /
                  stability ${Number(polity.stability).toFixed(2)}
                </p>
              </article>
            `,
          )
          .join("");
}

function renderEvents() {
  const events = [...state.world.events].reverse().slice(0, 18);
  $("eventList").innerHTML =
    events.length === 0
      ? `<p class="item-body">Events will appear after simulation steps.</p>`
      : events
          .map(
            (event) => `
              <article class="event-item ${event.event_type}">
                <div class="item-title">
                  <span>${event.title}</span>
                  <span>t${event.step}</span>
                </div>
                <p class="item-body">${event.description}</p>
              </article>
            `,
          )
          .join("");
}

function renderDetail() {
  const panel = $("detailPanel");
  const agent =
    state.world.agents.find((item) => item.id === state.selectedAgentId) || state.world.agents[0];
  if (!agent) {
    panel.innerHTML = `<p class="item-body">No agent selected.</p>`;
    return;
  }
  const polity = state.world.polities.find((item) => item.id === agent.polity_id);
  const memories = agent.memory.length
    ? agent.memory.map((item) => `<p class="item-body">t${item.step} ${item.summary}</p>`).join("")
    : `<p class="item-body">No salient memory recorded yet.</p>`;
  panel.innerHTML = `
    <div class="detail-row"><span>Agent</span><strong>${agent.id}</strong></div>
    <div class="detail-row"><span>Position</span><strong>${agent.x}, ${agent.y}</strong></div>
    <div class="detail-row"><span>Polity</span><strong>${polity ? polity.name : "none"}</strong></div>
    <div class="detail-row"><span>Health</span><strong>${Number(agent.health).toFixed(2)}</strong></div>
    <div class="detail-row"><span>Resources</span><strong>F ${agent.food} / M ${agent.materials} / W ${agent.wealth}</strong></div>
    <div class="detail-row"><span>Belief</span><strong>${agent.belief}</strong></div>
    <div class="detail-row"><span>Technology</span><strong>${Number(agent.technology).toFixed(3)}</strong></div>
    ${memories}
  `;
}

function renderTrends() {
  const canvas = $("trendCanvas");
  const context = canvas.getContext("2d");
  const metrics = state.world.metrics;
  context.clearRect(0, 0, canvas.width, canvas.height);
  context.fillStyle = "#ffffff";
  context.fillRect(0, 0, canvas.width, canvas.height);
  drawSeries(context, metrics, "population", "#326fb0", "Population", (value) => value);
  drawSeries(context, metrics, "civilization_complexity", "#2f7d56", "Complexity", (value) => value);
  drawSeries(context, metrics, "collapse_risk", "#b7473f", "Collapse risk", (value) => value * 100);
}

function drawSeries(context, metrics, key, color, label, scale) {
  if (metrics.length < 2) return;
  const values = metrics.map((metric) => scale(metric[key]));
  const max = Math.max(...values, 1);
  const min = Math.min(...values, 0);
  const pad = 30;
  const width = context.canvas.width - pad * 2;
  const height = context.canvas.height - pad * 2;
  context.strokeStyle = color;
  context.lineWidth = 3;
  context.beginPath();
  values.forEach((value, index) => {
    const x = pad + (index / Math.max(1, values.length - 1)) * width;
    const y = pad + height - ((value - min) / Math.max(1, max - min)) * height;
    if (index === 0) context.moveTo(x, y);
    else context.lineTo(x, y);
  });
  context.stroke();
  context.fillStyle = color;
  context.font = "13px Inter, system-ui";
  context.fillText(label, pad + 8, pad + 18 + trendLabelOffset(key));
}

function trendLabelOffset(key) {
  return { population: 0, civilization_complexity: 18, collapse_risk: 36 }[key] || 0;
}

function averageTech(technology) {
  return (technology.agriculture + technology.metallurgy + technology.logistics + technology.writing) / 4;
}

$("startButton").addEventListener("click", startSimulation);
$("stepButton").addEventListener("click", () => stepSimulation(10));
$("runButton").addEventListener("click", runSimulation);
$("compareButton").addEventListener("click", compareScenarios);
$("chronicleButton").addEventListener("click", generateChronicle);

loadScenarios().then(startSimulation).catch((error) => {
  $("runTitle").textContent = `Failed to load: ${error.message}`;
});
