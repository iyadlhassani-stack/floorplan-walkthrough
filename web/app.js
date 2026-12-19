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

function showAttempts(attempts) {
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
    for (const message of a.errors) {
      const line = document.createElement("div");
      line.textContent = message;
      item.appendChild(line);
    }
    list.appendChild(item);
  }
  const failed = attempts.length > 0 && attempts[attempts.length - 1].errors.length > 0;
  $("attempts-summary").textContent = failed
    ? `Échec après ${attempts.length} essais : voir pourquoi`
    : attempts.length === 1
      ? "Réussi du premier coup"
      : `Le modèle a eu besoin de ${attempts.length} essais`;
  $("attempts-box").hidden = attempts.length === 0;
}

// --- Étape 1 : description -> plan ---

$("plan-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const description = $("description").value.trim();
  if (description.length < 3) {
    setStatus($("plan-status"), "Écris au moins 3 caractères.", "error");
    return;
  }
  stopPolling();
  $("plan-button").disabled = true;
  $("video-section").hidden = true;
  $("attempts-box").hidden = true;
  setStatus($("plan-status"), "Le modèle réfléchit… (10 à 60 secondes)");
  try {
    const data = await api("/plans", postJson({ description }));
    showAttempts(data.attempts || []);
    currentPlan = data.plan;
    drawPlan(currentPlan);
    $("plan-section").hidden = false;
    $("job-button").disabled = false;
    setStatus($("job-status"), "");
    setStatus($("plan-status"),
      `Plan prêt : ${currentPlan.rooms.length} pièces, ${currentPlan.doors.length} portes.`, "ok");
  } catch (error) {
    showAttempts(error.attempts || []);
    $("plan-section").hidden = true;
    setStatus($("plan-status"), error.message, "error");
  } finally {
    $("plan-button").disabled = false;
  }
});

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
