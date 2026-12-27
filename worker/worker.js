// Source of the Cloudflare Worker "nse-fyers".
// Bindings: ENC_KEY (secret), KV (namespace fyers-kv), RL (rate limit, 120 requests / 60 s).
function make() {
  const SITE = "https://vermavirendra316-oss.github.io", APP_URL = SITE + "/nse-screener/app.html";
  const FB_KEY = "AIzaSyCwowZnODYX9dq0hXMlRG0VPu40Y0yzM-8", FB_PROJECT = "nse-dashboard-8426c";
  const API = "https://api-t1.fyers.in", ACCOUNT = ["holdings","positions","orders","funds"];
  const enc = new TextEncoder(), dec = new TextDecoder();
  const b64 = buf => btoa(String.fromCharCode(...new Uint8Array(buf)));
  const unb64 = s => Uint8Array.from(atob(s), c => c.charCodeAt(0));
  async function aesKey(env) {
    if (!env.ENC_KEY) throw new Error("ENC_KEY is not set");
    const h = await crypto.subtle.digest("SHA-256", enc.encode(env.ENC_KEY));
    return crypto.subtle.importKey("raw", h, "AES-GCM", false, ["encrypt","decrypt"]);
  }
  async function seal(env, obj) {
    const iv = crypto.getRandomValues(new Uint8Array(12));
    const ct = await crypto.subtle.encrypt({name:"AES-GCM", iv}, await aesKey(env), enc.encode(JSON.stringify(obj)));
    return b64(iv) + "." + b64(ct);
  }
  async function unseal(env, text) {
    if (!text) return null;
    const [iv, ct] = text.split(".").map(unb64);
    return JSON.parse(dec.decode(await crypto.subtle.decrypt({name:"AES-GCM", iv}, await aesKey(env), ct)));
  }
  const reply = (body, status = 200) => new Response(JSON.stringify(body), {status, headers: {
    "content-type":"application/json", "cache-control":"no-store", "access-control-allow-origin":SITE,
    "access-control-allow-headers":"authorization, content-type", "access-control-allow-methods":"GET, POST, DELETE, OPTIONS"}});
  async function approvedUser(req) {
    const token = (req.headers.get("authorization") || "").replace(/^Bearer /, "");
    if (!token) return null;
    const r = await fetch("https://identitytoolkit.googleapis.com/v1/accounts:lookup?key=" + FB_KEY, {
      method:"POST", headers:{"content-type":"application/json", referer:SITE+"/"}, body:JSON.stringify({idToken:token})});
    if (!r.ok) return null;
    const uid = (await r.json()).users?.[0]?.localId;
    if (!uid) return null;
    const get = path => fetch(`https://firestore.googleapis.com/v1/projects/${FB_PROJECT}/databases/(default)/documents/${path}`, {headers:{authorization:"Bearer "+token}});
    const me = await get("users/" + uid);
    if (me.ok && (await me.json()).fields?.status?.stringValue === "approved") return uid;
    return (await get("admins/" + uid)).ok ? uid : null;
  }
  function secondsToExpiry() {
    const now = new Date(), end = new Date(now);
    end.setUTCHours(1,0,0,0);
    if (end <= now) end.setUTCDate(end.getUTCDate() + 1);
    return Math.max(60, Math.floor((end - now) / 1000));
  }
  async function fyers(env, uid, path) {
    const t = await unseal(env, await env.KV.get("token:" + uid));
    if (!t) return reply({error:"login_required"}, 401);
    const r = await fetch(API + path, {headers:{authorization:`${t.appId}:${t.token}`}});
    return reply(await r.json().catch(() => ({error:"Fyers sent no data"})), r.status);
  }
  // Fyers returns here. Nothing is saved yet: the code goes to the app, which must prove who is signed in.
  function callback(url) {
    const state = url.searchParams.get("state") || "", code = url.searchParams.get("auth_code") || "";
    if (!state || !code) return Response.redirect(APP_URL + "?fyers=failed", 302);
    return Response.redirect(APP_URL + "#" + new URLSearchParams({fyers_code:code, fyers_state:state}), 302);
  }
  // Only the user who started the login can finish it.
  async function exchange(req, env, uid) {
    const {code, state} = await req.json().catch(() => ({}));
    if (!code || !state || await env.KV.get("state:" + state) !== uid) return reply({error:"login_failed"}, 400);
    await env.KV.delete("state:" + state);
    const creds = await unseal(env, await env.KV.get("creds:" + uid));
    if (!creds) return reply({error:"keys_missing"}, 400);
    const hash = await crypto.subtle.digest("SHA-256", enc.encode(`${creds.appId}:${creds.secret}`));
    const appIdHash = [...new Uint8Array(hash)].map(x => x.toString(16).padStart(2,"0")).join("");
    const r = await fetch(API + "/api/v3/validate-authcode", {method:"POST", headers:{"content-type":"application/json"},
      body:JSON.stringify({grant_type:"authorization_code", appIdHash, code})});
    const d = await r.json().catch(() => ({}));
    if (!d.access_token) return reply({error:"login_failed"}, 400);
    await env.KV.put("token:" + uid, await seal(env, {appId:creds.appId, token:d.access_token}), {expirationTtl:secondsToExpiry()});
    return reply({ok:true});
  }
  async function handle(req, env) {
    const url = new URL(req.url), path = url.pathname.slice(1);
    if (req.method === "OPTIONS") return reply({});
    // Per-IP limit, checked before any Firebase, KV or Fyers call.
    if (env.RL && !(await env.RL.limit({key: req.headers.get("cf-connecting-ip") || "unknown"})).success) return reply({error:"too_many_requests"}, 429);
    if (path === "callback") return callback(url);
    if (path === "") return reply({ok:true});
    const uid = await approvedUser(req);
    if (!uid) return reply({error:"not_allowed"}, 403);
    if (path === "exchange" && req.method === "POST") return exchange(req, env, uid);
    if (path === "keys" && req.method === "POST") {
      const {appId, secret} = await req.json().catch(() => ({}));
      if (!appId || !secret) return reply({error:"App ID and Secret are required"}, 400);
      await env.KV.put("creds:" + uid, await seal(env, {appId:appId.trim(), secret:secret.trim()}));
      await env.KV.delete("token:" + uid);
      return reply({ok:true});
    }
    if (path === "keys" && req.method === "DELETE") {
      await env.KV.delete("creds:" + uid); await env.KV.delete("token:" + uid);
      return reply({ok:true});
    }
    if (path === "status") return reply({keys:!!(await env.KV.get("creds:"+uid)), connected:!!(await env.KV.get("token:"+uid))});
    if (path === "login") {
      const creds = await unseal(env, await env.KV.get("creds:" + uid));
      if (!creds) return reply({error:"keys_missing"}, 400);
      const state = crypto.randomUUID();
      await env.KV.put("state:" + state, uid, {expirationTtl:600});
      const q = new URLSearchParams({client_id:creds.appId, redirect_uri:url.origin+"/callback", response_type:"code", state});
      return reply({url:`${API}/api/v3/generate-authcode?${q}`});
    }
    if (path === "quotes") {
      const list = (url.searchParams.get("symbols") || "").split(",").filter(Boolean).slice(0,50);
      if (!list.length) return reply({error:"symbols missing"}, 400);
      return fyers(env, uid, "/data/quotes?symbols=" + encodeURIComponent(list.map(s => `NSE:${s}-EQ`).join(",")));
    }
    if (path === "history") {
      const sym = url.searchParams.get("symbol") || "", res = url.searchParams.get("res");
      const days = {"3": 10, "60": 90}[res];
      if (!days || !/^[A-Z0-9&\- ]{1,30}$/.test(sym)) return reply({error:"bad request"}, 400);
      const INDEX = {"NIFTY 50":"NIFTY50","BANK NIFTY":"NIFTYBANK","NIFTY BANK":"NIFTYBANK"};
      const day = ms => new Date(ms + 19800000).toISOString().slice(0, 10);
      const full = INDEX[sym] ? `NSE:${INDEX[sym]}-INDEX` : `NSE:${sym}-EQ`;
      const q = new URLSearchParams({symbol:full, resolution:res, date_format:"1", range_from:day(Date.now() - days*864e5), range_to:day(Date.now()), cont_flag:"1"});
      return fyers(env, uid, "/data/history?" + q);
    }
    if (ACCOUNT.includes(path)) return fyers(env, uid, "/api/v3/" + path);
    return reply({error:"not_found"}, 404);
  }
  return { fetch: (req, env) => handle(req, env).catch(e => { console.log(e); return reply({error:"server_error"}, 500); }) };
}
export default make();
