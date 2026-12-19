/* 引语 · 实时推荐演示与模型研究
   由在线服务 (src/service.py) 提供 REST API; 无后端时页面仍可看, 只提示演示不可用。 */

const API = ""; // 同源: 服务直接托管本页

// 领域自定义配置持久化 (localStorage): {order:[领域名...], hidden:[被删领域名...]}
const DOMAINS_KEY = "lingxi_domains_cfg";

const state = { user: null, model: null, users: [], models: [], best: null, subcat: null, subcats: {}, searchItems: null,
  domainCfg: null, editingDomains: false, dragDomain: null };
const $ = (sel, root = document) => root.querySelector(sel);

// 复制文本: 优先异步剪贴板, 失败回退 execCommand (兼容各浏览器/非安全上下文)
function copyText(text) {
  if (navigator.clipboard && window.isSecureContext) {
    return navigator.clipboard.writeText(text).catch(() => fallbackCopy(text));
  }
  return Promise.resolve(fallbackCopy(text));
}
function fallbackCopy(text) {
  const ta = document.createElement("textarea");
  ta.value = text;
  ta.style.cssText = "position:fixed;top:-999px;opacity:0";
  document.body.appendChild(ta);
  ta.focus(); ta.select();
  let ok = false;
  try { ok = document.execCommand("copy"); } catch (_) { ok = false; }
  document.body.removeChild(ta);
  if (!ok) throw new Error("copy failed");
}

// 模型 id -> 友好名称 (不同领域的人也能看懂)
function modelName(id) {
  const m = state.models.find(x => x.id === id);
  return m ? m.name : id;
}

async function api(path) {
  const res = await fetch(API + path);
  if (!res.ok) throw new Error((await res.json().catch(() => ({}))).error || "API error");
  return res.json();
}

function esc(s) {
  return String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
}

/* ---------- 渲染: 推荐列表 ---------- */
function itemRow(item, rank, maxPop, expandable) {
  const tags = (item.tags || []).slice(0, 3).map(t => `<span class="rec__tag">${esc(t)}</span>`).join("");
  // 条 = 推荐强度(score, 0-1 已按 Top-K 归一化); 无 score 时回退到热度
  const base = item.score != null ? item.score : (item.popularity / (maxPop || 1));
  const pct = Math.round(Math.max(10, Math.min(100, base * 100)));
  const dataAttr = (expandable !== false && item.id != null) ? `data-id="${item.id}"` : "";
  return `<div class="rec__row" ${dataAttr} ${dataAttr ? 'title="点击查看提示词原文"' : ""}>
    <span class="rec__rank">${rank}</span>
    <div>
      <div class="rec__title">${esc(item.title)}</div>
      <div class="rec__tags">${tags}</div>
      <div class="rec__bar"><i style="width:${pct}%"></i></div>
      <div class="rec__expand" hidden></div>
    </div>
    <span class="rec__model">${esc(item.target_model)}</span>
  </div>`;
}

function renderResults(items, maxPop) {
  const box = $("#demo-results");
  if (!items || !items.length) {
    box.innerHTML = `<div class="rec__empty">没有推荐结果。</div>`;
    return;
  }
  box.innerHTML = items.map((it, i) => itemRow(it, i + 1, maxPop)).join("");
  bindExpand(box);
}

// 点击一行 -> 展开提示词原文 + 复制 (懒加载); 推荐区与搜索结果区共用
function bindExpand(box) {
  box.querySelectorAll(".rec__row[data-id]").forEach(row => {
    row.addEventListener("click", async (e) => {
      if (e.target.closest(".rec__copy")) return;
      const ex = row.querySelector(".rec__expand");
      const willOpen = ex.hidden;
      ex.hidden = !willOpen;
      if (willOpen && !ex.dataset.loaded) {
        ex.dataset.loaded = "1";
        ex.innerHTML = `<div class="rec__hint-load">正在加载提示词原文…</div>`;
        try {
          const d = await api(`/api/prompt?id=${row.dataset.id}`);
          const txt = d.content || "";
          ex.innerHTML = `<p class="rec__prompt-title">提示词原文 · 适合 ${esc(d.target_model || "通用")}</p>
            <pre class="rec__prompt-text">${esc(txt)}</pre>
            <button class="rec__copy">复制提示词</button>`;
          const btn = ex.querySelector(".rec__copy");
          btn.addEventListener("click", async (e2) => {
            e2.stopPropagation();
            try {
              await copyText(txt);
              btn.textContent = "已复制 ✓";
              setTimeout(() => btn.textContent = "复制提示词", 1600);
            } catch (_) { btn.textContent = "复制失败"; }
          });
        } catch (err) {
          ex.innerHTML = `<div class="rec__hint-load">原文加载失败，请刷新后重试。</div>`;
        }
      }
    });
  });
}

/* ---------- 渲染: 全文搜索 (内嵌进演示区推荐列) ---------- */
async function renderSearch(q) {
  const box = $("#demo-results"), title = $("#demo-head-title"), score = $("#demo-score"), back = $("#demo-back");
  if (!box) return;
  box.innerHTML = `<div class="rec__hint-load">正在搜索「${esc(q)}」…</div>`;
  try {
    const r = await api(`/api/search?q=${encodeURIComponent(q)}&k=10`);
    state.searchItems = r.items;
    if (title) title.textContent = "搜索结果";
    if (score) score.textContent = `${r.items.length} 条命中`;
    if (back) back.hidden = false;
    if (!r.items.length) {
      box.innerHTML = `<div class="rec__empty">没有找到包含「${esc(q)}」的提示词。换个词试试，比如「短视频」「小说」「分镜」。</div>`;
      return;
    }
    const maxPop = Math.max(...r.items.map(i => i.popularity || 0), 1);
    box.innerHTML = r.items.map((it, i) => itemRow(it, i + 1, maxPop, true)).join("");
    bindExpand(box);
  } catch (err) {
    box.innerHTML = `<div class="rec__empty">搜索失败，请确认服务在线。</div>`;
  }
}

// 退出搜索模式: 清空结果状态并恢复推荐区头部文案
function clearSearchMode() {
  state.searchItems = null;
  const title = $("#demo-head-title"), score = $("#demo-score"), back = $("#demo-back");
  if (title) title.textContent = "为你推荐的提示词";
  if (score) score.textContent = "Top 10";
  if (back) back.hidden = true;
}

function bindDemoSearch() {
  const form = $("#demo-search");
  if (!form) return;
  const input = $("#demo-search-input");
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const q = (input?.value || "").trim();
    if (!q) { clearSearchMode(); loadRecommend(); return; }
    renderSearch(q);
  });
  // 清空输入(如点搜索框的 × ) -> 恢复推荐
  if (input) input.addEventListener("input", () => {
    if (!input.value.trim()) { clearSearchMode(); loadRecommend(); }
  });
  const back = $("#demo-back");
  if (back) back.addEventListener("click", () => {
    if (input) input.value = "";
    clearSearchMode(); loadRecommend();
  });
  // 导航「搜索」点击后聚焦演示区搜索框
  const navSearch = document.querySelector('.nav__link[data-search]');
  if (navSearch) navSearch.addEventListener("click", () => {
    setTimeout(() => { const i = $("#demo-search-input"); if (i) i.focus(); }, 450);
  });
}

/* ---------- 领域自定义(持久化) ---------- */
function domainCfg() {
  if (!state.domainCfg) state.domainCfg = { order: null, hidden: [] };
  return state.domainCfg;
}
function loadDomainCfg() {
  try {
    const raw = localStorage.getItem(DOMAINS_KEY);
    if (raw) {
      const c = JSON.parse(raw);
      if (c && Array.isArray(c.order) && Array.isArray(c.hidden)) { state.domainCfg = c; return; }
    }
  } catch (_) {}
  state.domainCfg = { order: null, hidden: [] };
}
function saveDomainCfg() {
  try { localStorage.setItem(DOMAINS_KEY, JSON.stringify(domainCfg())); } catch (_) {}
}
function isCustomized() {
  const c = domainCfg();
  return !!(c.order && c.order.length) || !!(c.hidden && c.hidden.length);
}
function defaultDomains() {
  const seen = new Set();
  const out = [];
  for (const u of state.users) {
    const d = u.domain || u.username;
    if (d && !seen.has(d)) { seen.add(d); out.push(d); }
  }
  return out;
}
// 实际显示的领域列表: 默认顺序 - 被删的, 再按自定义 order 排序
function visibleDomains() {
  const def = defaultDomains();
  const c = domainCfg();
  const hidden = new Set(c.hidden || []);
  let list = def.filter(d => !hidden.has(d));
  if (c.order && c.order.length) {
    const rank = new Map(c.order.map((d, i) => [d, i]));
    list = list.slice().sort((a, b) => (rank.has(a) ? rank.get(a) : 999) - (rank.has(b) ? rank.get(b) : 999) || def.indexOf(a) - def.indexOf(b));
  }
  return list;
}
function domainRep(domain) { return state.users.find(u => (u.domain || u.username) === domain) || null; }
function deleteDomain(d) {
  const c = domainCfg();
  if (!c.hidden.includes(d)) c.hidden.push(d);
  if (c.order) c.order = c.order.filter(x => x !== d);
  saveDomainCfg(); renderUsers();
}
function reorderDomain(from, to) {
  const c = domainCfg();
  let order = (c.order && c.order.length) ? c.order.slice() : defaultDomains();
  const fi = order.indexOf(from), ti = order.indexOf(to);
  if (fi < 0 || ti < 0) return;
  order.splice(fi, 1);
  const nt = order.indexOf(to);
  const isLast = (nt === order.length - 1);
  order.splice(isLast ? order.length : nt, 0, from);
  c.order = order;
  saveDomainCfg(); renderUsers();
}
function resetDomains() {
  state.domainCfg = { order: null, hidden: [] };
  state.editingDomains = false;
  try { localStorage.removeItem(DOMAINS_KEY); } catch (_) {}
  renderUsers();
}
function enterDomainEdit() {
  state.editingDomains = true; renderUsers();
  setTimeout(() => {
    const onDoc = (e) => {
      if (e.target.closest("#demo-users") || e.target.closest("#demo-domains-reset")) return;
      exitDomainEdit();
      document.removeEventListener("click", onDoc, true);
    };
    document.addEventListener("click", onDoc, true);
  }, 10);
}
function exitDomainEdit() { state.editingDomains = false; renderUsers(); }
function updateDomainBar() {
  const hint = $("#demo-domains-hint");
  const reset = $("#demo-domains-reset");
  if (hint) {
    hint.textContent = state.editingDomains
      ? "编辑中：点 × 删除该领域，按住拖动排序，点别处完成"
      : (isCustomized() ? "已自定义顺序/隐藏，点「恢复默认」还原" : "");
  }
  if (reset) reset.hidden = false;   // 恢复默认按钮常驻下方
}
// 长按(600ms)进入管理; 拖动阈值内不触发
function bindLongPress(chip, onLong) {
  let timer = null, moved = false;
  chip.addEventListener("pointerdown", (e) => {
    if (e.button !== 0) return;
    moved = false; chip.dataset.lp = "";
    timer = setTimeout(() => { if (!moved) { chip.dataset.lp = "1"; onLong(); } }, 600);
  });
  chip.addEventListener("pointermove", () => { moved = true; });
  ["pointerup", "pointerleave", "pointercancel"].forEach(ev => chip.addEventListener(ev, () => {
    if (timer) { clearTimeout(timer); timer = null; }
  }));
}
function bindDragChip(chip, d) {
  chip.setAttribute("draggable", "true");
  chip.addEventListener("dragstart", (e) => {
    state.dragDomain = d; chip.classList.add("drag-over");
    try { e.dataTransfer.setData("text/plain", d); e.dataTransfer.effectAllowed = "move"; } catch (_) {}
  });
  chip.addEventListener("dragend", () => { state.dragDomain = null; clearDragOver(); });
  chip.addEventListener("dragover", (e) => { e.preventDefault(); chip.classList.add("drag-over"); });
  chip.addEventListener("dragleave", () => chip.classList.remove("drag-over"));
  chip.addEventListener("drop", (e) => {
    e.preventDefault(); chip.classList.remove("drag-over");
    const from = state.dragDomain;
    if (!from || from === d) return;
    reorderDomain(from, d);
  });
}
function clearDragOver() {
  document.querySelectorAll("#demo-users .rec__chip.drag-over").forEach(c => c.classList.remove("drag-over"));
}

/* ---------- 渲染: 完整演示 ---------- */
function renderUsers() {
  const box = $("#demo-users");
  if (!box) return;
  const edit = state.editingDomains;
  const domains = visibleDomains();
  box.classList.toggle("is-editing", edit);
  box.innerHTML = domains.map(d => {
    const u = domainRep(d);
    const on = u && u.id === state.user ? "is-on" : "";
    return `<button class="rec__chip ${on} ${edit ? "is-edit" : ""}" data-domain="${esc(d)}" data-user="${u ? u.id : ""}"
        title="${esc(d)}${edit ? " · 按住拖动排序" : " · 长按进入管理"}" ${edit ? 'draggable="true"' : ""}>
      <b>${esc(d)}</b>
      ${edit ? `<span class="rec__del" data-del="${esc(d)}" title="删除该领域">×</span>` : ""}
    </button>`;
  }).join("");
  box.querySelectorAll("[data-domain]").forEach(chip => {
    const d = chip.dataset.domain;
    if (edit) bindDragChip(chip, d);
    else bindLongPress(chip, enterDomainEdit);
    chip.addEventListener("click", (e) => {
      if (e.target.closest(".rec__del")) return;   // 删除徽标
      if (edit) return;                            // 编辑态点击不选领域
      if (chip.dataset.lp === "1") { chip.dataset.lp = ""; return; } // 长按后的点击忽略
      const uid = +chip.dataset.user;
      if (!uid) return;
      state.user = uid; state.subcat = null; renderUsers(); renderSubcats(); clearSearchMode(); loadRecommend(); renderHeroApp();
    });
    const del = chip.querySelector(".rec__del");
    if (del) del.addEventListener("click", (e) => { e.stopPropagation(); deleteDomain(d); });
  });
  updateDomainBar();
}

// 细分领域: 当前用户领域下的子标签, 可再细化(如 影视娱乐 -> 短视频)
function renderSubcats() {
  const box = $("#demo-subcats");
  if (!box) return;
  const u = state.users.find(x => x.id === state.user);
  const domain = u && u.domain;
  const subs = (domain && state.subcats[domain]) || [];
  const chips = [`<button class="rec__chip ${state.subcat == null ? "is-on" : ""}" data-sub="">全部</button>`]
    .concat(subs.map(s => `<button class="rec__chip ${state.subcat === s ? "is-on" : ""}" data-sub="${esc(s)}">${esc(s)}</button>`));
  box.innerHTML = chips.join("");
  box.querySelectorAll("[data-sub]").forEach(b => b.addEventListener("click", () => {
    state.subcat = b.dataset.sub || null; renderSubcats(); clearSearchMode(); loadRecommend(); renderHeroApp();
  }));
}

function renderModels() {
  const box = $("#demo-models");
  box.innerHTML = state.models.map(m =>
    `<button class="rec__chip ${m.id === state.model ? "is-on" : ""}" data-model="${m.id}" title="${esc(m.desc||"")}">${esc(m.name)}${m.best ? " ★" : ""}</button>`).join("");
  box.querySelectorAll("[data-model]").forEach(b => b.addEventListener("click", () => {
    state.model = b.dataset.model; renderModels(); clearSearchMode(); loadRecommend(); renderHeroApp();
  }));
  const m = state.models.find(x => x.id === state.model);
  if ($("#demo-model-note")) $("#demo-model-note").textContent = m ? `${m.desc || m.name} · NDCG@10 ${m.ndcg10.toFixed(4)}` : "";
}

async function loadRecommend() {
  try {
    const sub = state.subcat ? `&subcat=${encodeURIComponent(state.subcat)}` : "";
    const r = await api(`/api/recommend?user_id=${state.user}&model=${state.model}&k=10${sub}`);
    const u = state.users.find(x => x.id === state.user);
    const maxPop = Math.max(...(r.items || []).map(i => i.popularity), 1);
    renderResults(r.items, maxPop);
    if ($("#demo-user-info")) {
      const cats = (u && u.categories || []).join("、") || "未设置";
      $("#demo-user-info").textContent = state.subcat ? `偏好：${cats} · 细分：${state.subcat}` : `偏好：${cats}`;
    }
    if ($("#demo-score")) $("#demo-score").textContent = `${modelName(r.model)} · ${state.subcat ? state.subcat + " · " : ""}Top 10`;
  } catch (e) {
    $("#demo-results").innerHTML = `<div class="rec__empty">演示需要在线服务：请用 <code>python src/service.py</code> 启动后访问。</div>`;
  }
}

/* ---------- 研究区: 模型对比 ---------- */
function renderResearch(models) {
  const bars = $("#research-bars");
  const tbody = $("#research-tbody");
  if (!bars || !tbody) return;
  const sorted = [...models].sort((a, b) => b.ndcg10 - a.ndcg10);
  const max = Math.max(...sorted.map(m => m.ndcg10));
  // 静止呈现, 不做滚动进入动画 (dealt moment 只留在演示窗口内)
  // sqrt 刻度: 让较短的条(0.009~0.04)也拉开差距, 不再挤成一团
  bars.innerHTML = sorted.map(m =>
    `<div class="bar-row ${m.best ? "is-best" : ""}">
       <span class="bar-name">${esc(m.name)}</span>
       <span class="bar-track"><span class="bar-fill" style="width:${Math.sqrt(m.ndcg10 / max) * 100}%"></span></span>
       <span class="bar-val">${m.ndcg10.toFixed(4)}</span>
     </div>`).join("");

  tbody.innerHTML = sorted.map(m =>
    `<tr class="${m.best ? "is-best" : ""}"><td>${esc(m.name)}</td>
      <td class="num">${m.precision10.toFixed(4)}</td><td class="num">${m.recall10.toFixed(4)}</td>
      <td class="num">${m.ndcg10.toFixed(4)}</td><td class="num">${m.hitrate10.toFixed(4)}</td>
      <td class="num">${m.map10.toFixed(4)}</td></tr>`).join("");
}

/* ---------- 英雄区窗口: 小型实时预览 ---------- */
async function renderHeroApp() {
  const host = $("#hero-app");
  if (!host) return;
  try {
    const sub = state.subcat ? `&subcat=${encodeURIComponent(state.subcat)}` : "";
    const r = await api(`/api/recommend?user_id=${state.user}&model=${state.model}&k=6${sub}`);
    const maxPop = Math.max(...(r.items || []).map(i => i.popularity), 1);
    const heroUsers = visibleDomains().map(d => domainRep(d)).filter(Boolean);
    const selU = state.users.find(u => u.id === state.user);
    const heroSubs = (selU && state.subcats[selU.domain] || []).slice(0, 4);
    host.innerHTML = `<div class="ui app hero-app" role="link" tabindex="0" aria-label="进入实时推荐演示"
        style="height:100%;cursor:pointer;position:relative"
        onclick="document.getElementById('demo')&&document.getElementById('demo').scrollIntoView({behavior:'smooth'})">
      <span class="hero-app__cta">进入实时推荐 →</span>
      <div class="app__pane app__pane--list" style="padding:20px 22px;display:flex;flex-direction:column;gap:12px">
        <p class="rec__label" style="font-size:11px">推荐模型</p>
        <div style="display:flex;gap:6px;flex-wrap:wrap">
          ${state.models.slice(0, 4).map(m => `<span class="rec__chip ${m.id === state.model ? "is-on" : ""}" style="font-size:11px;padding:6px 9px">${esc(m.name)}</span>`).join("")}
        </div>
        <p class="rec__label" style="font-size:11px;margin-top:8px">选择领域</p>
        <div style="display:flex;gap:6px;flex-wrap:wrap">
          ${heroUsers.slice(0, 6).map(u => `<span class="rec__chip ${u.id === state.user ? "is-on" : ""}" style="font-size:11px;padding:6px 9px">${esc(u.domain || u.username)}</span>`).join("")}
        </div>
        ${heroSubs.length ? `<p class="rec__label" style="font-size:11px;margin-top:8px">细分领域</p>
        <div style="display:flex;gap:6px;flex-wrap:wrap">
          <span class="rec__chip ${state.subcat == null ? "is-on" : ""}" style="font-size:11px;padding:6px 9px">全部</span>
          ${heroSubs.map(s => `<span class="rec__chip ${state.subcat === s ? "is-on" : ""}" style="font-size:11px;padding:6px 9px">${esc(s)}</span>`).join("")}
        </div>` : ""}
        <div style="margin-top:auto"><p class="rec__meta">${esc(modelName(r.model))} · ${state.subcat ? esc(state.subcat) + " · " : ""}Top 6</p></div>
      </div>
      <div class="app__pane app__pane--open" style="padding:18px 20px">
        ${r.items.map((it, i) => itemRow(it, i + 1, maxPop, false)).join("")}
      </div>
    </div>`;
  } catch (e) {
    host.innerHTML = `<div class="ui app" style="height:100%;align-items:center;justify-content:center;color:var(--p-muted);font:400 14px/1.6 var(--font-text)">
      <div style="padding:24px">实时预览需在线服务：<code>python src/service.py</code></div></div>`;
  }
}

/* ---------- 启动 ---------- */
async function init() {
  try {
    const [users, models, cats, stats] = await Promise.all([
      api("/api/users?limit=56"), api("/api/models"), api("/api/categories").catch(() => ({ categories: {} })),
      api("/api/stats").catch(() => null)
    ]);
    state.users = users.users;
    state.models = models.models;
    state.subcats = cats.categories || {};
    state.best = models.best;
    state.user = state.users[0] ? state.users[0].id : 1;
    state.model = state.best || (state.models[0] && state.models[0].id);
    loadDomainCfg();   // 恢复用户自定义的领域顺序/隐藏
    // 若默认用户的领域已被隐藏, 改选第一个可见领域
    const curU = state.users.find(u => u.id === state.user);
    if (curU) {
      const d = curU.domain || curU.username;
      if (!visibleDomains().includes(d)) { const rep = domainRep(visibleDomains()[0]); if (rep) state.user = rep.id; }
    }
    renderUsers(); renderSubcats(); renderModels(); renderResearch(state.models);
    bindDemoSearch();
    const ds = stats && stats.dataset;
    if ($("#demo-meta")) $("#demo-meta").textContent =
      `数据：${ds ? ds.prompts : "?"} 提示词 · ${ds ? ds.users : "?"} 用户 · ${ds ? ds.interactions : "?"} 交互 · 最佳 ${state.models.find(m => m.id === state.best)?.name || ""}`;
    const resetBtn = $("#demo-domains-reset");
    if (resetBtn) resetBtn.addEventListener("click", resetDomains);
    await Promise.all([loadRecommend(), renderHeroApp()]);
  } catch (e) {
    $("#demo-results").innerHTML = `<div class="rec__empty">演示需要在线服务：请用 <code>python src/service.py</code> 启动后访问。</div>`;
    const bars = $("#research-bars");
    if (bars) bars.innerHTML = `<div class="rec__empty">研究数据在 <code>output/results.json</code>。</div>`;
  }
}
init();
