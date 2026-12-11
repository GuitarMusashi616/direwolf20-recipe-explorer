'use strict';
/* Recipe Explorer — client. Data: window.RECIPE_DATA (see tools/build.py)
   item:   [key, name, modIdx, iconIdx, depth, sameModDepth, natural]
   type:   [id, name, [catalystItem...]]
   recipe: [id, typeIdx, inputs, outputs, gridW, info, depth, sameModDepth, usableForDepth]
   input slot: null | [itemOrAlts, count, tag?]   output: [item, count, chance?] */
const D = window.RECIPE_DATA;
const I = D.items, R = D.recipes, TY = D.types, MODS = D.mods, AT = D.atlas || { sheets: 0 };
const NI = I.length, NR = R.length;
const $ = (s, el = document) => el.querySelector(s);
const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const fmt = n => n.toLocaleString();

// ------------------------------------------------------------------ indexes
const producers = Array.from({ length: NI }, () => []);
const uses = Array.from({ length: NI }, () => []);
const catOf = Array.from({ length: NI }, () => []);
const typeRecipes = TY.map(() => []);
const itemTags = new Map();           // item -> Set(tag)
const nameL = I.map(it => (it[1] + ' ' + it[0]).toLowerCase());
const modL = MODS.map(m => (m[1] + ' ' + m[0]).toLowerCase());
const typeL = TY.map(t => (t[1] + ' ' + t[0]).toLowerCase());
const MC_MOD = MODS.findIndex(m => m[0] === 'minecraft');
const CRAFT_TABLE = I.findIndex(it => it[0] === 'minecraft:crafting_table');
const isCraftingType = TY.map(t => t[2][0] === CRAFT_TABLE);
const alts = s => (typeof s[0] === 'number' ? [s[0]] : s[0]);
const isFluid = i => I[i][0].charCodeAt(0) === 126; // '~'

TY.forEach((t, ti) => t[2].forEach(c => catOf[c].push(ti)));
for (let r = 0; r < NR; r++) {
  const rec = R[r];
  typeRecipes[rec[1]].push(r);
  const seen = new Set();
  for (const o of rec[3]) if (!seen.has(o[0])) { seen.add(o[0]); producers[o[0]].push(r); }
  const su = new Set();
  for (const s of rec[2]) {
    if (!s) continue;
    for (const a of alts(s)) {
      if (!su.has(a)) { su.add(a); uses[a].push(r); }
      if (s[2]) { let st = itemTags.get(a); if (!st) itemTags.set(a, st = new Set()); st.add(s[2].toLowerCase()); }
    }
  }
}
const outItem = r => (R[r][3].length ? R[r][3][0][0] : -1);
const recName = r => { const o = outItem(r); return o >= 0 ? I[o][1] : TY[R[r][1]][1]; };
const recMod = r => { const o = outItem(r); return o >= 0 ? I[o][2] : -1; };
const recNameL = R.map((_, r) => {
  let s = R[r][0].toLowerCase();
  for (const o of R[r][3]) s += ' ' + nameL[o[0]];
  return s;
});
let recInL = null; // built lazily
function inputText(r) {
  if (!recInL) recInL = new Array(NR);
  let s = recInL[r];
  if (s === undefined) {
    s = '';
    for (const sl of R[r][2]) if (sl) { s += ' ' + (sl[2] || '').toLowerCase(); const a = alts(sl); for (let k = 0; k < Math.min(a.length, 12); k++) s += ' ' + nameL[a[k]]; }
    recInL[r] = s;
  }
  return s;
}
const byName = Array.from({ length: NR }, (_, r) => r).sort((a, b) => recName(a).localeCompare(recName(b)) || a - b);
const nameRank = new Int32Array(NR); byName.forEach((r, k) => nameRank[r] = k);
const modOrder = MODS.map((_, i) => i).sort((a, b) => MODS[a][1].toLowerCase().localeCompare(MODS[b][1].toLowerCase()));
const itemOrder = Array.from({ length: NI }, (_, i) => i).sort((a, b) =>
  (I[a][2] - I[b][2]) || (isFluid(a) - isFluid(b)) || I[a][1].localeCompare(I[b][1]));

// best recipe for an item (used by tooltips and the crafting tree)
const bestCache = new Map();
function rankRecipe(r, item) {
  const rec = R[r];
  let selfUse = 0;
  for (const s of rec[2]) if (s && alts(s).includes(item)) selfUse = 1;
  const oc = rec[3].find(o => o[0] === item);
  const chancy = oc && oc[2] !== undefined && oc[2] < 1 ? 1 : 0;
  // inputs that only come from some other, unrelated mod make a recipe feel less canonical
  const home = I[item][2];
  let foreign = 0;
  for (const s of rec[2]) if (s) { const a = alts(s); if (a.length && !a.some(x => I[x][2] === home || I[x][2] === MC_MOD)) foreign++; }
  const typeHome = TY[rec[1]][0].startsWith(MODS[home][0] + ':') || TY[rec[1]][0].startsWith('minecraft:') ? 0 : 1;
  let ore = 0;
  for (const s of rec[2]) if (s && alts(s).length && /(^|_)ores?$|ore$/.test(I[alts(s)[0]][0])) ore = 1;
  const t = TY[rec[1]][0];
  const vanilla = isCraftingType[rec[1]] || t === 'minecraft:smelting' ? 0 : (t.startsWith('minecraft:') ? 1 : 2);
  return [rec[8] ? 0 : 1, selfUse, chancy, foreign ? 1 : 0, rec[6], typeHome, ore, vanilla, rec[2].filter(Boolean).length];
}
function cmpRank(a, b) { for (let k = 0; k < a.length; k++) if (a[k] !== b[k]) return a[k] - b[k]; return 0; }
function sortedProducers(item) {
  const key = item;
  if (bestCache.has(key)) return bestCache.get(key);
  const list = producers[item].map(r => [r, rankRecipe(r, item)]).sort((a, b) => cmpRank(a[1], b[1]) || nameRank[a[0]] - nameRank[b[0]]);
  const res = list.map(x => x[0]);
  res.usable = list.filter(x => x[1][0] === 0 && x[1][1] === 0).length;
  bestCache.set(key, res);
  return res;
}
const bestRecipe = item => { const p = sortedProducers(item); return p.length ? p[0] : -1; };

// ------------------------------------------------------------------ rendering helpers
function icon(i, size = 32) {
  const it = I[i];
  if (!it) return '';
  const ix = it[3];
  const cls = size === 32 ? 'ic' : 'ic s' + size;
  if (ix < 0 || !AT.sheets) {
    const ini = it[1].split(/\s+/).map(w => w[0] || '').join('').slice(0, 3);
    return `<span class="${cls} none">${esc(ini)}</span>`;
  }
  const sheet = Math.floor(ix / AT.per), w = ix % AT.per, col = w % AT.cols, row = Math.floor(w / AT.cols);
  return `<span class="${cls}" style="background-image:url(icons/sheet_${sheet}.png);background-size:${AT.cols * size}px auto;background-position:-${col * size}px -${row * size}px"></span>`;
}
function amount(i, n) {
  if (isFluid(i)) return n >= 1000 && n % 1000 === 0 ? (n / 1000) + 'B' : fmt(n) + (n >= 10000 ? '' : 'mB');
  return n === 1 ? '' : (n >= 10000 ? Math.round(n / 1000) + 'k' : String(n));
}
function slot(s, cls = '') {
  if (!s) return `<div class="slot empty ${cls}"></div>`;
  const a = alts(s);
  if (!a.length) return `<div class="slot ${cls}" title="${esc(s[2] || 'empty tag')}"></div>`;
  const i = a[0];
  const extra = a.length > 1 ? ` data-alts="${a.join(',')}"` : '';
  const tag = s[2] ? ` data-tag="${esc(s[2])}"` : '';
  return `<div class="slot ${cls}${s[2] ? ' tagged' : ''}" data-i="${i}"${extra}${tag}>${icon(i)}<span class="cnt">${amount(i, s[1])}</span></div>`;
}
function outSlot(o) {
  const ch = o[2] !== undefined ? `<span class="chance">${Math.round(o[2] * 1000) / 10}%</span>` : '';
  return `<div class="slot out" data-i="${o[0]}">${icon(o[0])}<span class="cnt">${amount(o[0], o[1])}</span>${ch}</div>`;
}
function inputsHTML(rec) {
  const ins = rec[2];
  if (!ins.length) return '<div class="ins flow dim" style="font-size:12px;padding:0 6px">(no item inputs)</div>';
  let w = rec[4];
  if (!w && isCraftingType[rec[1]] && ins.length <= 9) w = ins.length <= 4 && ins.length > 1 ? 2 : (ins.length === 1 ? 1 : 3);
  if (w) {
    const cells = ins.slice();
    while (cells.length % w) cells.push(null);
    return `<div class="ins" style="grid-template-columns:repeat(${w},36px)">${cells.map(s => slot(s)).join('')}</div>`;
  }
  return `<div class="ins flow">${ins.map(s => slot(s)).join('')}</div>`;
}
function cardHTML(r, opt = {}) {
  const rec = R[r], t = TY[rec[1]];
  const cats = t[2].slice(0, 3).map(c => `<span data-i="${c}">${icon(c, 20)}</span>`).join('');
  const outs = rec[3].length ? rec[3].map(outSlot).join('') : '<span class="dim" style="font-size:12px">(no item output)</span>';
  const head = `<div class="ch"><span class="cats">${cats}</span><span class="tname" data-t="${rec[1]}" title="${esc(t[0])} — show all recipes of this type">${esc(t[1])}</span><span class="sp"></span>` +
    (rec[6] ? `<span class="badge d" title="Total crafting depth from raw materials">depth ${rec[6]}</span>` : '') +
    (rec[6] ? `<span class="badge s" title="Depth counting only prerequisites from the same mod">mod ${rec[7]}</span>` : '') +
    (opt.noExpand ? '' : `<button class="xbtn" data-x="${r}" title="Expanded view with crafting tree (E)">⤢</button>`) + '</div>';
  const foot = opt.noFoot ? '' : `<div class="cf"><span>${esc(rec[5] || '')}</span><span class="rid" title="${esc(rec[0])}">${esc(rec[0])}</span></div>`;
  return `<div class="card" data-r="${r}">${opt.title || ''}${head}<div class="body">${inputsHTML(rec)}<span class="arrow">➜</span><div class="outs">${outs}</div></div>${foot}</div>`;
}

// ------------------------------------------------------------------ search / filters
const qEl = $('#q'), qinEl = $('#qin'), fmodEl = $('#fmod'), ftypeEl = $('#ftype'), sortEl = $('#sort'), onlyRecEl = $('#onlyrec');
function parseQuery(q) {
  const out = { words: [], mods: [], tags: [], types: [], not: [] };
  for (const tok of q.toLowerCase().split(/\s+/).filter(Boolean)) {
    if (tok[0] === '@' && tok.length > 1) out.mods.push(tok.slice(1));
    else if (tok[0] === '#' && tok.length > 1) out.tags.push(tok.slice(1));
    else if (tok[0] === '$' && tok.length > 1) out.types.push(tok.slice(1));
    else if (tok[0] === '-' && tok.length > 1) out.not.push(tok.slice(1));
    else out.words.push(tok);
  }
  out.empty = !out.words.length && !out.mods.length && !out.tags.length && !out.types.length && !out.not.length;
  return out;
}
function modMatch(m, mods) { if (m < 0) return false; const s = modL[m]; return mods.every(x => s.includes(x)); }
function itemTagMatch(i, tags) {
  const st = itemTags.get(i); if (!st) return false;
  return tags.every(t => { for (const x of st) if (x.startsWith(t) || x.startsWith('#' + t)) return true; return false; });
}
function itemMatches(i, Q) {
  const s = nameL[i];
  for (const w of Q.words) if (!s.includes(w)) return false;
  for (const w of Q.not) if (s.includes(w)) return false;
  if (Q.mods.length && !modMatch(I[i][2], Q.mods)) return false;
  if (Q.tags.length && !itemTagMatch(i, Q.tags)) return false;
  return true;
}
function recipeMatches(r, Q, where) {
  const rec = R[r];
  if (Q.types.length) { const s = typeL[rec[1]]; if (!Q.types.every(x => s.includes(x))) return false; }
  if (Q.mods.length) {
    let ok = false;
    for (const o of rec[3]) if (modMatch(I[o[0]][2], Q.mods)) { ok = true; break; }
    if (!ok && !Q.mods.every(x => rec[0].startsWith(x))) return false;
  }
  if (Q.tags.length) {
    let ok = false;
    for (const s of rec[2]) if (s && s[2] && Q.tags.every(t => s[2].toLowerCase().includes(t))) { ok = true; break; }
    if (!ok) for (const o of rec[3]) if (itemTagMatch(o[0], Q.tags)) { ok = true; break; }
    if (!ok) return false;
  }
  if (!Q.words.length && !Q.not.length) return true;
  const txt = where === 'out' ? recNameL[r] : where === 'in' ? inputText(r) : recNameL[r] + inputText(r);
  for (const w of Q.words) if (!txt.includes(w)) return false;
  for (const w of Q.not) if (recNameL[r].includes(w)) return false;
  return true;
}
const SORTS = {
  name: (a, b) => nameRank[a] - nameRank[b],
  depth: (a, b) => (R[a][6] - R[b][6]) || nameRank[a] - nameRank[b],
  depthd: (a, b) => (R[b][6] - R[a][6]) || nameRank[a] - nameRank[b],
  sdepth: (a, b) => (R[a][7] - R[b][7]) || (R[a][6] - R[b][6]) || nameRank[a] - nameRank[b],
  sdepthd: (a, b) => (R[b][7] - R[a][7]) || (R[b][6] - R[a][6]) || nameRank[a] - nameRank[b],
  ings: (a, b) => (R[a][2].filter(Boolean).length - R[b][2].filter(Boolean).length) || nameRank[a] - nameRank[b],
  mod: (a, b) => (modRank(recMod(a)) - modRank(recMod(b))) || nameRank[a] - nameRank[b],
};
const modRankArr = new Int32Array(MODS.length); modOrder.forEach((m, k) => modRankArr[m] = k);
const modRank = m => (m < 0 ? 1e9 : modRankArr[m]);

// populate selects
(function () {
  const cnt = new Map();
  for (let r = 0; r < NR; r++) { const m = recMod(r); cnt.set(m, (cnt.get(m) || 0) + 1); }
  fmodEl.insertAdjacentHTML('beforeend', modOrder.filter(m => cnt.get(m)).map(m => `<option value="${m}">${esc(MODS[m][1])} (${cnt.get(m)})</option>`).join(''));
  const tOrder = TY.map((_, i) => i).sort((a, b) => TY[a][1].localeCompare(TY[b][1]));
  ftypeEl.insertAdjacentHTML('beforeend', tOrder.map(t => `<option value="${t}">${esc(TY[t][1])} — ${esc(TY[t][0].split(':')[0])} (${typeRecipes[t].length})</option>`).join(''));
  $('#packinfo').textContent = `${fmt(NR)} recipes · ${fmt(NI)} items · ${TY.length} recipe types`;
})();

// ------------------------------------------------------------------ item panel (virtualised grid)
const gridEl = $('#grid'), gridInner = $('#gridinner');
let panelItems = [];
const CELL = 36;
function updatePanel() {
  const Q = parseQuery(qEl.value);
  const fm = +fmodEl.value, only = onlyRecEl.checked;
  panelItems = itemOrder.filter(i => (fm < 0 || I[i][2] === fm) && (!only || producers[i].length) && (Q.empty || itemMatches(i, Q)));
  $('#itemcount').textContent = fmt(panelItems.length) + ' items';
  gridEl.scrollTop = 0;
  drawPanel();
}
function drawPanel() {
  const cols = Math.max(1, Math.floor((gridEl.clientWidth - 6) / CELL));
  const rows = Math.ceil(panelItems.length / cols);
  gridInner.style.height = rows * CELL + 'px';
  const r0 = Math.max(0, Math.floor(gridEl.scrollTop / CELL) - 2), r1 = Math.min(rows, Math.ceil((gridEl.scrollTop + gridEl.clientHeight) / CELL) + 2);
  let h = '';
  for (let r = r0; r < r1; r++) for (let c = 0; c < cols; c++) {
    const k = r * cols + c; if (k >= panelItems.length) break;
    const i = panelItems[k];
    h += `<div class="cell" style="left:${c * CELL + 3}px;top:${r * CELL}px" data-i="${i}">${icon(i)}</div>`;
  }
  gridInner.innerHTML = h;
}
gridEl.addEventListener('scroll', () => requestAnimationFrame(drawPanel));
window.addEventListener('resize', () => requestAnimationFrame(drawPanel));

// ------------------------------------------------------------------ main view
const viewEl = $('#view'), listEl = $('#list'), headEl = $('#viewhead'), tabsEl = $('#tabs');
let cur = { list: [], shown: 0 };
let state = { mode: 'browse' };
const BATCH = 48;

function setList(list) {
  cur = { list, shown: 0 };
  listEl.innerHTML = list.length ? '' : '<div class="empty-msg">Nothing matches.</div>';
  viewEl.scrollTop = 0;
  more();
}
function more() {
  if (cur.shown >= cur.list.length) return;
  const end = Math.min(cur.list.length, cur.shown + BATCH);
  let h = '';
  for (let k = cur.shown; k < end; k++) h += cardHTML(cur.list[k]);
  listEl.insertAdjacentHTML('beforeend', h);
  cur.shown = end;
}
new IntersectionObserver(es => { if (es.some(e => e.isIntersecting)) { more(); } }, { root: viewEl, rootMargin: '800px' }).observe($('#sentinel'));

function renderBrowse() {
  const Q = parseQuery(qEl.value), where = qinEl.value;
  const fm = +fmodEl.value, ft = +ftypeEl.value;
  const base = ft >= 0 ? typeRecipes[ft] : null;
  const out = [];
  const src = base || byName;
  for (let k = 0; k < src.length; k++) {
    const r = src[k];
    if (fm >= 0 && recMod(r) !== fm) continue;
    if (!Q.empty && !recipeMatches(r, Q, where)) continue;
    out.push(r);
  }
  const s = sortEl.value;
  if (s !== 'name' || base) out.sort(SORTS[s]);
  headEl.innerHTML = `<h2>All recipes</h2><span class="count">${fmt(out.length)} of ${fmt(NR)}</span>` +
    (ft >= 0 ? `<span class="dim">type: ${esc(TY[ft][1])}</span>` : '') + (fm >= 0 ? `<span class="modname">${esc(MODS[fm][1])}</span>` : '');
  tabsEl.innerHTML = '';
  setList(out);
}

function focusList(st) {
  if (st.mode === 'rec') return producers[st.item].slice();
  if (st.mode === 'use') {
    const set = new Set(uses[st.item]);
    const out = [];
    for (const t of catOf[st.item]) for (const r of typeRecipes[t]) if (!set.has(r)) { set.add(r); out.push(r); }
    return uses[st.item].concat(out);
  }
  if (st.mode === 'type') return typeRecipes[st.type].slice();
  return [];
}
function renderFocus() {
  const st = state;
  let list = focusList(st);
  // tabs by recipe type
  const byType = new Map();
  for (const r of list) { const t = R[r][1]; byType.set(t, (byType.get(t) || 0) + 1); }
  const catFirst = st.mode === 'use' ? new Set(catOf[st.item]) : new Set();
  const types = [...byType.keys()].sort((a, b) => (catFirst.has(b) - catFirst.has(a)) || (isCraftingType[b] - isCraftingType[a]) || byType.get(b) - byType.get(a));
  if (st.tab !== undefined && st.tab >= 0 && !byType.has(st.tab)) st.tab = -1;
  const tab = st.tab ?? -1;
  if (st.mode !== 'type' && types.length > 1) {
    tabsEl.innerHTML = `<span class="tab${tab < 0 ? ' on' : ''}" data-tab="-1">All <span class="n">${list.length}</span></span>` +
      types.map(t => `<span class="tab${tab === t ? ' on' : ''}" data-tab="${t}" title="${esc(TY[t][0])}">${TY[t][2][0] !== undefined ? icon(TY[t][2][0], 20) : ''}${esc(TY[t][1])} <span class="n">${byType.get(t)}</span></span>`).join('');
  } else tabsEl.innerHTML = '';
  if (tab >= 0) list = list.filter(r => R[r][1] === tab);
  const s = sortEl.value;
  if (st.mode === 'rec') list.sort((a, b) => cmpRank(rankRecipe(a, st.item), rankRecipe(b, st.item)));
  else list.sort(s === 'name' ? ((a, b) => (types.indexOf(R[a][1]) - types.indexOf(R[b][1])) || nameRank[a] - nameRank[b]) : SORTS[s]);

  if (st.mode === 'type') {
    const t = TY[st.type];
    headEl.innerHTML = `<button data-back title="Back (Backspace)">←</button>${t[2].map(c => `<span data-i="${c}">${icon(c)}</span>`).join('')}<h2>${esc(t[1])}</h2><span class="dim">${esc(t[0])}</span><span class="count">${fmt(list.length)} recipes</span>` +
      (t[2].length ? `<span class="dim">made in: ${t[2].map(c => esc(I[c][1])).join(', ')}</span>` : '');
  } else {
    const it = I[st.item];
    headEl.innerHTML = `<button data-back title="Back (Backspace)">←</button><span data-i="${st.item}">${icon(st.item)}</span><div><h2>${esc(it[1])}</h2><span class="modname">${esc(MODS[it[2]][1])}</span> <span class="dim">${esc(it[0].replace(/^~[fc]:/, ''))} · depth ${it[4]} · same-mod depth ${it[5]}</span></div>` +
      `<span class="seg"><button data-mode="rec" class="${st.mode === 'rec' ? 'on' : ''}">Recipes (R) ${producers[st.item].length}</button><button data-mode="use" class="${st.mode === 'use' ? 'on' : ''}">Uses (U) ${focusList({ mode: 'use', item: st.item }).length}</button></span>` +
      (producers[st.item].length ? `<button data-x="${bestRecipe(st.item)}" title="Crafting tree of the easiest recipe">⤢ crafting tree</button>` : '');
  }
  setList(list);
  if (!list.length) listEl.innerHTML = `<div class="empty-msg">${st.mode === 'rec' ? 'No known recipe produces this item (it is probably obtained from the world, loot, or a recipe a mod creates in code).' : 'This item is not used in any known recipe.'}</div>`;
}

function render() {
  hideTip();
  if (state.mode === 'browse') renderBrowse(); else renderFocus();
}

// ------------------------------------------------------------------ navigation (hash based so browser back works)
function stateToHash(st) {
  if (st.mode === 'browse') return '';
  if (st.mode === 'type') return '#type/' + encodeURIComponent(TY[st.type][0]) + (st.tab >= 0 ? '' : '');
  return '#' + st.mode + '/' + encodeURIComponent(I[st.item][0]) + (st.tab >= 0 ? '/' + encodeURIComponent(TY[st.tab][0]) : '');
}
const itemByKey = new Map(I.map((it, i) => [it[0], i]));
const typeById = new Map(TY.map((t, i) => [t[0], i]));
function hashToState() {
  const h = decodeURIComponent(location.hash.slice(1));
  if (!h) return { mode: 'browse' };
  const p = h.split('/');
  const mode = p[0];
  if (mode === 'type') { const t = typeById.get(p.slice(1).join('/')); return t === undefined ? { mode: 'browse' } : { mode: 'type', type: t }; }
  if (mode === 'rec' || mode === 'use') {
    // item keys may contain '/', the optional tab is a type id (contains ':')
    const rest = p.slice(1);
    for (let cut = rest.length; cut > 0; cut--) {
      const key = rest.slice(0, cut).join('/');
      if (itemByKey.has(key)) {
        const tabId = rest.slice(cut).join('/');
        return { mode, item: itemByKey.get(key), tab: tabId && typeById.has(tabId) ? typeById.get(tabId) : -1 };
      }
    }
  }
  return { mode: 'browse' };
}
function go(st, replace) {
  const h = stateToHash(st);
  state = st;
  if (replace) history.replaceState(null, '', h || location.pathname); else if (h !== location.hash) history.pushState(null, '', h || location.pathname);
  closeModal();
  render();
}
window.addEventListener('popstate', () => { state = hashToState(); closeModal(); render(); });
const showRecipes = i => go({ mode: 'rec', item: i, tab: -1 });
const showUses = i => go({ mode: 'use', item: i, tab: -1 });

// ------------------------------------------------------------------ tooltip
const tipEl = $('#tip');
let hoverEl = null, hoverCard = null, mouse = { x: 0, y: 0 };
function tipHTML(el) {
  const i = +el.dataset.i, it = I[i];
  let h = `<div class="tn">${esc(it[1])}</div><div class="tid">${esc(it[0].replace(/^~f:/, 'fluid: ').replace(/^~c:/, 'chemical: '))}</div>`;
  if (el.dataset.tag) h += `<div class="tk">accepts anything in <b style="color:#ffd34d">${esc(el.dataset.tag)}</b>${el.dataset.alts ? ` (${el.dataset.alts.split(',').length} items)` : ''}</div>`;
  h += `<div class="tm">${esc(MODS[it[2]][1])}</div>`;
  const prod = producers[i].length, use = uses[i].length + catOf[i].reduce((a, t) => a + typeRecipes[t].length, 0);
  if (!el.closest('#tip')) {
    const b = bestRecipe(i);
    if (b >= 0) h += `<div class="how">${it[6] ? 'Natural resource — but it can also be made' : 'How to make it'}${prod > 1 ? ` (best of ${prod})` : ''}:</div>` + cardHTML(b, { noExpand: true, noFoot: true });
    else h += `<div class="how">No recipe — gathered, mined, or looted.</div>`;
  }
  h += `<div class="tk">depth ${it[4]} · same-mod depth ${it[5]} — <kbd>R</kbd> ${prod} recipe${prod === 1 ? '' : 's'} · <kbd>U</kbd> ${use} use${use === 1 ? '' : 's'}</div>`;
  return h;
}
function placeTip() {
  const w = tipEl.offsetWidth, h = tipEl.offsetHeight;
  let x = mouse.x + 16, y = mouse.y + 14;
  if (x + w > innerWidth - 6) x = Math.max(6, mouse.x - w - 12);
  if (y + h > innerHeight - 6) y = Math.max(6, innerHeight - h - 6);
  tipEl.style.left = x + 'px'; tipEl.style.top = y + 'px';
}
function showTip(el) { tipEl.innerHTML = tipHTML(el); tipEl.hidden = false; placeTip(); }
function hideTip() { tipEl.hidden = true; hoverEl = null; }
document.addEventListener('mouseover', e => {
  const el = e.target.closest('[data-i]');
  hoverCard = e.target.closest('.card[data-r]');
  if (el !== hoverEl) { if (el) { hoverEl = el; showTip(el); } else hideTip(); }
});
document.addEventListener('mousemove', e => {
  const moved = Math.abs(e.clientX - mouse.x) + Math.abs(e.clientY - mouse.y) > 2;
  mouse.x = e.clientX; mouse.y = e.clientY;
  if (!tipEl.hidden) placeTip();
  // moving onto an item/recipe while the search box has focus hands the keyboard back to R/U/E shortcuts
  if (moved && document.activeElement === qEl && e.target.closest('[data-i], .card')) qEl.blur();
});

// cycle tag alternatives
let tick = 0;
setInterval(() => {
  tick++;
  for (const el of document.querySelectorAll('.slot[data-alts]')) {
    if (el === hoverEl) continue;
    const a = el.dataset.alts.split(',');
    const i = +a[tick % a.length];
    el.dataset.i = i;
    const ic = el.querySelector('.ic'); if (ic) ic.outerHTML = icon(i);
  }
}, 1200);

// ------------------------------------------------------------------ expanded view: crafting tree
const modalEl = $('#modal'), modalBody = $('#modalbody');
let xp = null; // {root, choice: Map(item->recipe|-1), collapsed: Set(path)}
function closeModal() { modalEl.hidden = true; xp = null; }
function openExpanded(r) {
  xp = { root: r, choice: new Map(), collapsed: new Set(), altPick: new Map() };
  modalEl.hidden = false;
  drawExpanded();
  $('#modal').scrollTop = 0;
}
function choiceFor(item, path) {
  if (xp.choice.has(item)) return xp.choice.get(item);
  if (I[item][6]) return -1; // natural resource: treat as raw unless the user picks a recipe
  const p = sortedProducers(item);
  // default: the best-ranked recipe that is not deeper than the item's own depth and doesn't loop back
  for (let k = 0; k < p.usable; k++) {
    const r = p[k];
    if (R[r][6] > I[item][4] + 1) continue;
    if (R[r][2].some(s => s && alts(s).length && alts(s).every(a => a === item || (path && path.has(a))))) continue;
    return r;
  }
  return -1;
}
function pickAlt(s) {
  const a = alts(s);
  if (a.length === 1) return a[0];
  const key = a.join(',');
  if (xp.altPick.has(key)) return xp.altPick.get(key);
  let best = a[0];
  const sc = x => I[x][4] * 4 + (I[x][2] === MC_MOD ? 0 : 2) + (I[x][6] ? 0 : 1);
  for (const x of a) if (sc(x) < sc(best)) best = x;
  return best;
}
function recipeNeeds(r, crafts) {
  const m = new Map();
  for (const s of R[r][2]) {
    if (!s || !alts(s).length) continue;
    const it = pickAlt(s);
    m.set(it, (m.get(it) || 0) + s[1] * crafts);
  }
  return m;
}
function outCount(r, item) { let n = 0; for (const o of R[r][3]) if (o[0] === item && (o[2] === undefined || o[2] >= 1)) n += o[1]; return n || 1; }
function buildTree() {
  const raw = new Map(), side = [], machines = new Set();
  let nodes = 0;
  function node(item, need, path, pathKey) {
    nodes++;
    const n = { item, need, path: pathKey, children: [] };
    const r = path.has(item) ? -2 : choiceFor(item, path);
    n.r = r;
    if (r < 0 || nodes > 1500 || path.size > 24) {
      raw.set(item, (raw.get(item) || 0) + need);
      n.loop = r === -2;
      return n;
    }
    const oc = outCount(r, item);
    n.crafts = Math.ceil(need / oc);
    side.push([item, r, n.crafts]);
    TY[R[r][1]][2].slice(0, 1).forEach(c => machines.add(c));
    const np = new Set(path); np.add(item);
    for (const [ci, q] of recipeNeeds(r, n.crafts)) n.children.push(node(ci, q, np, pathKey + '/' + ci));
    return n;
  }
  const root = xp.root, rr = R[root];
  const top = { item: outItem(root), r: root, crafts: 1, path: 'root', children: [] };
  TY[rr[1]][2].slice(0, 1).forEach(c => machines.add(c));
  const p0 = new Set([top.item]);
  for (const [ci, q] of recipeNeeds(root, 1)) top.children.push(node(ci, q, p0, 'root/' + ci));
  return { top, raw, side, machines };
}
function miniRecipe(r) {
  const rec = R[r];
  const ins = []; const seen = new Map();
  for (const s of rec[2]) if (s && alts(s).length) { const a = pickAlt(s); seen.set(a, (seen.get(a) || 0) + s[1]); }
  for (const [a, q] of seen) ins.push(`<span data-i="${a}" title="${esc(I[a][1])} ×${q}">${icon(a, 20)}</span>`);
  return `<span class="mini">${ins.join('')}</span>`;
}
function nodeHTML(n) {
  const it = I[n.item];
  const prods = sortedProducers(n.item);
  const coll = xp.collapsed.has(n.path);
  const kids = n.children.length;
  let row = `<div class="nrow"><span class="tog" data-tog="${esc(n.path)}">${kids ? (coll ? '▸' : '▾') : '·'}</span>` +
    `<span class="qty">${isFluid(n.item) ? fmt(n.need) + 'mB' : '×' + fmt(n.need)}</span><span data-i="${n.item}">${icon(n.item, 24)}</span><span>${esc(it[1])}</span>`;
  if (n.r >= 0) {
    const t = TY[R[n.r][1]];
    row += `<span class="via">via ${t[2][0] !== undefined ? `<span data-i="${t[2][0]}">${icon(t[2][0], 20)}</span>` : ''}${esc(t[1])} ×${n.crafts} ${miniRecipe(n.r)}</span>`;
  } else if (n.loop) row += `<span class="loop">↻ already being crafted above</span>`;
  else row += `<span class="leaf">${!prods.length || I[n.item][6] ? 'raw material' : 'treated as raw'}</span>`;
  if (prods.length && !n.loop) {
    const idx = n.r >= 0 ? prods.indexOf(n.r) + 1 : 0;
    row += ` <button class="cyc" data-cyc="${n.item}" data-cur="${n.r}" data-d="-1" title="Previous recipe">◀</button><span class="dim" style="font-size:11px">${idx ? idx + '/' + prods.length : 'raw'}</span><button class="cyc" data-cyc="${n.item}" data-cur="${n.r}" data-d="1" title="Next recipe (or treat as raw)">▶</button>`;
  }
  row += '</div>';
  const sub = kids && !coll ? `<ul class="tree">${n.children.map(c => `<li class="node">${nodeHTML(c)}</li>`).join('')}</ul>` : '';
  return row + sub;
}
function drawExpanded() {
  if (!xp) return;
  const T = buildTree();
  const r = xp.root, o = outItem(r);
  const others = o >= 0 ? sortedProducers(o).filter(x => x !== r) : [];
  const rawList = [...T.raw].sort((a, b) => b[1] - a[1]);
  const sideMap = new Map();
  for (const [item, rr, crafts] of T.side) { const k = item + ':' + rr; const v = sideMap.get(k); if (v) v[2] += crafts; else sideMap.set(k, [item, rr, crafts]); }
  let h = `<h3>${o >= 0 ? icon(o, 24) + ' ' + esc(I[o][1]) : esc(TY[R[r][1]][1])} — expanded view</h3>`;
  h += `<div class="xp-top">${cardHTML(r, { noExpand: true })}`;
  if (others.length) h += `<div><div class="dim" style="font-size:12px;margin-bottom:4px">Other recipes for this item (click ⤢ to switch):</div><div class="side">${others.slice(0, 6).map(x => cardHTML(x)).join('')}</div>${others.length > 6 ? `<div class="dim">…and ${others.length - 6} more (press R)</div>` : ''}</div>`;
  h += `</div><div class="xp-cols"><div class="xp-tree"><h3>Crafting tree</h3><div class="dim" style="font-size:12px;margin-bottom:6px">Quantities for one craft. ◀ ▶ switches the recipe used for an ingredient (or treats it as raw). ▸ collapses a branch.</div>` +
    `<ul class="tree root">${T.top.children.map(c => `<li class="node">${nodeHTML(c)}</li>`).join('') || '<li class="dim">No ingredients.</li>'}</ul></div>`;
  h += `<div class="xp-raw"><h3>Raw materials</h3><div class="raw">${rawList.map(([i, q]) => `<div class="r"><span class="q">${isFluid(i) ? fmt(q) + 'mB' : '×' + fmt(q)}</span><span data-i="${i}">${icon(i, 24)}</span><span>${esc(I[i][1])}</span></div>`).join('') || '<span class="dim">—</span>'}</div>`;
  h += `<h3 style="margin-top:16px">Machines / stations</h3><div class="raw">${[...T.machines].map(i => `<div class="r"><span data-i="${i}">${icon(i, 24)}</span><span>${esc(I[i][1])}</span></div>`).join('') || '<span class="dim">—</span>'}</div></div></div>`;
  if (sideMap.size) h += `<h3 style="margin-top:18px">Side recipes (${sideMap.size})</h3><div class="side">${[...sideMap.values()].map(([item, rr, crafts]) => cardHTML(rr, { title: `<div class="dim" style="font-size:11px;margin-bottom:2px">×${crafts} craft${crafts > 1 ? 's' : ''} for ${esc(I[item][1])}</div>` })).join('')}</div>`;
  modalBody.innerHTML = h;
}
modalEl.addEventListener('click', e => {
  if (e.target === modalEl) { closeModal(); return; }
  const tog = e.target.closest('[data-tog]');
  if (tog) { const p = tog.dataset.tog; xp.collapsed.has(p) ? xp.collapsed.delete(p) : xp.collapsed.add(p); drawExpanded(); return; }
  const cyc = e.target.closest('[data-cyc]');
  if (cyc) {
    const item = +cyc.dataset.cyc, d = +cyc.dataset.d;
    const prods = sortedProducers(item);
    const opts = [-1, ...prods];
    let k = opts.indexOf(+cyc.dataset.cur); if (k < 0) k = 0;
    xp.choice.set(item, opts[(k + d + opts.length) % opts.length]);
    drawExpanded(); return;
  }
});
$('#modalclose').onclick = closeModal;

// ------------------------------------------------------------------ events
document.addEventListener('click', e => {
  if (e.target.closest('#modalclose')) return;
  const x = e.target.closest('[data-x]');
  if (x) { hideTip(); if (xp) { xp.root = +x.dataset.x; xp.choice.clear(); xp.collapsed.clear(); drawExpanded(); modalEl.scrollTop = 0; } else openExpanded(+x.dataset.x); return; }
  if (e.target.closest('[data-tog],[data-cyc]')) return;
  const tn = e.target.closest('[data-t]');
  if (tn) { go({ mode: 'type', type: +tn.dataset.t }); return; }
  const tab = e.target.closest('[data-tab]');
  if (tab) { go(Object.assign({}, state, { tab: +tab.dataset.tab }), true); return; }
  const md = e.target.closest('[data-mode]');
  if (md) { go({ mode: md.dataset.mode, item: state.item, tab: -1 }); return; }
  if (e.target.closest('[data-back]')) { history.back(); return; }
  const it = e.target.closest('[data-i]');
  if (it) { showRecipes(+it.dataset.i); return; }
});
document.addEventListener('contextmenu', e => {
  const it = e.target.closest('[data-i]');
  if (it) { e.preventDefault(); showUses(+it.dataset.i); }
});
document.addEventListener('keydown', e => {
  const typing = e.target.matches('input, select, textarea');
  if (e.key === 'Escape') {
    if (!$('#help').hidden) { $('#help').hidden = true; return; }
    if (!modalEl.hidden) { closeModal(); return; }
    if (typing && qEl.value) { qEl.value = ''; onSearch(); return; }
    if (typing) e.target.blur();
    hideTip();
    return;
  }
  if ((e.key === 'f' && (e.ctrlKey || e.metaKey)) || (e.key === '/' && !typing)) { e.preventDefault(); qEl.focus(); qEl.select(); return; }
  if (typing || e.ctrlKey || e.metaKey || e.altKey && e.key !== 'ArrowLeft') return;
  const k = e.key.toLowerCase();
  if (e.key === 'Backspace' || (e.altKey && e.key === 'ArrowLeft')) { e.preventDefault(); history.back(); return; }
  let item = hoverEl && hoverEl.isConnected ? +hoverEl.dataset.i : -1;
  if (item < 0 && hoverCard && hoverCard.isConnected) item = outItem(+hoverCard.dataset.r);
  if (k === 'r' && item >= 0) { e.preventDefault(); showRecipes(item); }
  else if (k === 'u' && item >= 0) { e.preventDefault(); showUses(item); }
  else if (k === 'e') {
    const card = hoverCard && hoverCard.isConnected ? +hoverCard.dataset.r : (item >= 0 ? bestRecipe(item) : -1);
    if (card >= 0) { e.preventDefault(); hideTip(); openExpanded(card); }
  } else if (k === '?') $('#help').hidden = false;
});
$('#helpbtn').onclick = () => { $('#help').hidden = false; };
$('#help').onclick = e => { if (e.target.id === 'help') $('#help').hidden = true; };

let searchPending = false;
function onSearch() {
  if (searchPending) return;
  searchPending = true;
  requestAnimationFrame(() => {
    searchPending = false;
    updatePanel();
    if (state.mode !== 'browse' && qEl.value.trim()) { state = { mode: 'browse' }; history.pushState(null, '', location.pathname); }
    if (state.mode === 'browse') renderBrowse(); else render();
  });
}
qEl.addEventListener('input', onSearch);
qinEl.addEventListener('change', onSearch);
fmodEl.addEventListener('change', () => { updatePanel(); if (state.mode !== 'browse') go({ mode: 'browse' }); else renderBrowse(); });
ftypeEl.addEventListener('change', () => { if (state.mode !== 'browse') go({ mode: 'browse' }); else renderBrowse(); });
sortEl.addEventListener('change', render);
onlyRecEl.addEventListener('change', updatePanel);
$('.brand').style.cursor = 'pointer';
$('.brand').onclick = () => { qEl.value = ''; fmodEl.value = -1; ftypeEl.value = -1; updatePanel(); go({ mode: 'browse' }); };

// boot
state = hashToState();
updatePanel();
render();
