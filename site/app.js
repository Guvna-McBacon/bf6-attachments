const $ = id => document.getElementById(id);
const el = (tag, cls, text) => {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text != null) e.textContent = text;
  return e;
};
const PLURAL = { 'Assault Rifle': 'Assault rifles', SMG: 'SMGs', LMG: 'LMGs', Carbine: 'Carbines', DMR: 'DMRs',
  'Sniper Rifle': 'Sniper rifles', Sidearm: 'Sidearms', Shotgun: 'Shotguns' };
const LIMIT = 100;
const key = slot => slot.toLowerCase().replace(/ /g, '-'); // slot name as used in links

let guns = [], texts = [], gun = null, view = 'list', slot = 'All', message = '';
let picked = {};          // slot -> attachment id, or null when empty
const open = new Set();   // slots whose comparison table is open in the build maker

// ---------- shared pieces ----------

function buttons(box, list, on, pick) {
  box.replaceChildren(...list.map(([value, label]) => {
    const b = el('button', '', label);
    b.type = 'button';
    b.setAttribute('aria-pressed', value === on);
    b.onclick = () => {
      const i = [...box.children].indexOf(b);
      pick(value);
      box.children[i]?.focus({ preventScroll: true });
    };
    return b;
  }));
}

const lines = (list, cls, label) => {
  const d = el('div', cls);
  if (list) d.append(el('div', 'lab', label));
  (list || []).forEach(x => d.append(el('div', '', x)));
  return d;
};

/** Rows of attachments. `title` names a row; `action` can add a control under it. */
function table(rows, { first = 'Attachment', title = r => r.n, action } = {}) {
  const t = el('table'), head = t.createTHead().insertRow(), body = t.createTBody();
  for (const x of [first, 'Points', 'Adds', 'Takes away']) {
    const c = el('th', '', x);
    c.scope = 'col';
    head.append(c);
  }
  for (const r of rows) {
    const tr = body.insertRow(), a = tr.insertCell();
    a.append(el('b', '', title(r)));
    if (r.f) a.append(' ', el('span', 'tag', 'Default'));
    (r.i || []).forEach(x => a.append(el('div', 'note', x)));
    if ($('dsc').checked && r.d != null) a.append(el('div', 'desc', texts[r.d]));
    if (action) a.append(action(r));
    tr.insertCell().textContent = r.p;
    for (const [list, cls] of [[r.a, 'up'], [r.t, 'dn']]) {
      const c = tr.insertCell();
      c.className = cls;
      (list || []).forEach(x => c.append(el('div', '', x)));
    }
  }
  return t;
}

const slotsOf = g => {
  const m = new Map();
  for (const r of g.rows) m.has(r.s) ? m.get(r.s).push(r) : m.set(r.s, [r]);
  for (const list of m.values()) {
    list.sort((a, b) => (b.f || 0) - (a.f || 0) || a.p - b.p || a.n.localeCompare(b.n));
  }
  return m;
};

// ---------- attachment list ----------

function drawSearch(text) {
  const q = text.toLowerCase(), hits = new Map();
  for (const g of guns) for (const r of g.rows) {
    if (!r.n.toLowerCase().includes(q)) continue;
    if (!hits.has(r.n)) hits.set(r.n, []);
    hits.get(r.n).push({ ...r, gun: g.name });
  }
  const n = hits.size;
  $('ttl').textContent = n ? `${n} attachment${n > 1 ? 's' : ''} matching "${text}"` : 'No attachment by that name';
  $('sub').textContent = n > 8 ? 'Showing the first 8. Type more to narrow it down.'
    : n ? 'Every gun that can use it.' : 'Try a shorter word, such as stubby, suppressor or laser.';
  for (const [name, rows] of [...hits].slice(0, 8)) {
    $('out').append(el('h3', '', name), table(rows, { first: 'Gun', title: r => r.gun }));
  }
}

function drawList() {
  const slots = slotsOf(gun);
  if (slot !== 'All' && !slots.has(slot)) slot = 'All';
  $('ttl').textContent = gun.name;
  $('sub').textContent = `${gun.rows.length} attachments across ${slots.size} slots`;
  buttons($('slot'), [['All', 'All slots'], ...[...slots].map(([k, v]) => [k, `${k} (${v.length})`])], slot,
    s => { slot = s; draw(); });
  for (const [name, rows] of slots) {
    if (slot !== 'All' && name !== slot) continue;
    const plain = name === 'Scope' ? rows.filter(r => !r.a && !r.t && !r.i) : [];
    const rest = rows.filter(r => !plain.includes(r));
    $('out').append(el('h3', '', name));
    if (rest.length) $('out').append(table(rest));
    if (plain.length) {
      const p = el('p', 'plain');
      p.append(el('b', '', 'No bonus or penalty: '), plain.map(r => `${r.n} (${r.p})`).join(', ') + '. Points in brackets.');
      $('out').append(p);
    }
  }
}

// ---------- build maker ----------

const find = (s, id) => gun.rows.find(r => r.s === s && r.k === id);
const standard = s => gun.rows.find(r => r.s === s && r.f)?.k ?? null;
const chosen = s => (picked[s] == null ? null : find(s, picked[s]));
/** Every rule must hold; any one of a rule's parts satisfies it. */
const fits = r => (r.q || []).every(rule => rule.some(([s, id]) => (id === 'none' ? null : id) === (picked[s] ?? null)));
/** Slots that share one mount, so only one of them can be filled. */
const mount = s => gun.rails.find(m => m.includes(s)) || [s];
const needText = r => `needs a different ${[...new Set(r.q.flat().map(q => q[0].toLowerCase()))].join(' or ')}`;

function startBuild() {
  picked = {};
  for (const r of gun.rows) if (r.f) picked[r.s] = r.k;
}

/** Take off parts whose requirement is no longer met. Returns their names. */
function settle() {
  const gone = [];
  for (let again = true; again;) {
    again = false;
    for (const s of Object.keys(picked)) {
      const r = chosen(s);
      if (!r || fits(r)) continue;
      gone.push(r.n);
      picked[s] = standard(s) === r.k ? null : standard(s);
      again = true;
    }
  }
  return gone;
}

function choose(s, id) {
  for (const other of mount(s)) if (other !== s) picked[other] = null;
  picked[s] = id ?? standard(s);
  const gone = settle();
  message = gone.length ? `Removed because it no longer fits: ${gone.join(', ')}.` : '';
  history.replaceState(null, '', hash());
  draw();
}

function hash() {
  if (view === 'list') return `#list/${gun.id}`;
  const parts = Object.keys(picked).filter(s => picked[s] && picked[s] !== standard(s))
    .map(s => `${key(s)}=${encodeURIComponent(picked[s])}`);
  return `#build/${gun.id}${parts.length ? '?' + parts.join('&') : ''}`;
}

function readBuild(query) {
  startBuild();
  let missing = 0;
  for (const [k, id] of new URLSearchParams(query)) {
    const s = gun.rows.find(r => key(r.s) === k)?.s;
    if (s && find(s, id)) {
      for (const other of mount(s)) picked[other] = null;
      picked[s] = id;
    } else missing++;
  }
  missing += settle().length;
  message = missing ? `${missing} part${missing > 1 ? 's' : ''} in this link no longer fit${missing > 1 ? '' : 's'} this gun and ${missing > 1 ? 'were' : 'was'} left out.` : '';
}

function drawPart(names, slots) {
  const box = el('section', 'part'), left = el('div'), sel = el('select'), id = key(names[0]);
  const label = names.length > 1 ? `${names.join(' or ')} (one only)` : names[0];
  const now = names.map(chosen).find(Boolean) || null;
  const lab = el('label', '', label);
  sel.id = lab.htmlFor = 'part-' + id;
  if (!names.some(standard)) sel.append(new Option('None (0)', ''));
  for (const s of names) {
    const group = names.length > 1 ? el('optgroup') : sel;
    if (group !== sel) { group.label = s; sel.append(group); }
    for (const r of slots.get(s)) {
      const ok = fits(r), o = new Option(`${r.n} (${r.p})${ok ? '' : ', ' + needText(r)}`, `${s}/${r.k}`);
      o.disabled = !ok;
      o.selected = r === now;
      group.append(o);
    }
  }
  sel.onchange = () => {
    const [s, k] = sel.value ? sel.value.split('/') : [names[0], null];
    choose(s, k);
    $(sel.id)?.focus({ preventScroll: true });
  };
  const cmp = el('button', 'cmp', open.has(id) ? 'Hide comparison' : 'Compare all');
  cmp.type = 'button';
  cmp.id = 'cmp-' + id;
  cmp.setAttribute('aria-expanded', open.has(id));
  cmp.onclick = () => { open.has(id) ? open.delete(id) : open.add(id); draw(); $(cmp.id).focus({ preventScroll: true }); };
  left.append(lab, sel);
  if (now?.f) left.append(el('div', 'note', 'Comes with the gun.'));
  (now?.i || []).forEach(x => left.append(el('div', 'note', x)));
  if (now && $('dsc').checked && now.d != null) left.append(el('div', 'desc', texts[now.d]));
  left.append(cmp);
  box.append(left, lines(now?.a, 'up', 'Adds'), lines(now?.t, 'dn', 'Takes away'));
  if (open.has(id)) {
    const all = el('div', 'all');
    for (const s of names) {
      if (names.length > 1) all.append(el('h3', '', s));
      all.append(table(slots.get(s), { action: r => {
        const b = el('button', r === now ? 'go' : '', r === now ? 'Fitted' : 'Fit this');
        b.type = 'button';
        b.id = `fit-${id}-${key(s)}-${r.k}`;
        b.disabled = !fits(r);
        b.setAttribute('aria-label', `${b.textContent}: ${r.n}`);
        b.onclick = () => { if (r === now) return; choose(s, r.k); $(b.id)?.focus({ preventScroll: true }); };
        return b;
      } }));
    }
    box.append(all);
  }
  return box;
}

function drawBuild() {
  const slots = slotsOf(gun), done = new Set();
  const used = [...slots.keys()].reduce((n, s) => n + (chosen(s)?.p || 0), 0);
  $('ttl').textContent = `Build: ${gun.name}`;
  $('sub').textContent = 'Pick parts below. Each part shows its own effect on the gun as it comes, so do not add the numbers together.';
  $('used').textContent = `${used} / ${LIMIT}`;
  $('left').textContent = used > LIMIT ? `Over by ${used - LIMIT} points. Remove or swap a part.` : `${LIMIT - used} points left`;
  $('meter').value = Math.min(used, LIMIT);
  $('bar').classList.toggle('over', used > LIMIT);
  for (const s of slots.keys()) {
    if (done.has(s)) continue;
    const names = mount(s).filter(x => slots.has(x));
    names.forEach(x => done.add(x));
    $('out').append(drawPart(names, slots));
  }
}

$('copy').onclick = async () => {
  const url = location.href.split('#')[0] + hash();
  try {
    await navigator.clipboard.writeText(url);
    $('copy').textContent = 'Link copied';
    setTimeout(() => { $('copy').textContent = 'Copy link to this build'; }, 2000);
  } catch { // clipboard blocked: show the link to copy by hand
    $('link').hidden = false;
    $('link').value = url;
    $('link').select();
  }
};
$('reset').onclick = () => { startBuild(); message = ''; history.replaceState(null, '', hash()); draw(); };

// ---------- page ----------

function draw() {
  const building = view === 'build', q = building ? '' : $('q').value.trim();
  $('out').replaceChildren();
  $('slot').replaceChildren();
  $('q').hidden = building;
  $('bar').hidden = !building;
  $('link').hidden = true;
  $('msg').hidden = !message;
  $('msg').textContent = message;
  $('navList').href = `#list/${gun.id}`;
  $('navBuild').href = `#build/${gun.id}`;
  for (const [id, on] of [['navList', !building], ['navBuild', building]]) {
    on ? $(id).setAttribute('aria-current', 'page') : $(id).removeAttribute('aria-current');
  }
  buttons($('cls'), [...new Set(guns.map(g => g.cls))].map(c => [c, PLURAL[c] || c]), q ? null : gun.cls,
    c => go(guns.find(g => g.cls === c)));
  buttons($('wpn'), guns.filter(g => g.cls === gun.cls).map(g => [g.id, g.name]), q ? null : gun.id,
    id => go(guns.find(g => g.id === id)));
  document.title = building ? `${gun.name} build, Battlefield 6` : `${gun.name} attachments, Battlefield 6`;
  if (building) drawBuild(); else if (q) drawSearch(q); else drawList();
}

function go(g) {
  gun = g;
  $('q').value = '';
  message = '';
  open.clear();
  startBuild();
  try { localStorage.bf6gun = g.id; } catch { /* storage can be blocked */ }
  history.replaceState(null, '', hash());
  draw();
}

/** Links look like #list/sgx or #build/sgx?muzzle=flash_hider&grip=... */
function route() {
  const [, page, id, query] = location.hash.match(/^#(list|build)(?:\/([^?]*))?(?:\?(.*))?$/) || [];
  let last;
  try { last = localStorage.bf6gun; } catch { /* storage can be blocked */ }
  const asked = guns.find(g => g.id === id);
  view = page || 'list';
  gun = asked || gun || guns.find(g => g.id === last) || guns[0];
  open.clear();
  $('q').value = '';
  message = '';
  if (view === 'build' && asked) readBuild(query); else startBuild();
  if (id && !asked) message = 'That gun is not in the current data, so here is another one.';
  draw();
}

const day = iso => new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'long', year: 'numeric' });
async function get(name) {
  const r = await fetch(`data/${name}.json`, { cache: 'no-cache' });
  if (!r.ok) throw new Error(`${name}: ${r.status}`);
  return r.json();
}

let timer;
$('q').addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(draw, 150); });
$('dsc').addEventListener('change', draw);

get('meta').then(m => {
  $('when').textContent = (m.patch ? `Game version ${m.patch}. ` : '')
    + `Numbers last changed ${day(m.changed)}, last checked ${day(m.checked)}.`;
  $('intro').textContent = `What every attachment adds and takes away on each of the ${m.guns} guns, compared with the gun as it comes.`;
}).catch(() => {});

get('attachments').then(d => {
  ({ guns, texts } = d);
  route();
  addEventListener('hashchange', route);
}).catch(e => {
  console.error(e);
  $('ttl').textContent = 'The list did not load';
  $('sub').textContent = 'Reload the page to try again.';
});
