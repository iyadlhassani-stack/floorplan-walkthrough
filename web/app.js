const $ = (id) => document.getElementById(id);

let currentPlan = null;
let pollTimer = null;

function setStatus(element, text, kind = "") {
  element.textContent = text;
  element.className = "status " + kind;
}

// Appelle l'API ; en cas d'erreur, lève une Error avec un message lisible
async function api(path, options) {
  const response = await fetch(path, options);
  let data = null;
  try { data = await response.json(); } catch (e) { /* réponse sans JSON */ }
  if (!response.ok) {
    const detail = data && data.detail;
    let message = "Erreur " + response.status;
    if (typeof detail === "string") message = detail;
    if (Array.isArray(detail)) {
      message = detail.map((d) => (typeof d === "string" ? d : d.msg || JSON.stringify(d))).join(" ; ");
    }
    const error = new Error(message);
    error.attempts = data && data.attempts;
    throw error;
  }
  return data;
}

function postJson(body) {
  return { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) };
}

// --- Dessin du plan en SVG (le texte passe par textContent : aucun HTML venant du modèle) ---

const SVG_NS = "http://www.w3.org/2000/svg";

function svgEl(name, attributes, text) {
  const element = document.createElementNS(SVG_NS, name);
  for (const [key, value] of Object.entries(attributes)) element.setAttribute(key, value);
  if (text !== undefined) element.textContent = text;
  return element;
}

function drawPlan(plan) {
  const svg = $("plan-svg");
  svg.replaceChildren();

  const rooms = plan.rooms;
  const minX = Math.min(...rooms.map((r) => r.x));
  const minY = Math.min(...rooms.map((r) => r.y));
  const maxX = Math.max(...rooms.map((r) => r.x + r.w));
  const maxY = Math.max(...rooms.map((r) => r.y + r.d));
  const margin = 0.6;

  // Dans le plan, y monte ; dans un SVG, y descend : on retourne l'axe vertical.
  const Y = (y) => maxY + minY - y;

  svg.setAttribute("viewBox",
    `${minX - margin} ${minY - margin} ${maxX - minX + 2 * margin} ${maxY - minY + 2 * margin}`);

  for (const r of rooms) {
    svg.appendChild(svgEl("rect", {
      x: r.x, y: Y(r.y + r.d), width: r.w, height: r.d,
      fill: "#eef3f0", stroke: "#3b4a45", "stroke-width": 0.12,
    }));
    svg.appendChild(svgEl("text", {
      x: r.x + r.w / 2, y: Y(r.y + r.d / 2) - 0.6,
      "text-anchor": "middle", "font-size": 0.45, fill: "#3b4a45", "font-weight": 600,
    }, r.name.length > 16 ? r.name.slice(0, 15) + "…" : r.name));
  }

  for (const d of plan.doors) {
    const [x1, y1, x2, y2] = d.wall === "vertical"
      ? [d.x, d.y - 0.5, d.x, d.y + 0.5]
      : [d.x - 0.5, d.y, d.x + 0.5, d.y];
    svg.appendChild(svgEl("line", {
      x1, y1: Y(y1), x2, y2: Y(y2), stroke: "#fbfaf7", "stroke-width": 0.3,
    }));
  }

  const path = plan.camera_path || [];
  if (path.length >= 2) {
    svg.appendChild(svgEl("polyline", {
      points: path.map(([x, y]) => `${x},${Y(y)}`).join(" "),
      fill: "none", stroke: "#1c7ed6", "stroke-width": 0.1, "stroke-dasharray": "0.3 0.2",
    }));
    const [sx, sy] = path[0];
    const [ex, ey] = path[path.length - 1];
    svg.appendChild(svgEl("circle", { cx: sx, cy: Y(sy), r: 0.25, fill: "#2f9e44" }));
    svg.appendChild(svgEl("circle", { cx: ex, cy: Y(ey), r: 0.25, fill: "#d9480f" }));
  }
}

let planPollTimer = null;

function stopPlanPolling() {
  if (planPollTimer) clearTimeout(planPollTimer);
  planPollTimer = null;
}

// Indices des portes que les erreurs désignent ("porte 3 en (4, 2) : ..." : validate_plan compte depuis 0)
function badDoorIndexes(errors) {
  const bad = new Set();
  for (const message of errors) {
    const match = /^porte (\d+) /.exec(message);
    if (match) bad.add(Number(match[1]));
  }
  return bad;
}

// Dessin réduit du plan proposé par le modèle à un essai. Rien ne garantit que ses valeurs
// soient des nombres : on vérifie tout avant de dessiner.
function miniPlan(plan, badDoors) {
  const isNum = (v) => typeof v === "number" && Number.isFinite(v) && Math.abs(v) < 1000;
  const rooms = (Array.isArray(plan.rooms) ? plan.rooms : []).slice(0, 20)
    .filter((r) => r && isNum(r.x) && isNum(r.y) && isNum(r.w) && isNum(r.d) && r.w > 0 && r.d > 0);
  if (rooms.length === 0) return null;
  const doors = (Array.isArray(plan.doors) ? plan.doors : []).slice(0, 40);

  const minX = Math.min(...rooms.map((r) => r.x));
  const minY = Math.min(...rooms.map((r) => r.y));
  const maxX = Math.max(...rooms.map((r) => r.x + r.w));
  const maxY = Math.max(...rooms.map((r) => r.y + r.d));
  const margin = 0.6;
  const Y = (y) => maxY + minY - y;

  const svg = svgEl("svg", {
    class: "mini",
    viewBox: `${minX - margin} ${minY - margin} ${maxX - minX + 2 * margin} ${maxY - minY + 2 * margin}`,
    role: "img",
    "aria-label": "Plan proposé à cet essai",
  });
  for (const r of rooms) {
    svg.appendChild(svgEl("rect", {
      x: r.x, y: Y(r.y + r.d), width: r.w, height: r.d,
      fill: "#eef3f0", stroke: "#3b4a45", "stroke-width": 0.1,
    }));
    const name = typeof r.name === "string" ? r.name.slice(0, 10) : "?";
    svg.appendChild(svgEl("text", {
      x: r.x + r.w / 2, y: Y(r.y + r.d / 2),
      "text-anchor": "middle", "font-size": 0.4, fill: "#3b4a45",
    }, name));
  }
  doors.forEach((d, i) => {
    if (!(d && isNum(d.x) && isNum(d.y))) return;
    const vertical = d.wall === "vertical";
    const [x1, y1, x2, y2] = vertical
      ? [d.x, d.y - 0.5, d.x, d.y + 0.5]
      : [d.x - 0.5, d.y, d.x + 0.5, d.y];
    svg.appendChild(svgEl("line", {
      x1, y1: Y(y1), x2, y2: Y(y2),
      stroke: badDoors.has(i) ? "#e03131" : "#2f9e44", "stroke-width": 0.3,
    }));
  });
  return svg;
}

// Liste des essais du modèle ; "state" dit si la génération tourne encore ou a échoué
function showAttempts(attempts, state) {
  const list = $("attempts");
  list.replaceChildren();
  for (const a of attempts) {
    const item = document.createElement("li");
    item.className = a.errors.length ? "bad" : "good";
    const title = document.createElement("strong");
    title.textContent = a.errors.length
      ? `Essai ${a.attempt} : ${a.errors.length} erreur(s)`
      : `Essai ${a.attempt} : plan valide`;
    item.appendChild(title);
    const mini = a.plan ? miniPlan(a.plan, badDoorIndexes(a.errors)) : null;
    if (mini) item.appendChild(mini);
    for (const message of a.errors) {
      const line = document.createElement("div");
      line.textContent = message;
      item.appendChild(line);
    }
    list.appendChild(item);
  }
  if (state.running) {
    const item = document.createElement("li");
    item.className = "wait";
    item.textContent = `Essai ${attempts.length + 1}/${state.max} : le modèle écrit sa réponse…`;
    list.appendChild(item);
  }
  $("attempts-summary").textContent = state.running
    ? `Le modèle travaille : essai ${attempts.length + 1}/${state.max}`
    : state.failed
      ? `Échec après ${attempts.length} essais : voir pourquoi`
      : attempts.length === 1
        ? "Réussi du premier coup"
        : `Le modèle a eu besoin de ${attempts.length} essais`;
  $("attempts-box").hidden = attempts.length === 0 && !state.running;
}

// --- Étape 1 : description -> plan (génération en arrière-plan, essais affichés en direct) ---

$("plan-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const description = $("description").value.trim();
  if (description.length < 3) {
    setStatus($("plan-status"), "Écris au moins 3 caractères.", "error");
    return;
  }
  stopPolling();
  stopPlanPolling();
  $("plan-button").disabled = true;
  $("video-section").hidden = true;
  $("plan-section").hidden = true;
  $("attempts-box").hidden = true;
  $("attempts-box").open = true;
  setStatus($("plan-status"), "Envoi de la description…");
  try {
    const started = await api("/plans", postJson({ description }));
    pollPlan(started.id);
  } catch (error) {
    $("plan-button").disabled = false;
    setStatus($("plan-status"), error.message, "error");
  }
});

async function pollPlan(planId) {
  try {
    const data = await api("/plans/" + planId);
    const running = data.status === "queued" || data.status === "running";
    const failed = data.status === "failed";
    showAttempts(data.attempts, { running, failed, max: data.max_tries });
    if (running) {
      setStatus($("plan-status"), "Le modèle réfléchit… regarde ses essais ci-dessous.");
      planPollTimer = setTimeout(() => pollPlan(planId), 1000);
      return;
    }
    $("plan-button").disabled = false;
    if (failed) {
      setStatus($("plan-status"), data.error || "La génération a échoué.", "error");
      return;
    }
    currentPlan = data.plan;
    drawPlan(currentPlan);
    $("plan-section").hidden = false;
    $("job-button").disabled = false;
    setStatus($("job-status"), "");
    setStatus($("plan-status"),
      `Plan prêt : ${currentPlan.rooms.length} pièces, ${currentPlan.doors.length} portes.`, "ok");
  } catch (error) {
    $("plan-button").disabled = false;
    setStatus($("plan-status"), error.message, "error");
  }
}

// --- Étape 2 : plan -> vidéo (rendu en arrière-plan, on interroge l'état toutes les 2 s) ---

function stopPolling() {
  if (pollTimer) clearTimeout(pollTimer);
  pollTimer = null;
}

$("job-button").addEventListener("click", async () => {
  stopPolling();
  $("job-button").disabled = true;
  $("video-section").hidden = true;
  setStatus($("job-status"), "Envoi du plan…");
  try {
    const job = await api("/jobs", postJson({ plan: currentPlan }));
    poll(job.id);
  } catch (error) {
    $("job-button").disabled = false;
    setStatus($("job-status"), error.message, "error");
  }
});

async function poll(jobId) {
  try {
    const job = await api("/jobs/" + jobId);
    if (job.status === "queued") {
      setStatus($("job-status"), "En attente…");
    } else if (job.status === "running") {
      setStatus($("job-status"), "Rendu en cours (2 à 3 minutes)…");
    } else if (job.status === "done") {
      const url = `/jobs/${jobId}/video`;
      $("video").src = url;
      $("download").href = url;
      $("video-section").hidden = false;
      $("job-button").disabled = false;
      setStatus($("job-status"), "Vidéo prête.", "ok");
      return;
    } else {
      $("job-button").disabled = false;
      setStatus($("job-status"), "Le rendu a échoué :\n" + (job.error || "erreur inconnue"), "error");
      return;
    }
    pollTimer = setTimeout(() => poll(jobId), 2000);
  } catch (error) {
    $("job-button").disabled = false;
    setStatus($("job-status"), error.message, "error");
  }
}
