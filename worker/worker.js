// Shared Chapter API: Google login, reading sync across devices, ratings/reviews, chapter comments, community posts.
// Runs on Cloudflare Workers (free plan) with a D1 database bound as DB.
// Phone notifications use Web Push; VAPID_JWK (a P-256 private key as JSON) is a Worker secret, never in this file.
// Settings (Worker variables): GOOGLE_CLIENT_ID, ORIGINS (comma list), ADMINS (comma list of Google account ids).

const json = (data, status = 200, h = {}) => new Response(JSON.stringify(data), { status, headers: { 'content-type': 'application/json; charset=utf-8', ...h } });
const now = () => Date.now();
const DAY = 86400000;

function cors(req, env) {
  const o = req.headers.get('origin') || '';
  const ok = (env.ORIGINS || 'https://sharedchapter.org').split(',').map(s => s.trim());
  const allow = ok.includes(o) ? o : ok[0];
  return { 'access-control-allow-origin': allow, 'access-control-allow-headers': 'content-type, authorization', 'access-control-allow-methods': 'GET, POST, DELETE, OPTIONS', 'access-control-max-age': '86400', vary: 'origin' };
}

// ---- Google sign-in: check the ID token's signature against Google's public keys ----
let jwks = null, jwksAt = 0;
async function googleKeys() {
  if (jwks && now() - jwksAt < 3600000) return jwks;
  const r = await fetch('https://www.googleapis.com/oauth2/v3/certs');
  jwks = (await r.json()).keys; jwksAt = now();
  return jwks;
}
const b64u = s => Uint8Array.from(atob(s.replace(/-/g, '+').replace(/_/g, '/') + '='.repeat((4 - s.length % 4) % 4)), c => c.charCodeAt(0));
export async function verifyGoogle(token, env) {
  const [h, p, s] = token.split('.');
  if (!s) throw new Error('bad token');
  const head = JSON.parse(new TextDecoder().decode(b64u(h)));
  const body = JSON.parse(new TextDecoder().decode(b64u(p)));
  const jwk = (await googleKeys()).find(k => k.kid === head.kid);
  if (!jwk || head.alg !== 'RS256') throw new Error('unknown key');
  const key = await crypto.subtle.importKey('jwk', jwk, { name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256' }, false, ['verify']);
  const ok = await crypto.subtle.verify('RSASSA-PKCS1-v1_5', key, b64u(s), new TextEncoder().encode(h + '.' + p));
  if (!ok) throw new Error('bad signature');
  if (!['accounts.google.com', 'https://accounts.google.com'].includes(body.iss)) throw new Error('bad issuer');
  if (body.aud !== env.GOOGLE_CLIENT_ID) throw new Error('wrong app');
  if (body.exp * 1000 < now()) throw new Error('expired');
  return body;
}

// Google sign-in from our own button: an access token from Google's popup. Check it was issued to this app, then read the profile.
export async function verifyAccess(tok, env) {
  const ti = await (await fetch('https://oauth2.googleapis.com/tokeninfo?access_token=' + encodeURIComponent(tok))).json();
  if (ti.error || !(ti.aud === env.GOOGLE_CLIENT_ID || ti.azp === env.GOOGLE_CLIENT_ID)) throw new Error('wrong app');
  if (!(+ti.expires_in > 0)) throw new Error('expired');
  const u = await (await fetch('https://openidconnect.googleapis.com/v1/userinfo', { headers: { authorization: 'Bearer ' + tok } })).json();
  if (!u.sub || (ti.sub && ti.sub !== u.sub)) throw new Error('no profile');
  return u;
}

async function who(req, env) {
  const a = req.headers.get('authorization') || '';
  const t = a.startsWith('Bearer ') ? a.slice(7) : null;
  if (!t) return null;
  const u = await env.DB.prepare('SELECT u.id, u.name, u.pic, u.banned FROM sessions s JOIN users u ON u.id = s.uid WHERE s.token = ?').bind(t).first();
  if (!u) return null;
  u.token = t; u.admin = (env.ADMINS || '').split(',').map(s => s.trim()).includes(u.id);
  return u;
}

const clean = (s, n) => String(s || '').replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/g, '').trim().slice(0, n);
const okSlug = s => /^[a-z0-9-]{1,80}$/.test(s || '');
const okCh = s => /^[0-9]{1,4}$/.test(String(s || ''));

// ---- Web Push (RFC 8291 encryption, RFC 8292 VAPID) ----
const b64 = b => btoa(String.fromCharCode(...new Uint8Array(b))).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
const cat = (...a) => { const o = new Uint8Array(a.reduce((n, x) => n + x.length, 0)); let i = 0; for (const x of a) { o.set(x, i); i += x.length; } return o; };
const EC = { name: 'ECDH', namedCurve: 'P-256' }, enc = s => new TextEncoder().encode(s);
const hkdf = async (salt, ikm, info, n) => new Uint8Array(await crypto.subtle.deriveBits({ name: 'HKDF', hash: 'SHA-256', salt, info }, await crypto.subtle.importKey('raw', ikm, 'HKDF', false, ['deriveBits']), n * 8));
const vapidPub = env => { if (!env.VAPID_JWK) return ''; const k = JSON.parse(env.VAPID_JWK); return b64(cat(new Uint8Array([4]), b64u(k.x), b64u(k.y))); };
export async function encryptPush(text, p256dh, auth, pair, salt) {   // pair and salt are passed in only by the test
  const ua = b64u(p256dh);
  pair = pair || await crypto.subtle.generateKey(EC, true, ['deriveBits']); salt = salt || crypto.getRandomValues(new Uint8Array(16));
  const as = new Uint8Array(await crypto.subtle.exportKey('raw', pair.publicKey));
  const secret = new Uint8Array(await crypto.subtle.deriveBits({ name: 'ECDH', public: await crypto.subtle.importKey('raw', ua, EC, false, []) }, pair.privateKey, 256));
  const ikm = await hkdf(b64u(auth), secret, cat(enc('WebPush: info\0'), ua, as), 32);
  const key = await crypto.subtle.importKey('raw', await hkdf(salt, ikm, enc('Content-Encoding: aes128gcm\0'), 16), 'AES-GCM', false, ['encrypt']);
  const iv = await hkdf(salt, ikm, enc('Content-Encoding: nonce\0'), 12);
  const ct = new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv }, key, cat(enc(text), new Uint8Array([2]))));
  return cat(salt, new Uint8Array([0, 0, 16, 0, 65]), as, ct);
}
const PUSH_HOST = /^https:\/\/(fcm\.googleapis\.com|[a-z0-9.-]+\.push\.services\.mozilla\.com|[a-z0-9.-]+\.push\.apple\.com|[a-z0-9.-]+\.notify\.windows\.com)\//;
async function push(env, subs, msg) {
  if (!env.VAPID_JWK || !subs.length) return 0;
  const jwk = JSON.parse(env.VAPID_JWK), pub = vapidPub(env), jwts = {};
  const sk = await crypto.subtle.importKey('jwk', { kty: 'EC', crv: 'P-256', x: jwk.x, y: jwk.y, d: jwk.d }, { name: 'ECDSA', namedCurve: 'P-256' }, false, ['sign']);
  const text = JSON.stringify(msg), gone = [];
  const jwt = async aud => { const h = b64(enc('{"typ":"JWT","alg":"ES256"}')) + '.' + b64(enc(JSON.stringify({ aud, exp: Math.floor(now() / 1000) + 43200, sub: 'https://sharedchapter.org' }))); return h + '.' + b64(await crypto.subtle.sign({ name: 'ECDSA', hash: 'SHA-256' }, sk, enc(h))); };
  let ok = 0;
  for (const s of subs) {
    try {
      const aud = new URL(s.endpoint).origin; jwts[aud] = jwts[aud] || await jwt(aud);
      const r = await fetch(s.endpoint, { method: 'POST', headers: { ttl: '172800', 'content-encoding': 'aes128gcm', 'content-type': 'application/octet-stream', authorization: `vapid t=${jwts[aud]}, k=${pub}` }, body: await encryptPush(text, s.p256dh, s.auth) });
      if (r.status === 404 || r.status === 410) gone.push(s.endpoint); else if (r.ok) ok++;
    } catch (e) { /* one bad address must not stop the rest */ }
  }
  if (gone.length) await env.DB.batch(gone.map(x => env.DB.prepare('DELETE FROM subs WHERE endpoint = ?').bind(x)));
  return ok;
}

async function state(env, uid) {
  const pr = await env.DB.prepare('SELECT k, p, t FROM progress WHERE uid = ?').bind(uid).all();
  const pf = await env.DB.prepare('SELECT data, t FROM prefs WHERE uid = ?').bind(uid).first();
  const progress = {};
  for (const r of pr.results) progress[r.k] = { p: r.p, y: r.p, t: r.t };
  return { progress, prefs: pf ? JSON.parse(pf.data) : {}, prefsT: pf ? pf.t : 0 };
}

async function route(req, env, url, ctx) {
  const m = req.method, path = url.pathname;
  const body = m === 'POST' ? await req.json().catch(() => ({})) : {};

  if (path === '/' ) return json({ ok: true, service: 'Shared Chapter API' });
  if (path === '/config') return json({ googleClientId: env.GOOGLE_CLIENT_ID || '', pushKey: vapidPub(env) });

  if (path === '/auth/google' && m === 'POST') {
    let g;
    try { g = body.access_token ? await verifyAccess(String(body.access_token), env) : await verifyGoogle(String(body.credential || ''), env); } catch (e) { return json({ error: 'login failed: ' + e.message }, 401); }
    await env.DB.prepare('INSERT INTO users (id, name, pic, created) VALUES (?1, ?2, ?3, ?4) ON CONFLICT(id) DO UPDATE SET name = ?2, pic = ?3')
      .bind(g.sub, clean(g.name || g.given_name || 'வாசகர்', 60), clean(g.picture, 300), now()).run();
    const token = [...crypto.getRandomValues(new Uint8Array(32))].map(b => b.toString(16).padStart(2, '0')).join('');
    await env.DB.prepare('INSERT INTO sessions (token, uid, created) VALUES (?, ?, ?)').bind(token, g.sub, now()).run();
    return json({ token, user: { id: g.sub, name: clean(g.name || 'வாசகர்', 60), pic: g.picture || '' } });
  }

  // ---- public reads ----
  if (path === '/ratings' && m === 'GET') {
    const r = await env.DB.prepare('SELECT slug, ROUND(AVG(stars), 1) AS avg, COUNT(*) AS n FROM reviews WHERE hidden = 0 GROUP BY slug').all();
    const out = {}; for (const x of r.results) out[x.slug] = [x.avg, x.n];
    return json(out, 200, { 'cache-control': 'public, max-age=120' });
  }
  if (path === '/reviews' && m === 'GET') {
    const slug = url.searchParams.get('slug');
    if (!okSlug(slug)) return json({ error: 'slug' }, 400);
    const s = await env.DB.prepare('SELECT ROUND(AVG(stars), 1) AS avg, COUNT(*) AS n FROM reviews WHERE slug = ? AND hidden = 0').bind(slug).first();
    const r = await env.DB.prepare("SELECT r.uid, u.name, u.pic, r.stars, r.body, r.t FROM reviews r JOIN users u ON u.id = r.uid WHERE r.slug = ? AND r.hidden = 0 ORDER BY (r.body != '') DESC, r.t DESC LIMIT 50").bind(slug).all();
    return json({ avg: s.avg || 0, n: s.n || 0, list: r.results });
  }
  if (path === '/comments' && m === 'GET') {
    const slug = url.searchParams.get('slug'), ch = url.searchParams.get('ch');
    if (!okSlug(slug) || !okCh(ch)) return json({ error: 'page' }, 400);
    const r = await env.DB.prepare('SELECT c.id, c.uid, u.name, u.pic, c.body, c.t FROM comments c JOIN users u ON u.id = c.uid WHERE c.slug = ? AND c.ch = ? AND c.hidden = 0 ORDER BY c.t ASC LIMIT 300').bind(slug, String(ch)).all();
    return json({ list: r.results });
  }

  // ---- reading counts: one count per book per device per day (the site sends it), no personal data ----
  if (path === '/view' && m === 'POST') {
    const b = body;
    if (!okSlug(b.slug)) return json({ error: 'slug' }, 400);
    const day = new Date().toISOString().slice(0, 10);
    await env.DB.prepare('INSERT INTO views (slug, day, n) VALUES (?, ?, 1) ON CONFLICT(slug, day) DO UPDATE SET n = n + 1').bind(b.slug, day).run();
    return json({ ok: true });
  }
  if (path === '/popular' && m === 'GET') {
    const since = new Date(Date.now() - 14 * 864e5).toISOString().slice(0, 10);
    const r = await env.DB.prepare('SELECT slug, SUM(n) AS n FROM views WHERE day >= ? GROUP BY slug ORDER BY n DESC LIMIT 10').bind(since).all();
    return json(r.results, 200, { 'cache-control': 'public, max-age=300' });
  }

  // ---- community: text posts about books (hidden: 0 shown, 1 removed by the admin, 2 held after reports) ----
  if (path === '/feed' && m === 'GET') {
    const v = await who(req, env), g = k => url.searchParams.get(k), uid = v ? v.id : '';
    const w = [], a = [uid];
    if (g('held')) { if (!v || !v.admin) return json({ error: 'not found' }, 404); w.push('(p.hidden = 2 OR (p.hidden = 0 AND EXISTS (SELECT 1 FROM reports x WHERE x.pid = p.id)))'); }
    else w.push('p.hidden = 0');
    if (g('id')) { w.push('p.id = ?'); a.push(+g('id') || 0); }
    if (g('slug')) { if (!okSlug(g('slug'))) return json({ error: 'slug' }, 400); w.push('p.slug = ?'); a.push(g('slug')); }
    if (g('before')) { w.push('p.id < ?'); a.push(+g('before') || 0); }
    const r = await env.DB.prepare(`SELECT p.id, p.uid, u.name, u.pic, p.slug, p.ch, p.quote, p.body, p.t, p.hidden,
      (SELECT COUNT(*) FROM likes l WHERE l.pid = p.id) AS likes, EXISTS (SELECT 1 FROM likes l WHERE l.pid = p.id AND l.uid = ?) AS mine,
      (SELECT COUNT(*) FROM replies c WHERE c.pid = p.id AND c.hidden = 0) AS replies
      FROM posts p JOIN users u ON u.id = p.uid WHERE ${w.join(' AND ')} ORDER BY p.id DESC LIMIT 20`).bind(...a).all();
    return json({ list: r.results });
  }
  const rl = path.match(/^\/posts\/(\d{1,12})\/replies$/);
  if (rl && m === 'GET') {
    const r = await env.DB.prepare('SELECT c.id, c.uid, u.name, u.pic, c.body, c.t FROM replies c JOIN posts p ON p.id = c.pid JOIN users u ON u.id = c.uid WHERE c.pid = ? AND c.hidden = 0 AND p.hidden = 0 ORDER BY c.id LIMIT 200').bind(+rl[1]).all();
    return json({ list: r.results });
  }

  // ---- notifications: what this phone wants to hear about (works without signing in; replies need an account) ----
  if (path === '/push/sub' && m === 'POST') {
    const s = body.sub || {}, k = s.keys || {}, ep = String(s.endpoint || '');
    let good = ep.length < 1000 && PUSH_HOST.test(ep);
    try { good = good && b64u(k.p256dh).length === 65 && b64u(k.auth).length === 16; } catch (e) { good = false; }
    if (!good) return json({ error: 'bad subscription' }, 400);
    const v = await who(req, env);
    if ((await env.DB.prepare('SELECT COUNT(*) AS n FROM subs').first()).n > 50000) return json({ error: 'full' }, 503);
    await env.DB.prepare('INSERT INTO subs (endpoint, p256dh, auth, uid, books, replies, t) VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7) ON CONFLICT(endpoint) DO UPDATE SET p256dh = ?2, auth = ?3, uid = ?4, books = ?5, replies = ?6, t = ?7')
      .bind(ep, k.p256dh, k.auth, v ? v.id : null, body.books ? 1 : 0, v && body.replies ? 1 : 0, now()).run();
    return json({ ok: true });
  }
  if (path === '/push/unsub' && m === 'POST') { await env.DB.prepare('DELETE FROM subs WHERE endpoint = ?').bind(String(body.endpoint || '')).run(); return json({ ok: true }); }

  // ---- signed-in ----
  const u = await who(req, env);
  if (!u) return json({ error: 'login needed' }, 401);

  if (path === '/me' && m === 'GET') return json({ user: { id: u.id, name: u.name, pic: u.pic, admin: u.admin }, ...(await state(env, u.id)) });
  if (path === '/logout' && m === 'POST') { await env.DB.prepare('DELETE FROM sessions WHERE token = ?').bind(u.token).run(); return json({ ok: true }); }

  if (path === '/progress' && m === 'DELETE') { await env.DB.prepare('DELETE FROM progress WHERE uid = ?').bind(u.id).run(); return json({ ok: true }); }
  if (path === '/push/count' && m === 'GET' && u.admin) return json(await env.DB.prepare('SELECT COUNT(*) AS n FROM subs WHERE books = 1').first());
  if (path === '/push/send' && m === 'POST' && u.admin) {   // sent in small steps, as one run on the free plan may only do so much; the page asks again until next is 0
    const title = clean(body.title, 80), text = clean(body.body, 200), link = /^\/[a-z0-9\/?=&-]*$/.test(body.url || '') && !String(body.url).startsWith('//') ? body.url : '/';
    if (!title) return json({ error: 'தலைப்பை எழுதுங்கள்.' }, 400);
    const r = await env.DB.prepare('SELECT rowid AS id, endpoint, p256dh, auth FROM subs WHERE books = 1 AND rowid > ? ORDER BY rowid LIMIT 12').bind(+body.after || 0).all();
    const sent = await push(env, r.results, { title, body: text, url: link, tag: 'books' });
    return json({ sent, next: r.results.length === 12 ? r.results[11].id : 0 });
  }

  if (path === '/sync' && m === 'POST') {
    // progress: newer time wins per chapter. prefs: newer copy wins, saved books are merged.
    const inP = body.progress && typeof body.progress === 'object' ? body.progress : {};
    const keys = Object.keys(inP).filter(k => /^[a-z0-9-]{1,80}\/[0-9]{1,4}$/.test(k)).slice(0, 3000);
    const stmts = keys.map(k => env.DB.prepare('INSERT INTO progress (uid, k, p, t) VALUES (?1, ?2, ?3, ?4) ON CONFLICT(uid, k) DO UPDATE SET p = ?3, t = ?4 WHERE excluded.t > progress.t')
      .bind(u.id, k, Math.max(0, Math.min(1, +inP[k].p || 0)), Math.min(now() + DAY, +inP[k].t || 0)));
    for (let i = 0; i < stmts.length; i += 50) await env.DB.batch(stmts.slice(i, i + 50));
    const cur = await state(env, u.id);
    if (body.prefs && typeof body.prefs === 'object') {
      const inT = Math.min(now() + DAY, +body.prefsT || 0);
      const a = cur.prefs.saved || [], b = Array.isArray(body.prefs.saved) ? body.prefs.saved.filter(okSlug) : [];
      const removed = Array.isArray(body.prefs.removed) ? body.prefs.removed : [];
      const merged = inT >= cur.prefsT ? { ...cur.prefs, ...body.prefs } : { ...body.prefs, ...cur.prefs };
      merged.saved = [...new Set([...(inT >= cur.prefsT ? b : a), ...(inT >= cur.prefsT ? a : b)])].filter(s => !removed.includes(s)).slice(0, 500);
      delete merged.removed;
      const data = JSON.stringify(merged).slice(0, 20000);
      await env.DB.prepare('INSERT INTO prefs (uid, data, t) VALUES (?1, ?2, ?3) ON CONFLICT(uid) DO UPDATE SET data = ?2, t = ?3').bind(u.id, data, Math.max(inT, cur.prefsT)).run();
      cur.prefs = merged; cur.prefsT = Math.max(inT, cur.prefsT);
    }
    return json(cur);
  }

  if (u.banned) return json({ error: 'blocked' }, 403);

  if (path === '/reviews' && m === 'POST') {
    const slug = body.slug, stars = Math.round(+body.stars);
    if (!okSlug(slug) || !(stars >= 1 && stars <= 5)) return json({ error: 'bad review' }, 400);
    await env.DB.prepare('INSERT INTO reviews (uid, slug, stars, body, t) VALUES (?1, ?2, ?3, ?4, ?5) ON CONFLICT(uid, slug) DO UPDATE SET stars = ?3, body = ?4, t = ?5')
      .bind(u.id, slug, stars, clean(body.body, 2000), now()).run();
    return json({ ok: true });
  }
  if (path === '/reviews' && m === 'DELETE') {
    const slug = url.searchParams.get('slug'), uid = u.admin && url.searchParams.get('uid') ? url.searchParams.get('uid') : u.id;
    await env.DB.prepare('DELETE FROM reviews WHERE uid = ? AND slug = ?').bind(uid, slug).run();
    return json({ ok: true });
  }
  if (path === '/comments' && m === 'POST') {
    const slug = body.slug, ch = String(body.ch), text = clean(body.body, 1500);
    if (!okSlug(slug) || !okCh(ch) || !text) return json({ error: 'bad comment' }, 400);
    const c = await env.DB.prepare('SELECT COUNT(*) AS n FROM comments WHERE uid = ? AND t > ?').bind(u.id, now() - DAY).first();
    if (c.n >= 30 && !u.admin) return json({ error: 'இன்றைக்கு கருத்து வரம்பு முடிந்தது. நாளை மீண்டும் எழுதுங்கள்.' }, 429);
    const r = await env.DB.prepare('INSERT INTO comments (slug, ch, uid, body, t) VALUES (?, ?, ?, ?, ?) RETURNING id').bind(slug, ch, u.id, text, now()).first();
    return json({ ok: true, id: r.id });
  }
  const cm = path.match(/^\/comments\/(\d+)$/);
  if (cm && m === 'DELETE') {
    const q = u.admin ? env.DB.prepare('UPDATE comments SET hidden = 1 WHERE id = ?').bind(+cm[1]) : env.DB.prepare('DELETE FROM comments WHERE id = ? AND uid = ?').bind(+cm[1], u.id);
    await q.run();
    return json({ ok: true });
  }
  if (path === '/posts' && m === 'POST') {
    const quote = clean(body.quote, 600), text = clean(body.body, 1000), ch = okCh(body.ch) ? String(body.ch) : null;
    if (!okSlug(body.slug)) return json({ error: 'எந்த நூல் என்று தேர்ந்தெடுங்கள்.' }, 400);
    if (!quote && !text) return json({ error: 'ஏதாவது எழுதுங்கள்.' }, 400);
    const c = await env.DB.prepare('SELECT COUNT(*) AS n FROM posts WHERE uid = ? AND t > ?').bind(u.id, now() - DAY).first();
    if (c.n >= 10 && !u.admin) return json({ error: 'இன்றைக்குப் பதிவு வரம்பு முடிந்தது. நாளை மீண்டும் எழுதுங்கள்.' }, 429);
    const r = await env.DB.prepare('INSERT INTO posts (uid, slug, ch, quote, body, t) VALUES (?, ?, ?, ?, ?, ?) RETURNING id').bind(u.id, body.slug, ch, quote, text, now()).first();
    return json({ ok: true, id: r.id });
  }
  const pm = path.match(/^\/posts\/(\d{1,12})(?:\/(like|replies|report|restore))?$/);
  if (pm) {
    const id = +pm[1], act = pm[2];
    const p = await env.DB.prepare('SELECT uid, hidden FROM posts WHERE id = ?').bind(id).first();
    if (!p || (p.hidden && !u.admin)) return json({ error: 'இந்தப் பதிவு இப்போது இல்லை.' }, 404);
    if (!act && m === 'DELETE') {
      if (p.uid === u.id) await env.DB.batch(['posts WHERE id', 'likes WHERE pid', 'replies WHERE pid', 'reports WHERE pid'].map(x => env.DB.prepare(`DELETE FROM ${x} = ?`).bind(id)));
      else if (u.admin) await env.DB.prepare('UPDATE posts SET hidden = 1 WHERE id = ?').bind(id).run();
      else return json({ error: 'not yours' }, 403);
      return json({ ok: true });
    }
    if (act === 'like' && m === 'POST') {
      await env.DB.prepare(body.on ? 'INSERT OR IGNORE INTO likes (pid, uid) VALUES (?, ?)' : 'DELETE FROM likes WHERE pid = ? AND uid = ?').bind(id, u.id).run();
      return json({ ok: true });
    }
    if (act === 'replies' && m === 'POST') {
      const text = clean(body.body, 600);
      if (!text) return json({ error: 'ஏதாவது எழுதுங்கள்.' }, 400);
      const c = await env.DB.prepare('SELECT COUNT(*) AS n FROM replies WHERE uid = ? AND t > ?').bind(u.id, now() - DAY).first();
      if (c.n >= 50 && !u.admin) return json({ error: 'இன்றைக்குக் கருத்து வரம்பு முடிந்தது. நாளை மீண்டும் எழுதுங்கள்.' }, 429);
      await env.DB.prepare('INSERT INTO replies (pid, uid, body, t) VALUES (?, ?, ?, ?)').bind(id, u.id, text, now()).run();
      if (p.uid !== u.id && ctx) ctx.waitUntil((async () => {
        const r = await env.DB.prepare('SELECT endpoint, p256dh, auth FROM subs WHERE uid = ? AND replies = 1 LIMIT 5').bind(p.uid).all();
        await push(env, r.results, { title: u.name, body: text.slice(0, 140), url: '/community/?p=' + id, tag: 'reply-' + id, kind: 'reply' });
      })().catch(() => {}));
      return json({ ok: true });
    }
    if (act === 'report' && m === 'POST') {   // three different readers' reports hold a post back until the admin looks at it
      await env.DB.prepare('INSERT OR IGNORE INTO reports (pid, uid, t) VALUES (?, ?, ?)').bind(id, u.id, now()).run();
      await env.DB.prepare('UPDATE posts SET hidden = 2 WHERE id = ?1 AND hidden = 0 AND (SELECT COUNT(*) FROM reports WHERE pid = ?1) >= 3').bind(id).run();
      return json({ ok: true });
    }
    if (act === 'restore' && m === 'POST' && u.admin) {
      await env.DB.batch([env.DB.prepare('UPDATE posts SET hidden = 0 WHERE id = ?').bind(id), env.DB.prepare('DELETE FROM reports WHERE pid = ?').bind(id)]);
      return json({ ok: true });
    }
  }
  const rm = path.match(/^\/replies\/(\d{1,12})$/);
  if (rm && m === 'DELETE') {
    const q = u.admin ? env.DB.prepare('UPDATE replies SET hidden = 1 WHERE id = ?').bind(+rm[1]) : env.DB.prepare('DELETE FROM replies WHERE id = ? AND uid = ?').bind(+rm[1], u.id);
    await q.run();
    return json({ ok: true });
  }
  if (path === '/ban' && m === 'POST' && u.admin) {
    if (String(body.uid) === u.id) return json({ error: 'உங்களை நீங்களே தடுக்க முடியாது.' }, 400);
    await env.DB.prepare('UPDATE posts SET hidden = 1 WHERE uid = ?').bind(String(body.uid)).run();
    await env.DB.prepare('UPDATE replies SET hidden = 1 WHERE uid = ?').bind(String(body.uid)).run();
    await env.DB.prepare('UPDATE users SET banned = 1 WHERE id = ?').bind(String(body.uid)).run();
    await env.DB.prepare('UPDATE comments SET hidden = 1 WHERE uid = ?').bind(String(body.uid)).run();
    await env.DB.prepare('UPDATE reviews SET hidden = 1 WHERE uid = ?').bind(String(body.uid)).run();
    return json({ ok: true });
  }
  return json({ error: 'not found' }, 404);
}

export default {
  async fetch(req, env, ctx) {
    const h = cors(req, env);
    if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: h });
    let res;
    try { res = await route(req, env, new URL(req.url), ctx); } catch (e) { res = json({ error: 'server error' }, 500); }
    for (const [k, v] of Object.entries(h)) res.headers.set(k, v);
    return res;
  }
};
