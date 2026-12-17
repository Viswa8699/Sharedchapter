var __defProp = Object.defineProperty;
var __name = (target, value) => __defProp(target, "name", { value, configurable: true });

// worker.js
var json = /* @__PURE__ */ __name((data, status = 200, h = {}) => new Response(JSON.stringify(data), { status, headers: { "content-type": "application/json; charset=utf-8", ...h } }), "json");
var now = /* @__PURE__ */ __name(() => Date.now(), "now");
var DAY = 864e5;
function cors(req, env) {
  const o = req.headers.get("origin") || "";
  const ok = (env.ORIGINS || "https://sharedchapter.org").split(",").map((s) => s.trim());
  const allow = ok.includes(o) ? o : ok[0];
  return { "access-control-allow-origin": allow, "access-control-allow-headers": "content-type, authorization", "access-control-allow-methods": "GET, POST, DELETE, OPTIONS", "access-control-max-age": "86400", vary: "origin" };
}
__name(cors, "cors");
var jwks = null;
var jwksAt = 0;
async function googleKeys() {
  if (jwks && now() - jwksAt < 36e5) return jwks;
  const r = await fetch("https://www.googleapis.com/oauth2/v3/certs");
  jwks = (await r.json()).keys;
  jwksAt = now();
  return jwks;
}
__name(googleKeys, "googleKeys");
var b64u = /* @__PURE__ */ __name((s) => Uint8Array.from(atob(s.replace(/-/g, "+").replace(/_/g, "/") + "=".repeat((4 - s.length % 4) % 4)), (c) => c.charCodeAt(0)), "b64u");
async function verifyGoogle(token, env) {
  const [h, p, s] = token.split(".");
  if (!s) throw new Error("bad token");
  const head = JSON.parse(new TextDecoder().decode(b64u(h)));
  const body = JSON.parse(new TextDecoder().decode(b64u(p)));
  const jwk = (await googleKeys()).find((k) => k.kid === head.kid);
  if (!jwk || head.alg !== "RS256") throw new Error("unknown key");
  const key = await crypto.subtle.importKey("jwk", jwk, { name: "RSASSA-PKCS1-v1_5", hash: "SHA-256" }, false, ["verify"]);
  const ok = await crypto.subtle.verify("RSASSA-PKCS1-v1_5", key, b64u(s), new TextEncoder().encode(h + "." + p));
  if (!ok) throw new Error("bad signature");
  if (!["accounts.google.com", "https://accounts.google.com"].includes(body.iss)) throw new Error("bad issuer");
  if (body.aud !== env.GOOGLE_CLIENT_ID) throw new Error("wrong app");
  if (body.exp * 1e3 < now()) throw new Error("expired");
  return body;
}
__name(verifyGoogle, "verifyGoogle");
async function who(req, env) {
  const a = req.headers.get("authorization") || "";
  const t = a.startsWith("Bearer ") ? a.slice(7) : null;
  if (!t) return null;
  const u = await env.DB.prepare("SELECT u.id, u.name, u.pic, u.banned FROM sessions s JOIN users u ON u.id = s.uid WHERE s.token = ?").bind(t).first();
  if (!u) return null;
  u.token = t;
  u.admin = (env.ADMINS || "").split(",").map((s) => s.trim()).includes(u.id);
  return u;
}
__name(who, "who");
var clean = /* @__PURE__ */ __name((s, n) => String(s || "").replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f]/g, "").trim().slice(0, n), "clean");
var okSlug = /* @__PURE__ */ __name((s) => /^[a-z0-9-]{1,80}$/.test(s || ""), "okSlug");
var okCh = /* @__PURE__ */ __name((s) => /^[0-9]{1,4}$/.test(String(s || "")), "okCh");
async function state(env, uid) {
  const pr = await env.DB.prepare("SELECT k, p, t FROM progress WHERE uid = ?").bind(uid).all();
  const pf = await env.DB.prepare("SELECT data, t FROM prefs WHERE uid = ?").bind(uid).first();
  const progress = {};
  for (const r of pr.results) progress[r.k] = { p: r.p, y: r.p, t: r.t };
  return { progress, prefs: pf ? JSON.parse(pf.data) : {}, prefsT: pf ? pf.t : 0 };
}
__name(state, "state");
async function route(req, env, url) {
  const m = req.method, path = url.pathname;
  const body = m === "POST" ? await req.json().catch(() => ({})) : {};
  if (path === "/") return json({ ok: true, service: "Shared Chapter API" });
  if (path === "/config") return json({ googleClientId: env.GOOGLE_CLIENT_ID || "" });
  if (path === "/auth/google" && m === "POST") {
    let g;
    try {
      g = await verifyGoogle(String(body.credential || ""), env);
    } catch (e) {
      return json({ error: "login failed: " + e.message }, 401);
    }
    await env.DB.prepare("INSERT INTO users (id, name, pic, created) VALUES (?1, ?2, ?3, ?4) ON CONFLICT(id) DO UPDATE SET name = ?2, pic = ?3").bind(g.sub, clean(g.name || g.given_name || "\u0BB5\u0BBE\u0B9A\u0B95\u0BB0\u0BCD", 60), clean(g.picture, 300), now()).run();
    const token = [...crypto.getRandomValues(new Uint8Array(32))].map((b) => b.toString(16).padStart(2, "0")).join("");
    await env.DB.prepare("INSERT INTO sessions (token, uid, created) VALUES (?, ?, ?)").bind(token, g.sub, now()).run();
    return json({ token, user: { id: g.sub, name: clean(g.name || "\u0BB5\u0BBE\u0B9A\u0B95\u0BB0\u0BCD", 60), pic: g.picture || "" } });
  }
  if (path === "/ratings" && m === "GET") {
    const r = await env.DB.prepare("SELECT slug, ROUND(AVG(stars), 1) AS avg, COUNT(*) AS n FROM reviews WHERE hidden = 0 GROUP BY slug").all();
    const out = {};
    for (const x of r.results) out[x.slug] = [x.avg, x.n];
    return json(out, 200, { "cache-control": "public, max-age=120" });
  }
  if (path === "/reviews" && m === "GET") {
    const slug = url.searchParams.get("slug");
    if (!okSlug(slug)) return json({ error: "slug" }, 400);
    const s = await env.DB.prepare("SELECT ROUND(AVG(stars), 1) AS avg, COUNT(*) AS n FROM reviews WHERE slug = ? AND hidden = 0").bind(slug).first();
    const r = await env.DB.prepare("SELECT r.uid, u.name, u.pic, r.stars, r.body, r.t FROM reviews r JOIN users u ON u.id = r.uid WHERE r.slug = ? AND r.hidden = 0 ORDER BY (r.body != '') DESC, r.t DESC LIMIT 50").bind(slug).all();
    return json({ avg: s.avg || 0, n: s.n || 0, list: r.results });
  }
  if (path === "/comments" && m === "GET") {
    const slug = url.searchParams.get("slug"), ch = url.searchParams.get("ch");
    if (!okSlug(slug) || !okCh(ch)) return json({ error: "page" }, 400);
    const r = await env.DB.prepare("SELECT c.id, c.uid, u.name, u.pic, c.body, c.t FROM comments c JOIN users u ON u.id = c.uid WHERE c.slug = ? AND c.ch = ? AND c.hidden = 0 ORDER BY c.t ASC LIMIT 300").bind(slug, String(ch)).all();
    return json({ list: r.results });
  }
  const u = await who(req, env);
  if (!u) return json({ error: "login needed" }, 401);
  if (path === "/me" && m === "GET") return json({ user: { id: u.id, name: u.name, pic: u.pic, admin: u.admin }, ...await state(env, u.id) });
  if (path === "/logout" && m === "POST") {
    await env.DB.prepare("DELETE FROM sessions WHERE token = ?").bind(u.token).run();
    return json({ ok: true });
  }
  if (path === "/sync" && m === "POST") {
    const inP = body.progress && typeof body.progress === "object" ? body.progress : {};
    const keys = Object.keys(inP).filter((k) => /^[a-z0-9-]{1,80}\/[0-9]{1,4}$/.test(k)).slice(0, 3e3);
    const stmts = keys.map((k) => env.DB.prepare("INSERT INTO progress (uid, k, p, t) VALUES (?1, ?2, ?3, ?4) ON CONFLICT(uid, k) DO UPDATE SET p = ?3, t = ?4 WHERE excluded.t > progress.t").bind(u.id, k, Math.max(0, Math.min(1, +inP[k].p || 0)), Math.min(now() + DAY, +inP[k].t || 0)));
    for (let i = 0; i < stmts.length; i += 50) await env.DB.batch(stmts.slice(i, i + 50));
    const cur = await state(env, u.id);
    if (body.prefs && typeof body.prefs === "object") {
      const inT = Math.min(now() + DAY, +body.prefsT || 0);
      const a = cur.prefs.saved || [], b = Array.isArray(body.prefs.saved) ? body.prefs.saved.filter(okSlug) : [];
      const removed = Array.isArray(body.prefs.removed) ? body.prefs.removed : [];
      const merged = inT >= cur.prefsT ? { ...cur.prefs, ...body.prefs } : { ...body.prefs, ...cur.prefs };
      merged.saved = [.../* @__PURE__ */ new Set([...inT >= cur.prefsT ? b : a, ...inT >= cur.prefsT ? a : b])].filter((s) => !removed.includes(s)).slice(0, 500);
      delete merged.removed;
      const data = JSON.stringify(merged).slice(0, 2e4);
      await env.DB.prepare("INSERT INTO prefs (uid, data, t) VALUES (?1, ?2, ?3) ON CONFLICT(uid) DO UPDATE SET data = ?2, t = ?3").bind(u.id, data, Math.max(inT, cur.prefsT)).run();
      cur.prefs = merged;
      cur.prefsT = Math.max(inT, cur.prefsT);
    }
    return json(cur);
  }
  if (u.banned) return json({ error: "blocked" }, 403);
  if (path === "/reviews" && m === "POST") {
    const slug = body.slug, stars = Math.round(+body.stars);
    if (!okSlug(slug) || !(stars >= 1 && stars <= 5)) return json({ error: "bad review" }, 400);
    await env.DB.prepare("INSERT INTO reviews (uid, slug, stars, body, t) VALUES (?1, ?2, ?3, ?4, ?5) ON CONFLICT(uid, slug) DO UPDATE SET stars = ?3, body = ?4, t = ?5").bind(u.id, slug, stars, clean(body.body, 2e3), now()).run();
    return json({ ok: true });
  }
  if (path === "/reviews" && m === "DELETE") {
    const slug = url.searchParams.get("slug"), uid = u.admin && url.searchParams.get("uid") ? url.searchParams.get("uid") : u.id;
    await env.DB.prepare("DELETE FROM reviews WHERE uid = ? AND slug = ?").bind(uid, slug).run();
    return json({ ok: true });
  }
  if (path === "/comments" && m === "POST") {
    const slug = body.slug, ch = String(body.ch), text = clean(body.body, 1500);
    if (!okSlug(slug) || !okCh(ch) || !text) return json({ error: "bad comment" }, 400);
    const c = await env.DB.prepare("SELECT COUNT(*) AS n FROM comments WHERE uid = ? AND t > ?").bind(u.id, now() - DAY).first();
    if (c.n >= 30 && !u.admin) return json({ error: "\u0B87\u0BA9\u0BCD\u0BB1\u0BC8\u0B95\u0BCD\u0B95\u0BC1 \u0B95\u0BB0\u0BC1\u0BA4\u0BCD\u0BA4\u0BC1 \u0BB5\u0BB0\u0BAE\u0BCD\u0BAA\u0BC1 \u0BAE\u0BC1\u0B9F\u0BBF\u0BA8\u0BCD\u0BA4\u0BA4\u0BC1. \u0BA8\u0BBE\u0BB3\u0BC8 \u0BAE\u0BC0\u0BA3\u0BCD\u0B9F\u0BC1\u0BAE\u0BCD \u0B8E\u0BB4\u0BC1\u0BA4\u0BC1\u0B99\u0BCD\u0B95\u0BB3\u0BCD." }, 429);
    const r = await env.DB.prepare("INSERT INTO comments (slug, ch, uid, body, t) VALUES (?, ?, ?, ?, ?) RETURNING id").bind(slug, ch, u.id, text, now()).first();
    return json({ ok: true, id: r.id });
  }
  const cm = path.match(/^\/comments\/(\d+)$/);
  if (cm && m === "DELETE") {
    const q = u.admin ? env.DB.prepare("UPDATE comments SET hidden = 1 WHERE id = ?").bind(+cm[1]) : env.DB.prepare("DELETE FROM comments WHERE id = ? AND uid = ?").bind(+cm[1], u.id);
    await q.run();
    return json({ ok: true });
  }
  if (path === "/ban" && m === "POST" && u.admin) {
    await env.DB.prepare("UPDATE users SET banned = 1 WHERE id = ?").bind(String(body.uid)).run();
    await env.DB.prepare("UPDATE comments SET hidden = 1 WHERE uid = ?").bind(String(body.uid)).run();
    await env.DB.prepare("UPDATE reviews SET hidden = 1 WHERE uid = ?").bind(String(body.uid)).run();
    return json({ ok: true });
  }
  return json({ error: "not found" }, 404);
}
__name(route, "route");
var worker_default = {
  async fetch(req, env) {
    const h = cors(req, env);
    if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: h });
    let res;
    try {
      res = await route(req, env, new URL(req.url));
    } catch (e) {
      res = json({ error: "server error" }, 500);
    }
    for (const [k, v] of Object.entries(h)) res.headers.set(k, v);
    return res;
  }
};

// ../../../../tmp/claude-0/-home-user/9f482bfd-59c2-5b90-a58d-b37e2b06eff3/scratchpad/wr/node_modules/wrangler/templates/middleware/middleware-ensure-req-body-drained.ts
var drainBody = /* @__PURE__ */ __name(async (request, env, _ctx, middlewareCtx) => {
  try {
    return await middlewareCtx.next(request, env);
  } finally {
    try {
      if (request.body !== null && !request.bodyUsed) {
        const reader = request.body.getReader();
        while (!(await reader.read()).done) {
        }
      }
    } catch (e) {
      console.error("Failed to drain the unused request body.", e);
    }
  }
}, "drainBody");
var middleware_ensure_req_body_drained_default = drainBody;

// ../../../../tmp/claude-0/-home-user/9f482bfd-59c2-5b90-a58d-b37e2b06eff3/scratchpad/wr/node_modules/wrangler/templates/middleware/middleware-miniflare3-json-error.ts
function reduceError(e) {
  return {
    name: e?.name,
    message: e?.message ?? String(e),
    stack: e?.stack,
    cause: e?.cause === void 0 ? void 0 : reduceError(e.cause)
  };
}
__name(reduceError, "reduceError");
var jsonError = /* @__PURE__ */ __name(async (request, env, _ctx, middlewareCtx) => {
  try {
    return await middlewareCtx.next(request, env);
  } catch (e) {
    const error = reduceError(e);
    const body = JSON.stringify(error);
    const headers = {
      "Content-Type": "application/json",
      "MF-Experimental-Error-Stack": "true"
    };
    const encoded = encodeURIComponent(body);
    if (encoded.length <= 8192) {
      headers["MF-Experimental-Error-Stack-Payload"] = encoded;
    }
    return new Response(body, { status: 500, headers });
  }
}, "jsonError");
var middleware_miniflare3_json_error_default = jsonError;

// .wrangler/tmp/bundle-VVe1Ci/middleware-insertion-facade.js
var __INTERNAL_WRANGLER_MIDDLEWARE__ = [
  middleware_ensure_req_body_drained_default,
  middleware_miniflare3_json_error_default
];
var middleware_insertion_facade_default = worker_default;

// ../../../../tmp/claude-0/-home-user/9f482bfd-59c2-5b90-a58d-b37e2b06eff3/scratchpad/wr/node_modules/wrangler/templates/middleware/common.ts
var __facade_middleware__ = [];
function __facade_register__(...args) {
  __facade_middleware__.push(...args.flat());
}
__name(__facade_register__, "__facade_register__");
function __facade_invokeChain__(request, env, ctx, dispatch, middlewareChain) {
  const [head, ...tail] = middlewareChain;
  const middlewareCtx = {
    dispatch,
    next(newRequest, newEnv) {
      return __facade_invokeChain__(newRequest, newEnv, ctx, dispatch, tail);
    }
  };
  return head(request, env, ctx, middlewareCtx);
}
__name(__facade_invokeChain__, "__facade_invokeChain__");
function __facade_invoke__(request, env, ctx, dispatch, finalMiddleware) {
  return __facade_invokeChain__(request, env, ctx, dispatch, [
    ...__facade_middleware__,
    finalMiddleware
  ]);
}
__name(__facade_invoke__, "__facade_invoke__");

// .wrangler/tmp/bundle-VVe1Ci/middleware-loader.entry.ts
var __Facade_ScheduledController__ = class ___Facade_ScheduledController__ {
  constructor(scheduledTime, cron, noRetry) {
    this.scheduledTime = scheduledTime;
    this.cron = cron;
    this.#noRetry = noRetry;
  }
  scheduledTime;
  cron;
  static {
    __name(this, "__Facade_ScheduledController__");
  }
  #noRetry;
  noRetry() {
    if (!(this instanceof ___Facade_ScheduledController__)) {
      throw new TypeError("Illegal invocation");
    }
    this.#noRetry();
  }
};
function wrapExportedHandler(worker) {
  if (__INTERNAL_WRANGLER_MIDDLEWARE__ === void 0 || __INTERNAL_WRANGLER_MIDDLEWARE__.length === 0) {
    return worker;
  }
  for (const middleware of __INTERNAL_WRANGLER_MIDDLEWARE__) {
    __facade_register__(middleware);
  }
  const fetchDispatcher = /* @__PURE__ */ __name(function(request, env, ctx) {
    if (worker.fetch === void 0) {
      throw new Error("Handler does not export a fetch() function.");
    }
    return worker.fetch(request, env, ctx);
  }, "fetchDispatcher");
  return {
    ...worker,
    fetch(request, env, ctx) {
      const dispatcher = /* @__PURE__ */ __name(function(type, init) {
        if (type === "scheduled" && worker.scheduled !== void 0) {
          const controller = new __Facade_ScheduledController__(
            Date.now(),
            init.cron ?? "",
            () => {
            }
          );
          return worker.scheduled(controller, env, ctx);
        }
      }, "dispatcher");
      return __facade_invoke__(request, env, ctx, dispatcher, fetchDispatcher);
    }
  };
}
__name(wrapExportedHandler, "wrapExportedHandler");
function wrapWorkerEntrypoint(klass) {
  if (__INTERNAL_WRANGLER_MIDDLEWARE__ === void 0 || __INTERNAL_WRANGLER_MIDDLEWARE__.length === 0) {
    return klass;
  }
  for (const middleware of __INTERNAL_WRANGLER_MIDDLEWARE__) {
    __facade_register__(middleware);
  }
  return class extends klass {
    #fetchDispatcher = /* @__PURE__ */ __name((request, env, ctx) => {
      this.env = env;
      this.ctx = ctx;
      if (super.fetch === void 0) {
        throw new Error("Entrypoint class does not define a fetch() function.");
      }
      return super.fetch(request);
    }, "#fetchDispatcher");
    #dispatcher = /* @__PURE__ */ __name((type, init) => {
      if (type === "scheduled" && super.scheduled !== void 0) {
        const controller = new __Facade_ScheduledController__(
          Date.now(),
          init.cron ?? "",
          () => {
          }
        );
        return super.scheduled(controller);
      }
    }, "#dispatcher");
    fetch(request) {
      return __facade_invoke__(
        request,
        this.env,
        this.ctx,
        this.#dispatcher,
        this.#fetchDispatcher
      );
    }
  };
}
__name(wrapWorkerEntrypoint, "wrapWorkerEntrypoint");
var WRAPPED_ENTRY;
if (typeof middleware_insertion_facade_default === "object") {
  WRAPPED_ENTRY = wrapExportedHandler(middleware_insertion_facade_default);
} else if (typeof middleware_insertion_facade_default === "function") {
  WRAPPED_ENTRY = wrapWorkerEntrypoint(middleware_insertion_facade_default);
}
var middleware_loader_entry_default = WRAPPED_ENTRY;
export {
  __INTERNAL_WRANGLER_MIDDLEWARE__,
  middleware_loader_entry_default as default,
  verifyGoogle
};
//# sourceMappingURL=worker.js.map
