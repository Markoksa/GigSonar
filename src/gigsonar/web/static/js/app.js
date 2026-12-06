const $ = (s, r=document) => r.querySelector(s), $$ = (s, r=document) => [...r.querySelectorAll(s)];
htmx.config.globalViewTransitions = true;
htmx.config.scrollBehavior = 'auto';
function setTheme(t){
  localStorage.setItem('gs-theme', t); document.documentElement.dataset.theme = t;
  fetch('/api/theme', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({theme:t})});
  syncThemeButtons();
}
function toggleTheme(){ setTheme(document.documentElement.dataset.theme === 'light' ? 'dark' : 'light'); }
function syncThemeButtons(){ const t = document.documentElement.dataset.theme; $$('[data-theme-btn]').forEach(b => b.classList.toggle('on', b.dataset.themeBtn === t)); }
function toast(msg){ const el = $('#toast'); el.textContent = msg; el.style.display='block'; clearTimeout(el._t); el._t = setTimeout(()=> el.style.display='none', 2600); }

/* ---- radar: list + detail ---- */
let tabF = 'all', kwQ = '';
function hotT(){ return parseInt(($('#leadlist')||{dataset:{}}).dataset.hot || 70); }
function setTab(btn){ $$('.tab').forEach(t=>t.classList.remove('on')); btn.classList.add('on'); tabF = btn.dataset.f; localFilter(); }
function chipFilter(btn){ $$('.chip').forEach(c=>c.classList.remove('on')); btn.classList.add('on'); kwQ = btn.textContent.trim() === 'all keywords' ? '' : btn.textContent.trim().toLowerCase(); localFilter(); }
function localFilter(){
  const box = $('#gsearch'); const q = ((box && box.value) || '').toLowerCase(); let shown = 0;
  $$('#leadlist .lead').forEach(el => {
    const score = +el.dataset.score || 0, st = el.dataset.status, text = el.textContent.toLowerCase();
    const okTab = tabF==='all' ? st!=='skipped' : tabF==='hot' ? score>=hotT() && st!=='skipped' : st===tabF;
    const ok = okTab && (!q || text.includes(q)) && (!kwQ || text.includes(kwQ));
    el.style.display = ok ? '' : 'none'; if (ok) shown++;
  });
  const nr = $('#noresults'); if (nr) nr.style.display = shown ? 'none' : 'block';
  const all = $$('#leadlist .lead'), c = {hot:0, new:0, contacted:0, skipped:0};
  all.forEach(el => { const st = el.dataset.status; if (c[st]!==undefined) c[st]++; if (+el.dataset.score>=hotT() && st!=='skipped') c.hot++; });
  $$('.tab').forEach(t => { const f = t.dataset.f; let em = t.querySelector('em'); if (f==='all') return; if (!em){ em = document.createElement('em'); t.appendChild(em); } em.textContent = c[f]; });
}
function selectLead(id){
  $$('#leadlist .lead').forEach(el => el.classList.toggle('sel', el.dataset.id == id));
  const sp = $('#split'); if (sp) sp.classList.add('show');
}
function closeDetail(){
  const sp = $('#split'); if (sp) sp.classList.remove('show');
  if (history.state && history.state.lead) history.back();
}
function syncRow(id, status){
  const el = $('#lead-'+id); if (el){ el.dataset.status = status; localFilter(); }
}
document.addEventListener('htmx:afterSwap', e => {
  const d = e.target && e.target.id === 'detail' ? $('.detin', e.target) : null;
  if (d){
    const id = d.dataset.lead;
    syncRow(id, d.dataset.status);
    selectLead(id);
    if (matchMedia('(max-width:760px)').matches && !(history.state && history.state.lead)) history.pushState({lead:id}, '');
    e.target.scrollTop = 0;
  }
});
window.addEventListener('popstate', () => { const sp = $('#split'); if (sp) sp.classList.remove('show'); });
document.addEventListener('keydown', e => {
  if (e.key==='/' && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)){ const g = $('#gsearch'); if (g){ e.preventDefault(); g.focus(); } }
  if (e.key==='Escape'){ const sp = $('#split'); if (sp && sp.classList.contains('show') && matchMedia('(max-width:760px)').matches) closeDetail(); }
  if ((e.key==='j' || e.key==='k') && $('#leadlist') && !/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName)){
    const vis = $$('#leadlist .lead').filter(el => el.style.display!=='none'), cur = vis.findIndex(el => el.classList.contains('sel'));
    const nx = vis[Math.max(0, Math.min(vis.length-1, cur + (e.key==='j' ? 1 : -1)))]; if (nx){ nx.click(); nx.scrollIntoView({block:'nearest'}); }
  }
  if (e.key==='Enter' && document.activeElement.classList.contains('lead')) document.activeElement.click();
});
document.addEventListener('htmx:responseError', () => toast('Something went wrong. Try again.'));
document.addEventListener('htmx:sendError', () => toast('Cannot reach GigSonar. Is it still running?'));

/* ---- page lifecycle (runs on first load and after every boosted navigation) ---- */
function initPage(){
  const page = ($('#page')||{dataset:{}}).dataset.page;
  $$('[data-nav]').forEach(a => a.classList.toggle('on', a.dataset.nav === page));
  syncThemeButtons();
  if ($('#leadlist')){
    tabF = 'all'; kwQ = ''; localFilter();
    if (matchMedia('(min-width:761px)').matches && !$('#leadlist .lead.sel')){ const f = $$('#leadlist .lead').find(el => el.style.display!=='none'); if (f) f.click(); }
  }
}
document.addEventListener('htmx:afterSettle', e => { if (e.target && (e.target.id === 'page')) initPage(); });
document.addEventListener('DOMContentLoaded', initPage);

/* ---- live radar: new leads stream in over SSE (one connection for the whole app) ---- */
try {
  const es = new EventSource('/events');
  es.addEventListener('lead', ev => {
    $$('.newcnt').forEach(c => c.textContent = parseInt(c.textContent||'0') + 1);
    const list = $('#leadlist'); if (!list) return;
    const tpl = document.createElement('template'); tpl.innerHTML = ev.data.trim();
    const node = tpl.content.firstElementChild; htmx.process(node);
    list.prepend(node); localFilter();
    toast('New lead: ' + node.querySelector('.t').textContent.trim().slice(0,60));
  });
} catch(e) {}
