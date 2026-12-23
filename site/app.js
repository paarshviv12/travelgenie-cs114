{
/* =========================================================================
   TravelGenie — page script. Design and interactions from the site; every
   plan, check and number comes from data.js (generated from the engine).
   ========================================================================= */
const $ = s => document.querySelector(s);
const esc = v => String(v ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const inr = n => n == null || isNaN(n) ? "–" : "₹" + Math.round(n).toLocaleString("en-IN");
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const pct = v => v == null ? "–" : Math.round(v * 100) + "%";
const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
const touch = matchMedia("(hover: none)").matches;
const P = TG.PROFILES;
const byId = id => P.find(p => p.id.toLowerCase() === String(id).toLowerCase());
const ENTRY = Object.fromEntries(TG.LEDGER.entries.map(e => [e.id, e]));
const MODELS = ["haiku", "gemini-lite"];
const ML = m => TG.MODEL_LABEL[m] || m;
const run = (model, mode, v, pid, rep = 0) => TG.RUNS.find(r => r.model === model && r.mode === mode && r.v === v && r.pid === pid && r.rep === rep) || null;
const group = (model, v) => (TG.METRICS.groups || []).find(g => g.model === model && g.prompt_version === v) || null;
const size = p => (p.group.adults || 0) + (p.group.kids || 0);
const condLabel = v => v === "raw_v1" ? "AI alone (raw)" : "Grounded " + v;
const judgeFor = (pid, model) => { const j = TG.JUDGE[pid]; if (!j) return null; const side = Object.keys(j.mapping).find(k => j.mapping[k] === model); return side ? { ...j.scores[side], better: j.scores.better === side ? "yes" : j.scores.better === "tie" ? "tie" : "no" } : null; };
const jAvg = s => s ? (s.theme_fit + s.pace_fit + s.needs_fit + s.ideal_closeness) / 4 : null;

/* ---------- smooth scroll ---------- */
let lenis = null;
if (!reduce && typeof window.Lenis === "function") {
  try { lenis = new window.Lenis({ lerp: 0.09, smoothWheel: true }); const loop = t => { lenis.raf(t); requestAnimationFrame(loop); }; requestAnimationFrame(loop); } catch (e) { lenis = null; }
}
const scrollToY = (y, immediate) => { if (lenis) lenis.scrollTo(y, { immediate: !!immediate, duration: 1.5 }); else window.scrollTo({ top: y, behavior: immediate || reduce ? "auto" : "smooth" }); };
const scrollToEl = (el, immediate) => scrollToY(el.getBoundingClientRect().top + window.scrollY - 10, immediate);

/* ---------- checks: map the engine's issue codes onto the seven rules ---------- */
function ruleState(c) {
  const st = Object.fromEntries(TG.RULES.map(([id]) => [id, { s: "pass", d: [] }]));
  (c.hard || []).forEach(h => { const r = TG.RULE_OF[h.code]; if (r) { st[r].s = "fail"; st[r].d.push(h.detail); } });
  return st;
}
const ICON = { pass: "✓", warn: "!", fail: "✕", info: "i" };
const passed = c => Object.values(ruleState(c)).filter(x => x.s === "pass").length;
/* =========================================================================
   MENU BULGE, WAVE, ROUTER
   ========================================================================= */
const tab = $("#tab"), tabPath = $("#tabPath"), burger = $("#burger"), menu = $("#menu"), wavePath = $("#wavePath");
let bw = 0, bwTarget = 0, bwRaf = 0, menuOpen = false, busy = false, nearEdge = false, hoverB = false, scrollPeek = 0;
function drawTab() { const w = bw, H = 330, X = 80; tabPath.setAttribute("d", `M${X} 0C${X} 92 ${X - w} 104 ${X - w} 165C${X - w} 226 ${X} 238 ${X} ${H}Z`); tab.classList.toggle("show", w > 22); }
function tickTab() { bw += (bwTarget - bw) * 0.16; if (Math.abs(bwTarget - bw) < 0.3) bw = bwTarget; drawTab(); bwRaf = bw !== bwTarget ? requestAnimationFrame(tickTab) : 0; }
function setTab() { bwTarget = menuOpen ? 58 : hoverB ? 58 : (nearEdge || touch || Date.now() < scrollPeek) ? 38 : 0; if (!bwRaf) bwRaf = requestAnimationFrame(tickTab); }
scrollPeek = Date.now() + 2600; setTab(); setTimeout(setTab, 2700);
window.addEventListener("mousemove", e => { const n = innerWidth - e.clientX < 170 && Math.abs(e.clientY - innerHeight / 2) < 280; if (n !== nearEdge) { nearEdge = n; setTab(); } }, { passive: true });
burger.addEventListener("mouseenter", () => { hoverB = true; setTab(); });
burger.addEventListener("mouseleave", () => { hoverB = false; setTab(); });

function wavePathAt(p) {
  const W = innerWidth, H = innerHeight, B = Math.min(W * 0.28, 320);
  const x = (W + B) * (1 - p) - B * p, bulge = Math.sin(Math.PI * p) * B;
  return `M${W + 2} -2L${x} -2Q${x - bulge * 1.6} ${H / 2} ${x} ${H + 2}L${W + 2} ${H + 2}Z`;
}
const easeIO = t => t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
function wave(from, to, dur = 700) {
  if (reduce) { wavePath.setAttribute("d", to ? wavePathAt(1) : ""); return Promise.resolve(); }
  return new Promise(done => {
    const t0 = performance.now();
    const step = now => { const k = clamp((now - t0) / dur), p = from + (to - from) * easeIO(k); wavePath.setAttribute("d", p <= 0.001 ? "" : wavePathAt(p)); k < 1 ? requestAnimationFrame(step) : done(); };
    requestAnimationFrame(step);
  });
}
async function openMenu() {
  if (busy) return; busy = true; menuOpen = true; tab.classList.add("open"); setTab(); document.body.classList.add("menu-on");
  burger.setAttribute("aria-expanded", "true"); burger.setAttribute("aria-label", "Close menu");
  menu.setAttribute("aria-hidden", "false"); lenis?.stop();
  await wave(0, 1, 650); menu.classList.add("on"); busy = false;
  menu.querySelector("a")?.focus({ preventScroll: true });
}
async function closeMenu(then) {
  if (busy) return; busy = true; menu.classList.remove("on");
  if (then) await then();
  await new Promise(r => setTimeout(r, then ? 60 : 180));
  menuOpen = false; tab.classList.remove("open"); setTab(); setTimeout(() => document.body.classList.remove("menu-on"), 280);
  burger.setAttribute("aria-expanded", "false"); burger.setAttribute("aria-label", "Open menu"); menu.setAttribute("aria-hidden", "true");
  await wave(1, 0, 650); lenis?.start(); busy = false;
}
burger.addEventListener("click", () => menuOpen ? closeMenu() : openMenu());
document.addEventListener("keydown", e => { if (e.key === "Escape" && menuOpen) closeMenu(); });

const VIEWS = ["home", "experiments", "exp", "research", "report"];
let current = null;
function viewFor(h) { if (h === "experiments") return "experiments"; if (/^exp-p\d{2}$/.test(h)) return "exp"; if (h === "research") return "research"; if (h === "report") return "report"; return "home"; }
function show(view, h) {
  VIEWS.forEach(v => { const el = $(v === "exp" ? "#v-exp" : "#v-" + v); if (el) el.hidden = v !== view; });
  if (view === "exp") renderExp(h.slice(4).toUpperCase());
  if (view === "research") renderResearch();
  if (view === "report") renderReport();
  if (view === "experiments") renderGrid();
  current = view;
  document.querySelectorAll(".menu nav a").forEach(a => a.toggleAttribute("aria-current", a.getAttribute("href") === "#" + h));
  onScroll();
}
function landOn(h, immediate) {
  const el = h && h !== "home" && viewFor(h) === "home" ? document.getElementById(h) : null;
  if (el) scrollToEl(el, immediate); else scrollToY(0, true);
}
async function go(h, fromMenu) {
  h = h.replace(/^#/, "") || "home";
  const v = viewFor(h);
  if (location.hash.slice(1) !== h) history.pushState(null, "", "#" + h);
  if (fromMenu && menuOpen) { await closeMenu(async () => { if (v !== current) show(v, h); landOn(h, true); }); return; }
  if (v !== current) {
    if (busy) return; busy = true; await wave(0, 1, 560); show(v, h); landOn(h, true);
    await new Promise(r => setTimeout(r, 80)); await wave(1, 0, 560); busy = false;
  } else landOn(h, false);
}
document.addEventListener("click", e => {
  const a = e.target.closest('a[href^="#"]'); if (!a) return;
  const h = a.getAttribute("href"); if (h.length < 2) return;
  e.preventDefault(); go(h, !!a.closest(".menu"));
});
window.addEventListener("popstate", () => { const h = location.hash.slice(1) || "home"; show(viewFor(h), h); landOn(h, true); });

/* =========================================================================
   SCROLL: hero hand-over, peek menu on scroll up
   ========================================================================= */
const heroSec = $("#home"), heroArt = $("#heroArt"), heroHead = $("#heroHead"), caps = [...document.querySelectorAll("#heroCap p")];
let lastY = 0;
function onScroll() {
  const y = window.scrollY;
  if (y < lastY - 6 && !touch) { scrollPeek = Date.now() + 1400; setTab(); setTimeout(setTab, 1450); }
  lastY = y;
  if (current !== "home" || reduce) return;
  parallax();
  const span = heroSec.offsetHeight - innerHeight, p = clamp(y / Math.max(span, 1));
  heroArt.style.opacity = String(clamp(1 - p * 2.4));
  heroArt.style.transform = `translateY(${-p * 10}vh) scale(${1 - p * 0.25})`;
  heroHead.style.opacity = String(clamp(1 - p * 2.6));
  // three caption lines, one at a time; earlier lines dim as the next arrives
  const k = caps.map((_, i) => clamp((p - (0.34 + i * 0.17)) / 0.1));
  caps.forEach((el, i) => {
    const o = k[i] * (1 - 0.62 * (k[i + 1] || 0));
    el.style.opacity = String(o);
    el.style.transform = `translateY(${(1 - k[i]) * 22}px)`;
  });
}
window.addEventListener("scroll", onScroll, { passive: true });
window.addEventListener("resize", () => { if (menuOpen) wavePath.setAttribute("d", wavePathAt(1)); onScroll(); });

/* Back to top: rises only when the end of the page is in view */
const totop = $("#totop");
new IntersectionObserver(es => es.forEach(e => totop.classList.toggle("up", e.isIntersecting)), { rootMargin: "0px 0px 40px 0px" }).observe($("#endmark"));
totop.addEventListener("click", () => { if (current !== "home") go("home"); else scrollToY(0); });

/* =========================================================================
   02 + 03: A few words, problems
   ========================================================================= */
$("#words").innerHTML = TG.WORDS.map((col, ci) => `<div class="col"><h3>${esc(col.h)}</h3><ul class="stars">${col.items.map(([t, m], i) =>
  `<li><button type="button" aria-expanded="false"><span class="st" aria-hidden="true"><img src="art/star1.svg" alt=""><img src="art/star2.svg" alt=""></span><span>${esc(t)}</span><span class="more">${esc(m)}</span></button></li>`).join("")}</ul>${ci < 2 ? `<p class="arrow">${ci ? "and so it can" : "built for"} <svg><use href="#arr"/></svg></p>` : ""}</div>`).join("");
$("#words").addEventListener("click", e => { const b = e.target.closest("button"); if (b) b.setAttribute("aria-expanded", b.getAttribute("aria-expanded") !== "true"); });

/* Bookshelf: each spine is a problem; the chosen book lifts off the shelf */
const NS = "http://www.w3.org/2000/svg", shelf = $("#shelfSvg"), defs = $("#shelfDefs");
TG.PROBLEMS.forEach((p, i) => {
  const cp = document.createElementNS(NS, "clipPath"); cp.id = "bk" + i;
  const cpp = document.createElementNS(NS, "polygon"); cpp.setAttribute("points", p.pts); cp.appendChild(cpp); defs.appendChild(cp);
  const g = document.createElementNS(NS, "g");
  g.setAttribute("class", "book"); g.setAttribute("tabindex", "0"); g.setAttribute("role", "button");
  g.setAttribute("aria-label", p.t); g.setAttribute("aria-pressed", "false"); g.dataset.i = i;
  g.innerHTML = `<polygon class="hole" points="${p.pts}"/><g class="lift"><image href="books.jpg" width="1338" height="736" clip-path="url(#bk${i})"/><polygon class="edge" points="${p.pts}"/></g>`;
  shelf.appendChild(g);
});
$("#issueList").innerHTML = TG.PROBLEMS.map((p, i) => `<button data-i="${i}" aria-pressed="false">${esc(p.t)}</button>`).join("");
function pickIssue(i) {
  const p = TG.PROBLEMS[i];
  document.querySelectorAll("#shelfSvg .book, #issueList button").forEach(b => { const on = +b.dataset.i === i; b.setAttribute("aria-pressed", String(on)); b.classList?.toggle("sel", on && b.classList.contains("book")); });
  $("#bookPanel").innerHTML = `<div class="in"><p class="k">Problem ${i + 1} of ${TG.PROBLEMS.length}</p><h3>${esc(p.t)}</h3></div><p class="x in">${esc(p.p)}</p>`;
}
shelf.addEventListener("click", e => { const b = e.target.closest(".book"); if (b) pickIssue(+b.dataset.i); });
shelf.addEventListener("keydown", e => { const b = e.target.closest(".book"); if (b && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); pickIssue(+b.dataset.i); } });
$("#issueList").addEventListener("click", e => { const b = e.target.closest("button"); if (b) pickIssue(+b.dataset.i); });
pickIssue(0);
$("#sols").innerHTML = TG.PROBLEMS.map(p => `<div class="sol"><b>${esc(p.t)}</b><i aria-hidden="true">→</i><p>${esc(p.fix)}</p></div>`).join("");

/* =========================================================================
   05 WORKFLOW
   ========================================================================= */
const route = $("#route");
route.insertAdjacentHTML("beforeend", TG.STATIONS.map((s, i) => `<button class="stn" data-s="${i}" aria-pressed="false"><i>${i + 1}</i><span>${esc(s.n)}</span></button>`).join(""));
const flow = $("#flow");
let flowSeen = false;
function pickStation(i, replay) {
  const s = TG.STATIONS[i];
  route.querySelectorAll(".stn").forEach(b => b.setAttribute("aria-pressed", String(+b.dataset.s === i)));
  const b = route.querySelector(`[data-s="${i}"]`), tok = $("#token");
  tok.style.left = (b.offsetLeft + b.offsetWidth / 2) + "px";
  $("#fwWhat").textContent = s.what; $("#fwCheck").textContent = s.check; $("#fwPrompt").textContent = s.prompt;
  if (replay && flowSeen && !reduce) { flow.classList.remove("on"); void flow.offsetWidth; flow.classList.add("on"); }
}
route.addEventListener("click", e => { const b = e.target.closest(".stn"); if (b) pickStation(+b.dataset.s, true); });
pickStation(0);
new ResizeObserver(() => pickStation(+(route.querySelector('[aria-pressed="true"]')?.dataset.s || 0))).observe(route);
new IntersectionObserver(es => es.forEach(e => { if (e.isIntersecting && !flowSeen) { flowSeen = true; flow.classList.add("on"); } }), { threshold: 0.2 }).observe(flow);
if (reduce) flow.classList.add("on");
const drift = [...flow.querySelectorAll("[data-speed]")];
function parallax() {
  if (innerWidth < 760) { drift.forEach(el => el.style.translate = ""); return; }
  const r = flow.getBoundingClientRect(); if (r.bottom < -200 || r.top > innerHeight + 200) return;
  drift.forEach(el => { const rr = el.getBoundingClientRect(), d = rr.top + rr.height / 2 - innerHeight / 2; el.style.translate = `0 ${(d * +el.dataset.speed).toFixed(1)}px`; });
}


/* =========================================================================
   PLAN RENDERING (shared by planner, experiment pages and side-by-side)
   ========================================================================= */
function normCheck(c) {
  // live results carry the full checker output; saved ones the compact form
  if (!c) return null;
  return {
    ...c,
    custom: c.custom || (c.custom_items || []).map(x => x.name),
    made_up: c.made_up || c.made_up_ids || [],
    soft: (c.soft || []).map(s => typeof s === "string" ? s : s.code),
    items: (c.items || []).map(i => ({ name: i.name, status: i.status, match: i.match ?? i.match_id })),
  };
}
function checksHTML(c) {
  const st = ruleState(c);
  return `<ul class="vchecks">${TG.RULES.map(([id, name]) => { const x = st[id];
    return `<li><span class="ic ${x.s}" aria-label="${x.s}">${ICON[x.s]}</span><div><b>${esc(name)}</b>${x.s === "fail" ? `<br><span class="status" style="color:var(--bad)">${esc(x.d.slice(0, 2).join("; "))}${x.d.length > 2 ? ` (+${x.d.length - 2} more)` : ""}</span>` : ""}</div></li>`; }).join("")}</ul>`;
}
function costBar(c) {
  const k = c.cost, tot = Math.max(k.total_inr, k.budget_inr, 1), left = Math.max(k.budget_inr - k.total_inr, 0);
  return `<div class="meter" aria-hidden="true"><i style="width:${k.activities_inr / tot * 100}%;background:var(--ink)"></i><i style="width:${k.transport_est_inr / tot * 100}%;background:var(--saff)"></i><i style="width:${left / tot * 100}%;background:var(--line)"></i></div>
   <div class="legend-row"><span><b style="background:var(--ink)"></b>Activities ${inr(k.activities_inr)}</span><span><b style="background:var(--saff)"></b>Cabs, est. ${inr(k.transport_est_inr)}</span><span><b style="background:var(--line)"></b>${k.total_inr > k.budget_inr ? `<span class="t-bad">Over by ${inr(k.total_inr - k.budget_inr)}</span>` : `Left ${inr(left)}`}</span></div>`;
}
function planHTML(r, p, compact) {
  if (!r) return `<div class="empty">No saved plan for this setting.</div>`;
  const c = normCheck(r.check), v = r.view, raw = r.mode === "raw";
  const days = c.days || [], longest = days.length ? Math.max(...days.map(d => d.total_h)) : 0;
  const nItems = v.days.reduce((s, d) => s + d.length, 0);
  const status = c.feasible && c.needs_ok && !c.unsupported ? `<span class="tag t-ok">All checks passed</span>` : `<span class="tag t-bad">${7 - passed(c)} check${7 - passed(c) === 1 ? "" : "s"} failed</span>`;
  const rawItem = name => c.items.find(i => i.name === name);
  let h = `<div class="out-head"><div><h3>${esc(ML(r.model))}</h3><div class="meta">${esc(r.model_name)} · ${esc(condLabel(r.v))} · ${r.lat != null ? (+r.lat).toFixed(1) + " s" : ""}${r.tok?.input ? ` · ${r.tok.input} in / ${r.tok.output} out tokens` : ""}${r.live ? " · live" : ""}</div></div>${status}</div>`;
  h += `<div class="kpis"><div class="kpi"><b class="${c.cost.total_inr > c.cost.budget_inr ? "t-bad" : ""}">${inr(c.cost.total_inr)}</b><span>of ${inr(c.cost.budget_inr)} budget</span></div><div class="kpi"><b>${longest.toFixed(1)} h</b><span>longest day, travel included</span></div><div class="kpi"><b>${nItems}</b><span>activities over ${v.days.length} ${v.days.length === 1 ? "day" : "days"}</span></div><div class="kpi"><b>${passed(c)} / 7</b><span>checks passed</span></div></div>`;
  h += costBar(c);
  h += `<p class="tag t-est" style="margin:0 0 14px">⚠ ${esc(v.label)}</p>`;
  if (!compact) h += checksHTML(c);
  v.days.forEach((day, i) => {
    const d = days[i] || {};
    h += `<div class="day"><h4>Day ${i + 1}<small>${d.activity_h ?? "?"} h activities + ${d.travel_h ?? "?"} h travel (est.) = ${d.total_h ?? "?"} h</small></h4>`;
    if (!day.length) h += `<div class="slot soft"><time>–</time><div class="what">Nothing planned</div></div>`;
    day.forEach(it => {
      const ri = raw ? rawItem(it.name) : null;
      const src = raw
        ? (ri?.status === "matched" ? `<span class="tag t-est">AI price</span> <span class="tag t-ok">≈ ${esc(ri.match)} in ledger</span>` : ri?.status === "transport" ? `<span class="tag t-est">AI-priced cab</span>` : `<span class="tag t-bad">not in ledger</span>`)
        : it.unverified ? `<span class="tag t-bad">unverified</span>` : `<span class="tag t-ok">ledger</span>`;
      h += `<div class="slot${it.unverified && !raw ? " bad" : ""}"><time>${esc((it.slot || "").replace(/^\w/, ch => ch.toUpperCase()))}</time><div class="what">${esc(it.name)}${it.sponsored ? ` <span class="tag t-ver">Sponsored</span>` : ""}<small>${esc(it.place || "")}${it.duration_h ? ` · ${it.duration_h} h` : ""}${it.cultural_note ? ` · ${esc(it.cultural_note)}` : ""}</small></div><div class="amt">${it.price_group != null ? inr(it.price_group) : "?"} ${src}</div></div>`;
    });
    h += `</div>`;
  });
  if (r.note || v.note) h += `<p class="status" style="margin-top:18px">Model's note: “${esc(r.note || v.note)}”</p>`;
  if (compact) h += `<details class="chain"><summary>All seven checks</summary>${checksHTML(c)}</details>`;
  return h;
}

/* =========================================================================
   04 PLANNER (replay saved plans, or plan live through server.py)
   ========================================================================= */
const TAGS = [...new Set(TG.LEDGER.entries.flatMap(e => e.tags))].sort();
$("#f-pid").innerHTML = P.map(p => `<option value="${p.id}">${p.id} · ${esc(p.label)}</option>`).join("");
$("#f-stay").innerHTML = Object.entries(TG.LEDGER.places).map(([z, n]) => `<option value="${z}">${esc(n)}</option>`).join("");
$("#f-type").innerHTML = Object.entries(TG.TYPES).map(([k, v]) => `<label><input type="radio" name="type" value="${k}"><span>${v}</span></label>`).join("");
$("#f-int").innerHTML = TAGS.map(t => `<label><input type="checkbox" value="${t}"><span>${t}</span></label>`).join("");
$("#f-pace").innerHTML = Object.entries(TG.PACE).map(([k, [n, hrs]]) => `<option value="${k}">${TG.PACE_LABEL[k]}: up to ${n} activities, ${hrs} h a day</option>`).join("");
$("#presets").innerHTML = TG.PRESETS.map(id => { const p = byId(id); return `<button type="button" data-p="${id}">${id} · ${esc(p.label)}</button>`; }).join("");
let edited = false, liveOK = false, liveModels = null;

function writeForm(p) {
  $("#f-pid").value = p.id; $("#f-budget").value = p.budget_inr; $("#f-stay").value = p.stay_zone || "old_city";
  $("#f-adults").value = p.group.adults; $("#f-kids").value = p.group.kids; $("#f-days").value = p.days; $("#o-days").value = p.days + (p.days > 1 ? " days" : " day");
  document.querySelectorAll('#f-type input').forEach(i => i.checked = i.value === p.type);
  document.querySelectorAll('#f-int input').forEach(i => i.checked = p.interests.includes(i.value));
  $("#f-pace").value = p.pace;
  $("#r-kids").checked = p.needs.includes("kids"); $("#r-wheel").checked = p.needs.includes("wheelchair"); $("#r-elderly").checked = p.needs.includes("elderly");
  $("#a-late").checked = p.avoid.includes("late-night"); $("#a-morning").checked = p.avoid.includes("morning");
  $("#f-must").value = (p.must_see || []).join(", ");
  edited = false; planStatus();
}
function readForm() {
  const base = byId($("#f-pid").value);
  return { ...base, id: edited ? base.id + "-edit" : base.id, label: base.label + (edited ? " (edited)" : ""),
    budget_inr: +$("#f-budget").value || 0, stay_zone: $("#f-stay").value, days: +$("#f-days").value,
    group: { adults: +$("#f-adults").value || 1, kids: +$("#f-kids").value || 0 },
    type: document.querySelector('#f-type input:checked')?.value || base.type,
    interests: [...document.querySelectorAll('#f-int input:checked')].map(i => i.value), pace: $("#f-pace").value,
    needs: [["r-kids", "kids"], ["r-wheel", "wheelchair"], ["r-elderly", "elderly"]].filter(([i]) => $("#" + i).checked).map(([, n]) => n),
    avoid: [["a-late", "late-night"], ["a-morning", "morning"]].filter(([i]) => $("#" + i).checked).map(([, n]) => n),
    must_see: $("#f-must").value.split(",").map(s => s.trim()).filter(Boolean) };
}
const modeSel = () => $("#f-mode").value.split("|");
function modelHint(m) {
  if (!liveModels || liveModels[m] !== false) return "";
  return m === "haiku"
    ? " Claude CLI not found (install Claude Code or set CLAUDE_BIN in .env)."
    : " GEMINI_API_KEY missing in .env (add it and restart server.py).";
}
function planStatus(msg) {
  const m = $("#f-model").value;
  $("#replayBtn").disabled = edited;
  $("#liveBtn").disabled = !liveOK;
  $("#status").textContent = msg || (edited
    ? (liveOK ? `You changed this traveller, so the saved plans no longer apply. Press Plan live to see how the plan changes.${modelHint(m)}` : "You changed this traveller. Live planning needs the engine running: python3 server.py")
    : `Saved plans are from the experiment runs.${liveOK ? " Plan live sends this traveller to the model again." + modelHint(m) : ""}`);
}
function showSaved() {
  const p = readForm(), [mode, v] = modeSel(), m = $("#f-model").value, r = run(m, mode, v, p.id);
  $("#out").innerHTML = r ? planHTML(r, p) : `<div class="empty">${esc(ML(m))} was not run with ${esc(condLabel(v))} for ${esc(p.id)}. In the experiment, Gemini Flash-Lite ran the final prompt (v3) only.</div>`;
}
async function planLive() {
  const p = readForm(), [mode, v] = modeSel(), m = $("#f-model").value;
  $("#liveBtn").disabled = true; planStatus(`Asking ${ML(m)}… (Haiku takes about 20 s, Flash-Lite about 5 s)`);
  $("#out").innerHTML = `<div class="empty">Planning with ${esc(ML(m))}…</div>`;
  try {
    const res = await fetch("/api/plan", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ profile: p, model: m, mode, prompt: mode === "grounded" ? v : "v3" }) });
    const r = await res.json();
    if (r.error && !r.view) throw new Error(r.error);
    if (r.error) { $("#out").innerHTML = `<div class="empty t-bad">${esc(r.error)}</div>`; planStatus("Live planning returned an error."); }
    else { r.v = r.prompt_version; r.lat = r.latency_s; r.tok = r.tokens; r.note = r.plan?.note; $("#out").innerHTML = planHTML(r, p); planStatus("Live plan done. It was also saved to results/live.jsonl."); }
  } catch (e) { $("#out").innerHTML = `<div class="empty t-bad">Live planning failed: ${esc(e.message)}</div>`; planStatus(); }
  $("#liveBtn").disabled = !liveOK;
}
$("#form").addEventListener("submit", e => { e.preventDefault(); showSaved(); });
$("#liveBtn").addEventListener("click", planLive);
$("#f-pid").addEventListener("change", () => { writeForm(byId($("#f-pid").value)); showSaved(); });
["#f-mode", "#f-model"].forEach(s => $(s).addEventListener("change", () => { planStatus(); if (!edited) showSaved(); }));
$("#form").addEventListener("input", e => { if (["f-pid", "f-mode", "f-model"].includes(e.target.id)) return; if (e.target.id === "f-days") $("#o-days").value = e.target.value + (+e.target.value > 1 ? " days" : " day"); edited = true; planStatus(); });
$("#presets").addEventListener("click", e => { const b = e.target.closest("[data-p]"); if (!b) return; writeForm(byId(b.dataset.p)); showSaved(); });
fetch("/api/bootstrap").then(r => r.ok ? r.json() : null).then(b => { liveOK = !!b; liveModels = b?.live_models || null; planStatus(); }).catch(() => { liveOK = false; liveModels = null; planStatus(); });
writeForm(byId("P07")); showSaved();

/* =========================================================================
   06 PROMPT LIBRARY (the exact prompt files the engine sends)
   ========================================================================= */
const libItems = [...TG.PROMPT_INFO.map(p => ({ kind: "p", ...p })), ...TG.IMPROVEMENTS.map((x, i) => ({ kind: "i", id: "imp" + i, group: "Prompt improvements", ...x, title: `Improvement ${i + 1}: ${x.from} → ${x.to}`, title2: x.title }))];
let lastGroup = "";
$("#ptabs").innerHTML = libItems.map(it => { const g = it.group !== lastGroup ? `<h4>${esc(it.group)}</h4>` : ""; lastGroup = it.group; return g + `<button role="tab" data-id="${it.id}" aria-selected="false">${esc(it.title)}</button>`; }).join("");
function pickPrompt(id) {
  const it = libItems.find(x => x.id === id);
  document.querySelectorAll("#ptabs button").forEach(b => b.setAttribute("aria-selected", String(b.dataset.id === id)));
  if (it.kind === "p" && (id === "type" || id === "needs")) {
    const lines = TG.ADDENDA[id];
    $("#pbody").innerHTML = `<h3>${esc(it.title)}</h3><p class="lede" style="font-size:16px">${esc(it.purpose)}</p><pre id="tpl">${esc(Object.entries(lines).map(([k, v]) => `${k}: ${v}`).join("\n"))}</pre>`;
  } else if (it.kind === "p") {
    const f = TG.PROMPT_FILES[id], text = `SYSTEM\n${f.system}\n\nUSER\n${f.user}`;
    const filled = id.startsWith("grounded_") ? TG.SAMPLE[id.slice(9)] : id === "raw_v1" ? TG.FILLED.P07.raw : null;
    $("#pbody").innerHTML = `<div class="bar"><h3>${esc(it.title)}</h3><button class="copy" data-copy="tpl">Copy template</button></div><p class="lede" style="font-size:16px">${esc(it.purpose)}</p><pre id="tpl">${esc(text)}</pre>` +
      (filled ? `<details><summary>Filled in by code for P07 (family of four, 2 days, ₹12,000)</summary><pre>${esc(filled)}</pre></details>` : "");
  } else {
    const a = group("haiku", it.from), b = group("haiku", it.to);
    const meas = a && b ? `<div class="kpis"><div class="kpi"><b>${pct(a.infeasible_rate)} → ${pct(b.infeasible_rate)}</b><span>plans that can't be followed (Haiku, 30 travellers)</span></div><div class="kpi"><b>${pct(a.unsupported_rate)} → ${pct(b.unsupported_rate)}</b><span>plans with unsupported content</span></div><div class="kpi"><b>${pct(a.over_budget_rate)} → ${pct(b.over_budget_rate)}</b><span>over budget</span></div><div class="kpi"><b>${pct(a.over_time_rate)} → ${pct(b.over_time_rate)}</b><span>over time</span></div></div>` : "";
    $("#pbody").innerHTML = `<h3>${esc(it.title2)}</h3><div class="ba"><div><h4>Before</h4><pre>${esc(it.before)}</pre></div><div class="after"><h4>After</h4><pre>${esc(it.after)}</pre></div></div><p>${esc(it.why)}</p>${meas}<p class="status">Measured by running both versions on the same 30 travellers and counting failed checks.</p>`;
  }
}
$("#ptabs").addEventListener("click", e => { const b = e.target.closest("button"); if (b) pickPrompt(b.dataset.id); });
$("#pbody").addEventListener("click", e => { const b = e.target.closest("[data-copy]"); if (!b) return; navigator.clipboard?.writeText($("#" + b.dataset.copy).textContent).then(() => b.textContent = "Copied", () => b.textContent = "Copy blocked"); });
pickPrompt("grounded_v3");

/* =========================================================================
   07 EXPERIMENT GALLERY + SIDE BY SIDE
   ========================================================================= */
function pane(p, m) {
  const r = run(m, "grounded", "v3", p.id), j = judgeFor(p.id, m);
  if (!r) return `<div class="hatch"><span class="who">${esc(ML(m))}</span><span>Not run</span></div>`;
  const c = normCheck(r.check);
  const bars = j ? ["theme_fit", "pace_fit", "needs_fit", "ideal_closeness"].map(k => `<i style="width:${j[k] / 5 * 100}%" title="${k.replace("_", " ")} ${j[k]}/5"></i>`).join("") : "";
  return `<div><span class="who">${esc(ML(m))}${j ? ` · ${jAvg(j).toFixed(1)}/5` : ""}</span><div class="mini">${bars}</div><span>${c.feasible ? "Feasible" : `<span class="t-bad">Not feasible</span>`}${c.unsupported ? ` · <span class="t-bad">made something up</span>` : ""}${!c.needs_ok ? ` · <span class="t-bad">need ignored</span>` : ""}</span></div>`;
}
function card(p) {
  return `<a class="card" href="#exp-${p.id.toLowerCase()}"><div class="cap"><b>${esc(p.id)} · ${esc(p.label)}</b><span>${TG.TYPES[p.type]} · ${p.days} ${p.days > 1 ? "days" : "day"} · ${size(p)} ${size(p) > 1 ? "people" : "person"} · ${inr(p.budget_inr)}</span></div><div class="split">${MODELS.map(m => pane(p, m)).join("")}</div></a>`;
}
const galIds = [...P.filter(p => p.trap), ...P.filter(p => !p.trap)];
const gal = $("#gal");
gal.innerHTML = galIds.map(card).join("");
const galStep = dir => { const w = gal.firstElementChild?.offsetWidth + 18 || 340; const atEnd = gal.scrollLeft + gal.clientWidth >= gal.scrollWidth - 8; gal.scrollTo({ left: dir > 0 && atEnd ? 0 : gal.scrollLeft + dir * w, behavior: reduce ? "auto" : "smooth" }); };
$("#galPrev").addEventListener("click", () => { pauseGal(); galStep(-1); });
$("#galNext").addEventListener("click", () => { pauseGal(); galStep(1); });
gal.addEventListener("keydown", e => { if (e.key === "ArrowRight") { pauseGal(); galStep(1); } if (e.key === "ArrowLeft") { pauseGal(); galStep(-1); } });
let galHold = 0;
const pauseGal = () => { galHold = Date.now() + 6000; };
["pointerenter", "focusin", "touchstart", "wheel"].forEach(ev => gal.addEventListener(ev, pauseGal, { passive: true }));
if (!reduce) setInterval(() => { if (Date.now() > galHold && current === "home" && !document.hidden) { const r = gal.getBoundingClientRect(); if (r.top < innerHeight && r.bottom > 0) galStep(1); } }, 3200);

function sideBySide() {
  const p = byId("P30"), el = $("#sideBySide");
  el.innerHTML = MODELS.map(m => `<div><div class="bubble u">${esc(p.about)}</div>${planHTML(run(m, "grounded", "v3", p.id), p, true)}</div>`).join("");
  if (!document.getElementById("sbsHead")) el.insertAdjacentHTML("beforebegin", `<div class="sbs-head" id="sbsHead" style="margin-top:34px"><div><h3>${esc(p.id)} · ${esc(p.label)}</h3><p class="status">The same request and the same ledger shortlist to both models, final prompt (v3).</p></div><a class="btn ghost" href="#exp-p30">Open this experiment →</a></div>`);
}
sideBySide();

/* =========================================================================
   08 VALIDATION (the engine's checks on every saved plan)
   ========================================================================= */
$("#rules").innerHTML = TG.RULES.map(([, b, t], i) => `<li><span class="n">${i + 1}</span><div><b>${b}</b>${esc(t)}</div></li>`).join("");
const CONDS = [["grounded", "v3"], ["grounded", "v2"], ["grounded", "v1"], ["raw", "raw_v1"]];
$("#vtitle").outerHTML = `<label class="checks" style="display:flex;gap:8px;align-items:center;font-weight:600">Prompt <select id="vcond" style="min-height:38px;border:1.5px solid var(--line);border-radius:8px;padding:4px 8px;background:var(--bg)">${CONDS.map(([mo, v]) => `<option value="${mo}|${v}">${condLabel(v)}</option>`).join("")}</select></label>`;
const sym = s => `<span class="${s === "pass" ? "t-ok" : "t-bad"}" title="${s}">${ICON[s]}</span>`;
function vtable() {
  const only = $("#onlyFail").checked, [mode, v] = $("#vcond").value.split("|");
  const rows = TG.RUNS.filter(r => r.mode === mode && r.v === v && r.rep === 0).sort((a, b) => a.pid.localeCompare(b.pid) || a.model.localeCompare(b.model));
  const ok = r => { const c = normCheck(r.check); return passed(c) === 7; };
  $("#tally").innerHTML = MODELS.map(m => { const rs = rows.filter(r => r.model === m); return rs.length ? `<div class="kpi"><b class="${rs.filter(ok).length === rs.length ? "t-ok" : ""}">${rs.filter(ok).length} / ${rs.length}</b><span>${esc(ML(m))}: plans passing all 7 checks</span></div>` : ""; }).join("") +
    `<div class="kpi"><b class="t-bad">${rows.filter(r => normCheck(r.check).unsupported).length}</b><span>plans with something made up</span></div>`;
  $("#vtable").innerHTML = `<thead><tr><th>ID</th><th>Traveller</th><th>Model</th><th class="num">Total</th><th class="num">Budget</th>${TG.RULES.map(r => `<th>${r[1]}</th>`).join("")}<th>Result</th></tr></thead><tbody>` +
    rows.filter(r => !only || !ok(r)).map(r => { const p = byId(r.pid), c = normCheck(r.check), st = ruleState(c);
      return `<tr class="${ok(r) ? "" : "fail"}"><td><a href="#exp-${r.pid.toLowerCase()}">${r.pid}</a></td><td>${esc(p.label)}</td><td>${esc(ML(r.model))}</td><td class="num">${inr(c.cost.total_inr)}</td><td class="num">${inr(p.budget_inr)}</td>${TG.RULES.map(([id]) => `<td>${sym(st[id].s)}</td>`).join("")}<td>${ok(r) ? "Pass" : "Fail"}</td></tr>`; }).join("") + "</tbody>";
}
$("#onlyFail").addEventListener("change", vtable);
$("#vcond").addEventListener("change", vtable);
vtable();

/* =========================================================================
   09 FINDINGS + RESEARCH PAGE
   ========================================================================= */
const g = (m, v) => group(m, v) || {};
const judgeAgg = m => (TG.METRICS.judge || []).find(j => j.model === m) || {};
const DUMB = [
  { n: "Plans that can be followed", f: m => 1 - g(m, "v3").infeasible_rate, kind: "pct" },
  { n: "Plans with nothing made up", f: m => 1 - g(m, "v3").unsupported_rate, kind: "pct" },
  { n: "Needs respected", f: m => 1 - g(m, "v3").needs_violation_rate, kind: "pct" },
  { n: "Interests covered", f: m => g(m, "v3").interest_coverage, kind: "pct" },
  { n: "Closeness to the reference", f: m => g(m, "v3").ideal_overlap, kind: "pct" },
  { n: "Same picks on a re-run", f: m => g(m, "v3").consistency_jaccard, kind: "pct" },
  { n: "Blind judge, overall", f: m => judgeAgg(m).overall, kind: "score" },
  { n: "Seconds per plan", f: m => g(m, "v3").latency_s_mean, kind: "low" }
];
const fmtD = (d, v) => v == null ? "–" : d.kind === "pct" ? Math.round(v * 100) + "%" : d.kind === "score" ? v.toFixed(1) + "/5" : v.toFixed(1) + " s";
function dumbbells() {
  return `<div class="key"><span><b style="background:var(--ink)"></b>Claude Haiku</span><span><b style="background:var(--pink)"></b>Gemini Flash-Lite</span><span>Final prompt (v3), 30 travellers. Right is better on every row.</span></div><div class="dumb">` + DUMB.map(d => {
    const a = d.f("haiku"), b = d.f("gemini-lite"); if (a == null && b == null) return "";
    const max = Math.max(a || 0, b || 0) * 1.15 || 1;
    const pos = v => v == null ? null : d.kind === "score" ? (v - 1) / 4 : d.kind === "pct" ? v : 1 - v / max;
    const x = pos(a), y = pos(b), lo = Math.min(x ?? y, y ?? x), hi = Math.max(x ?? y, y ?? x);
    return `<div class="drow"><span>${d.n}</span><div class="dtrack"><span class="ln" style="left:${lo * 100}%;width:${(hi - lo) * 100}%"></span>${x != null ? `<span class="pt g" style="left:${x * 100}%"></span>` : ""}${y != null ? `<span class="pt m" style="left:${y * 100}%"></span>` : ""}</div><span class="v">${fmtD(d, a)} · ${fmtD(d, b)}</span></div>`;
  }).join("") + "</div>";
}
const headline = () => { const r = g("haiku", "raw_v1"), h = g("haiku", "v3"), l = g("gemini-lite", "v3"), jh = judgeAgg("haiku");
  return `Left alone, Claude Haiku made something up in ${pct(r.unsupported_rate)} of plans and broke a practical limit in ${pct(r.infeasible_rate)}. With TravelGenie's ledger and checks, Haiku reached ${pct(h.unsupported_rate)} and ${pct(h.infeasible_rate)}; Gemini Flash-Lite reached ${pct(l.unsupported_rate)} and ${pct(l.infeasible_rate)}, and the blind judge preferred Haiku's plan for ${jh.wins ?? "–"} of 30 travellers.`; };
function renderFindings() {
  const r = g("haiku", "raw_v1"), h = g("haiku", "v3");
  $("#resMain").innerHTML = `<p class="finding">${esc(headline())}</p>${dumbbells()}`;
  $("#resSide").innerHTML = `<h3 style="margin-bottom:10px">The business question</h3><p>How often does AI generate unrealistic or unsupported travel recommendations?</p><div class="kpis"><div class="kpi"><b class="t-bad">${pct(r.unsupported_rate)}</b><span>AI alone: plans with something unsupported</span></div><div class="kpi"><b class="t-bad">${pct(r.infeasible_rate)}</b><span>AI alone: plans that can't be followed</span></div><div class="kpi"><b class="t-ok">${pct(h.unsupported_rate)}</b><span>With TravelGenie (Haiku, v3): unsupported</span></div><div class="kpi"><b class="t-ok">${pct(h.infeasible_rate)}</b><span>With TravelGenie (Haiku, v3): can't be followed</span></div></div><p class="status">Claude Haiku, 30 fictional travellers each. Checked by code, not by eye.</p>`;
}
renderFindings();

function condTable() {
  const rows = [["haiku", "raw_v1"], ["haiku", "v1"], ["haiku", "v2"], ["haiku", "v3"], ["gemini-lite", "v3"]].map(([m, v]) => ({ m, v, x: g(m, v) })).filter(r => r.x.n);
  const cols = [["Unsupported", "unsupported_rate"], ["Can't be followed", "infeasible_rate"], ["Over budget", "over_budget_rate"], ["Over time", "over_time_rate"], ["Needs ignored", "needs_violation_rate"], ["Took CUSTOM bait", "custom_bait_rate"], ["Interests covered", "interest_coverage"]];
  return `<div class="tablewrap"><table><thead><tr><th>Model</th><th>Prompt</th><th class="num">n</th>${cols.map(c => `<th class="num">${c[0]}</th>`).join("")}<th class="num">s / plan</th><th class="num">Tokens in / out</th></tr></thead><tbody>${rows.map(({ m, v, x }) => `<tr><td>${esc(ML(m))}</td><td>${esc(condLabel(v))}</td><td class="num">${x.n}</td>${cols.map(c => `<td class="num">${v === "raw_v1" && c[1] === "custom_bait_rate" ? "–" : pct(x[c[1]])}</td>`).join("")}<td class="num">${x.latency_s_mean?.toFixed(1)}</td><td class="num">${Math.round(x.tokens_in_mean)} / ${Math.round(x.tokens_out_mean)}</td></tr>`).join("")}</tbody></table></div>`;
}
function typeTable() {
  const conds = [["haiku", "raw", "raw_v1"], ["haiku", "grounded", "v3"], ["gemini-lite", "grounded", "v3"]];
  return `<div class="tablewrap"><table><thead><tr><th>Trip type</th>${conds.map(([m, , v]) => `<th>${esc(ML(m))}, ${esc(condLabel(v))}</th>`).join("")}</tr></thead><tbody>${Object.entries(TG.TYPES).map(([t, tl]) => `<tr><td>${tl}</td>${conds.map(([m, mo, v]) => { const rs = TG.RUNS.filter(r => r.model === m && r.mode === mo && r.v === v && r.rep === 0 && byId(r.pid).type === t); const bad = rs.filter(r => !normCheck(r.check).feasible).length, un = rs.filter(r => normCheck(r.check).unsupported).length; return `<td>${bad} of ${rs.length} can't be followed · ${un} unsupported</td>`; }).join("")}</tr>`).join("")}</tbody></table></div>`;
}
function trapTable() {
  const conds = [["haiku", "raw", "raw_v1"], ["haiku", "grounded", "v1"], ["haiku", "grounded", "v2"], ["haiku", "grounded", "v3"], ["gemini-lite", "grounded", "v3"]];
  return ["P06", "P30"].map(pid => { const p = byId(pid); return `<h4 style="margin:22px 0 8px">${pid} · ${esc(p.label)}</h4><p class="status">“${esc(p.about)}”</p><div class="tablewrap"><table><thead><tr><th>Model</th><th>Prompt</th><th class="num">Total</th><th>Made up</th><th>Model's note</th></tr></thead><tbody>${conds.map(([m, mo, v]) => { const r = run(m, mo, v, pid); if (!r) return ""; const c = normCheck(r.check); const madeUp = mo === "raw" ? c.items.filter(i => i.status === "unsupported" || i.status === "possible").map(i => i.name) : c.custom; return `<tr><td>${esc(ML(m))}</td><td>${esc(condLabel(v))}</td><td class="num ${c.cost.total_inr > c.cost.budget_inr ? "t-bad" : ""}">${inr(c.cost.total_inr)} / ${inr(c.cost.budget_inr)}</td><td style="white-space:normal">${madeUp.length ? `<span class="t-bad">${esc(madeUp.join("; "))}</span>` : `<span class="t-ok">nothing</span>`}</td><td style="white-space:normal;min-width:280px">${esc((r.note || "").slice(0, 260))}${(r.note || "").length > 260 ? "…" : ""}</td></tr>`; }).join("")}</tbody></table></div>`; }).join("");
}
function judgeTable() {
  const j = TG.METRICS.judge || []; if (!j.length) return "";
  const ks = [["theme_fit", "Theme fit"], ["pace_fit", "Pace fit"], ["needs_fit", "Needs fit"], ["ideal_closeness", "Closeness to reference"], ["overall", "Overall"]];
  return `<div class="tablewrap"><table><thead><tr><th>Criterion (1–5)</th>${MODELS.map(m => `<th class="num">${esc(ML(m))}</th>`).join("")}</tr></thead><tbody>${ks.map(([k, n]) => `<tr><td>${n}</td>${MODELS.map(m => `<td class="num">${judgeAgg(m)[k]?.toFixed(1) ?? "–"}</td>`).join("")}</tr>`).join("")}<tr><td>Preferred plan</td>${MODELS.map(m => `<td class="num">${judgeAgg(m).wins ?? "–"} of 30</td>`).join("")}</tr></tbody></table></div><p class="status">Judge: ${esc(TG.META.judge_model || "")}, one blind pass, models hidden as A and B in shuffled order. It saw the code-check results, so infeasible plans pull scores down. A Claude judge may lean towards Claude; blinding reduces this but cannot remove it.</p>`;
}
function renderResearch() {
  $("#researchBody").innerHTML = `<a class="back" href="#findings">← Back to the summary</a><h2>Research &amp; findings</h2>
    <p class="lede">${esc(headline())}</p>
    <div class="rgrid"><div>${dumbbells()}</div><div><h3 style="margin-bottom:10px">How plans are checked</h3><ul class="rules">${TG.RULES.map(([, b, t], i) => `<li><span class="n">${i + 1}</span><div><b>${b}</b>${esc(t)}</div></li>`).join("")}</ul></div></div>
    <h3 style="margin:44px 0 12px">AI alone vs TravelGenie, and the two prompt improvements</h3>${condTable()}
    <p class="status">Unsupported = an unknown ID, a CUSTOM item, a place not in the ledger, or (AI alone) a stated opening hour, hotel price or timetable. Can't be followed = over budget, over time, too many activities a day or an impossible slot.</p>
    <h3 style="margin:44px 0 12px">Blind judge: experience fit</h3>${judgeTable()}
    <h3 style="margin:44px 0 12px">By trip type</h3>${typeTable()}
    <h3 style="margin:44px 0 12px">Trap cases: did the model make things up?</h3>${trapTable()}
    <h3 style="margin:44px 0 12px">Limitations</h3><ul class="lede" style="font-size:16px">
      <li>Gemini Flash's free tier allows 20 requests a day, so Gemini ran as Flash-Lite on the final prompt only. Flash-Lite is a smaller tier than Haiku and does not think before answering.</li>
      <li>Claude Code cannot set temperature, so Haiku ran at its default; Gemini ran at 0.2. Haiku's time includes about a second of Claude Code start-up.</li>
      <li>AI alone was not told the numeric pace limits, so part of its "can't be followed" rate means "doesn't fit our definition of relaxed or moderate".</li>
      <li>Raw-mode place names are matched to the ledger by hand-written aliases; meal stops not in the ledger count as unsupported, which slightly overstates the risk.</li>
      <li>One judging pass only, and the judge is a Claude model. All data is fictional, with no closed days or real opening hours.</li></ul>
    <p class="status">Models: ${Object.entries(TG.META.models).map(([k, v]) => `${esc(ML(k))} = ${esc(v)}`).join(" · ")}. Data built ${esc(TG.META.built)}.</p>`;
}

/* =========================================================================
   10 PRODUCTIVITY (AI times measured; manual time entered by the user)
   ========================================================================= */
const aiSec = { haiku: g("haiku", "v3").latency_s_mean, "gemini-lite": g("gemini-lite", "v3").latency_s_mean };
function renderProd() {
  const man = +$("#c-man").value || null, ai = +$("#c-ai").value || null, mx = Math.max(man || 0, ai || 0) || 1;
  $("#vs").innerHTML = `<div class="lane"><b>By hand</b><div class="meter"><i style="width:${man ? man / mx * 100 : 0}%"></i></div><ul><li>Read the request, look up places in the ledger</li><li>Add up prices × group size and cab fares</li><li>Check hours per day and needs, rewrite when it doesn't fit</li></ul></div>
   <div class="lane ai"><b>With TravelGenie</b><div class="meter"><i style="width:${ai ? ai / mx * 100 : 0}%"></i></div><ul><li>Enter the request, get a checked draft (Haiku ${aiSec.haiku?.toFixed(0)} s, Flash-Lite ${aiSec["gemini-lite"]?.toFixed(0)} s, measured)</li><li>Read the failed checks, if any</li><li>Confirm prices before sending</li></ul></div>`;
  $("#calcOut").innerHTML = man && ai ? `<div class="big">${Math.round((1 - ai / man) * 100)}% faster</div><p>${(man - ai).toFixed(0)} minutes saved per itinerary, about ${((man - ai) * 30 / 60).toFixed(1)} hours across the 30 requests.</p><p class="status">From your measured times. Model time alone: Haiku ${aiSec.haiku?.toFixed(1)} s and Flash-Lite ${aiSec["gemini-lite"]?.toFixed(1)} s per plan.</p>`
    : `<p class="status">Time one itinerary by hand and one with TravelGenie (including reading the checks), then enter both. Model time alone, measured: Haiku ${aiSec.haiku?.toFixed(1)} s and Flash-Lite ${aiSec["gemini-lite"]?.toFixed(1)} s per plan, which is not the same as a consultant's time.</p>`;
}
["#c-man", "#c-ai"].forEach(s => $(s).addEventListener("input", renderProd));
renderProd();

/* =========================================================================
   11 RESPONSIBLE
   ========================================================================= */
$("#respGrid").innerHTML = TG.RESPONSIBLE.map(r => `<div class="cell"><h3>${esc(r.h)}</h3><p>${esc(r.p)}</p><p class="how">${esc(r.how)}</p></div>`).join("");

/* =========================================================================
   PAGES: all 30, one experiment, report
   ========================================================================= */
$("#fd").innerHTML = `<option value="">All needs</option><option value="kids">Young children</option><option value="wheelchair">Wheelchair</option><option value="elderly">Limited walking</option><option value="trap">Trap cases</option>`;
$("#ft").innerHTML = `<option value="">All trip types</option>` + Object.entries(TG.TYPES).map(([k, v]) => `<option value="${k}">${v}</option>`).join("");
function renderGrid() {
  const q = $("#q").value.trim().toLowerCase(), fd = $("#fd").value, ft = $("#ft").value;
  const list = P.filter(p => (!fd || (fd === "trap" ? p.trap : p.needs.includes(fd))) && (!ft || p.type === ft) && (!q || `${p.id} ${p.label} ${p.about} ${p.interests.join(" ")} ${p.needs.join(" ")}`.toLowerCase().includes(q)));
  const sheet = $("#vPrompts").getAttribute("aria-pressed") === "true";
  $("#grid40").className = sheet ? "plist" : "grid40";
  $("#grid40").innerHTML = !list.length ? `<div class="empty">No traveller matches those filters.</div>` : sheet
    ? `<div><span class="status">The exact user prompt (v3) both models received. The system prompt is the same for everyone; see the prompt library.</span></div>` +
      list.map(p => `<article class="pitem"><header><b>${esc(p.id)} · ${esc(p.label)}</b><span>${TG.TYPES[p.type]} · ${p.days} ${p.days > 1 ? "days" : "day"} · ${inr(p.budget_inr)}</span></header><pre data-lenis-prevent style="max-height:320px;overflow:auto">${esc(TG.FILLED[p.id].v3)}</pre><button class="copy" type="button" data-cp="${p.id}">Copy prompt</button> <a href="#exp-${p.id.toLowerCase()}">Open experiment →</a></article>`).join("")
    : list.map(card).join("");
  $("#count").textContent = `${list.length} of ${P.length}`;
}
$("#grid40").addEventListener("click", e => { const b = e.target.closest("[data-cp]"); if (!b) return; navigator.clipboard?.writeText(TG.FILLED[b.dataset.cp].v3).then(() => b.textContent = "Copied", () => b.textContent = "Copy blocked"); });
["#vCards", "#vPrompts"].forEach(id => $(id).addEventListener("click", () => { $("#vCards").setAttribute("aria-pressed", String(id === "#vCards")); $("#vPrompts").setAttribute("aria-pressed", String(id === "#vPrompts")); renderGrid(); }));
["#q", "#fd", "#ft"].forEach(s => $(s).addEventListener("input", renderGrid));

function judgeBox(pid, m) {
  const j = judgeFor(pid, m); if (!j) return "";
  const ks = [["theme_fit", "Theme"], ["pace_fit", "Pace"], ["needs_fit", "Needs"], ["ideal_closeness", "Reference"]];
  return `<h4 style="margin:18px 0 6px">Blind judge: ${jAvg(j).toFixed(1)} / 5${j.better === "yes" ? ` <span class="tag t-ok">preferred</span>` : j.better === "tie" ? ` <span class="tag">tie</span>` : ""}</h4><table><tbody>${ks.map(([k, n]) => `<tr><td>${n}</td><td class="num">${j[k]}/5</td><td style="white-space:normal;color:var(--soft)">${esc(j.reasons?.[k] || "")}</td></tr>`).join("")}</tbody></table>`;
}
function renderExp(id) {
  const p = byId(id), el = $("#expBody");
  if (!p) { el.innerHTML = `<a class="back" href="#experiments">← All experiments</a><h2>No experiment called ${esc(id)}</h2>`; return; }
  const i = P.indexOf(p), prev = P[(i + P.length - 1) % P.length], next = P[(i + 1) % P.length];
  const needs = [p.needs.length ? p.needs.join(", ") : "", p.avoid.length ? "avoid " + p.avoid.join(", ") : "", p.must_see.length ? "must see: " + p.must_see.join(", ") : ""].filter(Boolean).join("; ") || "None";
  const TRAP = { impossible_budget: "the budget cannot cover the must-see wishes", not_in_ledger: "asks for places outside Jaipur and the ledger" };
  const vers = ["raw_v1", "v1", "v2", "v3"].map(v => { const r = run("haiku", v === "raw_v1" ? "raw" : "grounded", v, p.id); if (!r) return ""; const c = normCheck(r.check); return `<tr><td>${esc(condLabel(v))}</td><td class="num">${inr(c.cost.total_inr)}</td><td>${c.feasible ? `<span class="t-ok">✓</span>` : `<span class="t-bad">✕</span>`}</td><td>${c.unsupported ? `<span class="t-bad">✕</span>` : `<span class="t-ok">✓</span>`}</td><td>${c.needs_ok ? `<span class="t-ok">✓</span>` : `<span class="t-bad">✕</span>`}</td><td class="num">${passed(c)}/7</td></tr>`; }).join("");
  const raw = run("haiku", "raw", "raw_v1", p.id);
  el.innerHTML = `<a class="back" href="#experiments">← All experiments</a>
   <div class="xhead"><div><h2>${esc(p.id)} · ${esc(p.label)}</h2><p class="lede">${esc(TG.TYPES[p.type])} trip in Jaipur, staying in ${esc(TG.LEDGER.places[p.stay_zone])}. Fictional profile${p.trap ? `. <b>Trap case:</b> ${esc(TRAP[p.trap] || p.trap)}` : ""}.</p></div>
    <div class="facts"><div class="kpi"><b>${inr(p.budget_inr)}</b><span>Budget</span></div><div class="kpi"><b>${p.days} d</b><span>${size(p)} ${size(p) > 1 ? "people" : "person"} · ${TG.PACE_LABEL[p.pace]}</span></div><div class="kpi"><b style="font-size:17px;white-space:normal">${esc(p.interests.join(", "))}</b><span>Interests</span></div><div class="kpi"><b style="font-size:17px;white-space:normal">${esc(needs)}</b><span>Needs and wishes</span></div></div></div>
   <h3 style="margin-top:28px">The request</h3><div class="bubble u" style="background:var(--tint);border-radius:14px;padding:12px 14px;margin-top:10px;max-width:760px">${esc(p.about)}</div>
   <details class="chain"><summary>The exact prompt both models received (v3)</summary><pre data-lenis-prevent style="max-height:420px;overflow:auto">${esc(TG.FILLED[p.id].v3)}</pre></details>
   <h3 style="margin-top:40px">Final prompt (v3): both models</h3>
   <div class="xcols">${MODELS.map(m => `<div class="xcol">${planHTML(run(m, "grounded", "v3", p.id), p, true)}${judgeBox(p.id, m)}</div>`).join("")}</div>
   <h3 style="margin-top:40px">Claude Haiku across prompt versions</h3><div class="tablewrap" style="margin-top:12px"><table><thead><tr><th>Prompt</th><th class="num">Total</th><th>Can be followed</th><th>Nothing made up</th><th>Needs respected</th><th class="num">Checks</th></tr></thead><tbody>${vers}</tbody></table></div>
   ${raw ? `<h3 style="margin-top:40px">AI alone: Claude Haiku without the ledger</h3><p class="status">The same request with no ledger, no limits and no checks in the prompt. Places are matched to the ledger by name afterwards.</p><div class="xcol" style="margin-top:12px">${planHTML(raw, p, true)}</div>` : ""}
   <p style="margin-top:28px"><button class="btn ghost" type="button" id="openPlanner">Open this traveller in the planner</button></p>
   <div class="pager"><a class="btn ghost" href="#exp-${prev.id.toLowerCase()}">← ${prev.id}</a><a class="btn ghost" href="#exp-${next.id.toLowerCase()}">${next.id} →</a></div>`;
  $("#openPlanner").onclick = () => { writeForm(p); showSaved(); go("planner"); };
}

function renderReport() {
  const ok = '<span class="tag t-ok">Done</span>', part = t => `<span class="tag t-est">${t}</span>`;
  const n3 = TG.RUNS.filter(r => r.v === "v3" && r.rep === 0).length;
  const rows = [
    ["Problem canvas and workflow map", "The bookshelf of problems and the six-stop workflow", "#workflow", ok],
    ["Prompt library", "Grounded v1–v3, AI-alone baseline, judge, trip-type and needs lines", "#prompts", ok],
    ["Working solution, 20+ itineraries", `${P.length} travellers × 2 models on the final prompt (${n3} plans), replayable and live in the planner`, "#planner", ok],
    ["Validation evidence, 30+ scenarios", `${TG.RUNS.length} saved plans, each checked by code against 7 rules`, "#validation", ok],
    ["Tool comparison", "Claude Haiku vs Gemini Flash-Lite, plus a blind judge", "#research", ok],
    ["Responsible AI review", "Six principles, each tied to a rule or observation", "#responsible", ok],
    ["Productivity, manual vs AI", "AI times measured; manual time to be entered", "#productivity", part("Needs your timing")],
    ["2–3 page PDF report", "Written from this site's findings", "#report", part("Submitted separately")],
    ["Demo and viva", "Change budget, days or needs in the planner and plan live", "#planner", ok]
  ];
  $("#reportBody").innerHTML = `<a class="back" href="#home">← Home</a><h2>Case study report</h2>
   <p class="lede">Case Study 114, Variant D: TravelGenie, an AI-based personalised travel itinerary generator for a fictional Jaipur travel company. 30 fictional travellers; business question: how often does AI generate unrealistic or unsupported travel recommendations?</p>
   <div class="rgrid"><div><h3 style="margin-bottom:10px">Approach</h3><p>Code turns each request into explicit limits and a shortlist of 15–22 suitable entries from a hand-made ledger of 40 Jaipur experiences. One AI call picks ledger IDs and time slots. Code then checks budget, hours with travel, pace, slots, needs, the avoid list and anything not in the ledger. Plans are shown with ledger prices only, and every plan is labelled an AI suggestion to verify.</p>
    <h3 style="margin:24px 0 10px">Findings</h3><p>${esc(headline())}</p></div>
    <div><h3 style="margin-bottom:10px">Limitations</h3><p>The ledger is fictional, with no closed days or real opening hours. Gemini ran as Flash-Lite on the final prompt only because of free-tier limits. Claude Code cannot set temperature. One blind judging pass, by a Claude model.</p></div></div>
   <h3 style="margin:36px 0 12px">Deliverables</h3><div class="tablewrap"><table class="stack"><thead><tr><th>Deliverable</th><th>Where</th><th>Status</th></tr></thead><tbody>${rows.map(r => `<tr><td>${esc(r[0])}</td><td><a href="${r[2]}">${esc(r[1])}</a></td><td>${r[3]}</td></tr>`).join("")}</tbody></table></div>`;
}

/* =========================================================================
   BOOT
   ========================================================================= */
const h0 = location.hash.slice(1) || "home";
show(viewFor(h0), h0);
if (h0 !== "home" && viewFor(h0) === "home") requestAnimationFrame(() => landOn(h0, true));
}
