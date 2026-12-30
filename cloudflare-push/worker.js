/**
 * Daily Newspaper — Cloudflare Worker Web Push Backend (Zero Dependencies)
 *
 * Implements standard W3C Web Push using native Web Crypto (`crypto.subtle`):
 *  - RFC 8292 VAPID ES256 JWT authentication
 *  - RFC 8291 + RFC 8188 `aes128gcm` encrypted push payloads (iOS 16.4+ PWA, Android, Desktop)
 *  - Cloudflare KV subscriber storage (`PUSH_SUBS` binding)
 *  - Constant-time secret check (`crypto.subtle.timingSafeEqual`) for `/broadcast`
 *
 * Required Wrangler / Cloudflare Worker Secrets:
 *  - `VAPID_PUBLIC_KEY`   (base64url uncompressed 65-byte P-256 public key)
 *  - `VAPID_PRIVATE_JWK`  (JSON string of P-256 private JWK with d/x/y)
 *  - `VAPID_SUBJECT`      (e.g. "mailto:zwyco@users.noreply.github.com")
 *  - `PUSH_ADMIN_SECRET`  (random hex secret shared only with Ubuntu `run_news.sh`)
 *
 * Required KV Binding:
 *  - `PUSH_SUBS`
 */

const ALLOWED_ORIGINS = new Set([
  "https://news.zwyco.com",
  "https://zwyco.github.io",
  "http://localhost:8000",
  "http://127.0.0.1:8000",
]);

const ENC = new TextEncoder();

function corsHeaders(request) {
  const origin = request.headers.get("Origin") || "";
  const allowOrigin = ALLOWED_ORIGINS.has(origin) ? origin : "https://news.zwyco.com";
  return {
    "Access-Control-Allow-Origin": allowOrigin,
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type, Authorization",
    "Access-Control-Max-Age": "86400",
    "Vary": "Origin",
  };
}

function jsonResponse(request, data, status = 200) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Cache-Control": "no-store",
      ...corsHeaders(request),
    },
  });
}

export function b64UrlEncode(bytes) {
  const u8 = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
  let bin = "";
  for (let i = 0; i < u8.length; i++) bin += String.fromCharCode(u8[i]);
  return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, "");
}

export function b64UrlDecode(str) {
  const clean = String(str || "").trim().replace(/-/g, "+").replace(/_/g, "/");
  const pad = "=".repeat((4 - (clean.length % 4)) % 4);
  const bin = atob(clean + pad);
  const out = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) out[i] = bin.charCodeAt(i);
  return out;
}

function concatBytes(...parts) {
  const total = parts.reduce((sum, p) => sum + p.length, 0);
  const out = new Uint8Array(total);
  let offset = 0;
  for (const p of parts) {
    out.set(p, offset);
    offset += p.length;
  }
  return out;
}

async function hmacSha256(keyBytes, dataBytes) {
  const key = await crypto.subtle.importKey(
    "raw",
    keyBytes,
    { name: "HMAC", hash: "SHA-256" },
    false,
    ["sign"]
  );
  return new Uint8Array(await crypto.subtle.sign("HMAC", key, dataBytes));
}

async function timingSafeEqualSecret(provided, expected) {
  if (!provided || !expected) return false;
  const [a, b] = await Promise.all([
    crypto.subtle.digest("SHA-256", ENC.encode(provided)),
    crypto.subtle.digest("SHA-256", ENC.encode(expected)),
  ]);
  if (typeof crypto.subtle.timingSafeEqual === "function") {
    return crypto.subtle.timingSafeEqual(a, b);
  }
  const ua = new Uint8Array(a);
  const ub = new Uint8Array(b);
  let diff = 0;
  for (let i = 0; i < ua.length; i++) diff |= ua[i] ^ ub[i];
  return diff === 0;
}

async function sha256Hex(str) {
  const buf = new Uint8Array(await crypto.subtle.digest("SHA-256", ENC.encode(str)));
  return Array.from(buf, (b) => b.toString(16).padStart(2, "0")).join("");
}

/**
 * Builds an RFC 8292 VAPID ES256 JWT Authorization header value.
 */
export async function buildVapidAuthHeader(endpoint, vapidPublicKey, vapidPrivateJwkJson, subject) {
  const aud = new URL(endpoint).origin;
  const exp = Math.floor(Date.now() / 1000) + 12 * 3600;
  const headerB64 = b64UrlEncode(ENC.encode(JSON.stringify({ typ: "JWT", alg: "ES256" })));
  const payloadB64 = b64UrlEncode(
    ENC.encode(JSON.stringify({ aud, exp, sub: subject || "mailto:zwyco@users.noreply.github.com" }))
  );
  const signingInput = `${headerB64}.${payloadB64}`;

  const jwk = typeof vapidPrivateJwkJson === "string" ? JSON.parse(vapidPrivateJwkJson) : vapidPrivateJwkJson;
  const privateKey = await crypto.subtle.importKey(
    "jwk",
    jwk,
    { name: "ECDSA", namedCurve: "P-256" },
    false,
    ["sign"]
  );
  const sig = await crypto.subtle.sign(
    { name: "ECDSA", hash: "SHA-256" },
    privateKey,
    ENC.encode(signingInput)
  );
  const jwt = `${signingInput}.${b64UrlEncode(sig)}`;
  return `vapid t=${jwt}, k=${vapidPublicKey}`;
}

/**
 * Encrypts a JSON/UTF-8 push payload per RFC 8291 & RFC 8188 (`aes128gcm`).
 */
export async function encryptWebPushPayload(subscription, plaintextString) {
  const uaPublicBytes = b64UrlDecode(subscription.keys.p256dh);
  const authSecretBytes = b64UrlDecode(subscription.keys.auth);
  if (uaPublicBytes.length !== 65 || uaPublicBytes[0] !== 0x04) {
    throw new Error("Invalid subscriber p256dh key");
  }
  if (authSecretBytes.length !== 16) {
    throw new Error("Invalid subscriber auth secret");
  }

  const uaPublicKey = await crypto.subtle.importKey(
    "raw",
    uaPublicBytes,
    { name: "ECDH", namedCurve: "P-256" },
    false,
    []
  );

  // Ephemeral sender P-256 keypair
  const asKeyPair = await crypto.subtle.generateKey(
    { name: "ECDH", namedCurve: "P-256" },
    true,
    ["deriveBits"]
  );
  const asPublicBytes = new Uint8Array(await crypto.subtle.exportKey("raw", asKeyPair.publicKey));

  // Shared ECDH secret (32 bytes)
  const ecdhSecret = new Uint8Array(
    await crypto.subtle.deriveBits(
      { name: "ECDH", public: uaPublicKey },
      asKeyPair.privateKey,
      256
    )
  );

  // RFC 8291 Section 3.3: IKM derivation
  const prkKey = await hmacSha256(authSecretBytes, ecdhSecret);
  const keyInfo = concatBytes(ENC.encode("WebPush: info\0"), uaPublicBytes, asPublicBytes, new Uint8Array([1]));
  const ikm = await hmacSha256(prkKey, keyInfo);

  // RFC 8188: Content Encryption Key (16B) & Nonce (12B)
  const salt = new Uint8Array(16);
  crypto.getRandomValues(salt);
  const prk = await hmacSha256(salt, ikm);
  const cekFull = await hmacSha256(prk, concatBytes(ENC.encode("Content-Encoding: aes128gcm\0"), new Uint8Array([1])));
  const nonceFull = await hmacSha256(prk, concatBytes(ENC.encode("Content-Encoding: nonce\0"), new Uint8Array([1])));
  const cek = cekFull.slice(0, 16);
  const nonce = nonceFull.slice(0, 12);

  // Final plaintext record with 0x02 delimiter
  const padded = concatBytes(ENC.encode(plaintextString), new Uint8Array([2]));
  const aesKey = await crypto.subtle.importKey("raw", cek, { name: "AES-GCM" }, false, ["encrypt"]);
  const ciphertext = new Uint8Array(
    await crypto.subtle.encrypt({ name: "AES-GCM", iv: nonce }, aesKey, padded)
  );

  // RFC 8188 header: salt(16) || rs(4, BE=4096) || idlen(1=65) || keyid(65) || ciphertext
  const rsBytes = new Uint8Array(4);
  new DataView(rsBytes.buffer).setUint32(0, 4096, false);
  const idLenByte = new Uint8Array([asPublicBytes.length]);
  return concatBytes(salt, rsBytes, idLenByte, asPublicBytes, ciphertext);
}

async function sendOnePush(subscription, payloadObj, env) {
  const payloadStr = JSON.stringify(payloadObj);
  const [body, authHeader] = await Promise.all([
    encryptWebPushPayload(subscription, payloadStr),
    buildVapidAuthHeader(
      subscription.endpoint,
      env.VAPID_PUBLIC_KEY,
      env.VAPID_PRIVATE_JWK,
      env.VAPID_SUBJECT
    ),
  ]);

  const resp = await fetch(subscription.endpoint, {
    method: "POST",
    headers: {
      "Authorization": authHeader,
      "Content-Encoding": "aes128gcm",
      "Content-Type": "application/octet-stream",
      "TTL": "86400",
      "Urgency": "high",
    },
    body,
  });

  if (resp.status === 404 || resp.status === 410) {
    return { ok: false, gone: true, status: resp.status };
  }
  if (!resp.ok) {
    const errText = await resp.text().catch(() => "");
    return { ok: false, gone: false, status: resp.status, error: errText.slice(0, 200) };
  }
  return { ok: true, gone: false, status: resp.status };
}

function validateSubscription(sub) {
  if (!sub || typeof sub !== "object") return false;
  if (typeof sub.endpoint !== "string" || !sub.endpoint.startsWith("https://")) return false;
  if (!sub.keys || typeof sub.keys.p256dh !== "string" || typeof sub.keys.auth !== "string") return false;
  return true;
}

function detectDeviceSummary(ua, endpoint) {
  const s = String(ua || "");
  let device = "Desktop";
  if (/iPhone/i.test(s)) device = "iPhone";
  else if (/iPad/i.test(s)) device = "iPad";
  else if (/Android/i.test(s)) device = "Android";
  else if (/Macintosh|Mac OS X/i.test(s)) device = "Mac";
  else if (/Windows/i.test(s)) device = "Windows";
  else if (/Linux/i.test(s)) device = "Linux";

  let pushNet = "Other";
  try {
    const host = new URL(endpoint).hostname;
    if (host.includes("apple.com")) pushNet = "Apple";
    else if (host.includes("googleapis.com")) pushNet = "Google FCM";
    else if (host.includes("mozilla.com")) pushNet = "Mozilla";
    else if (host.includes("windows.com")) pushNet = "Microsoft WNS";
    else pushNet = host;
  } catch {}
  return { device, pushNet };
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);

    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: corsHeaders(request) });
    }

    try {
      // Health & public VAPID key
      if (request.method === "GET" && (url.pathname === "/" || url.pathname === "/vapid-key")) {
        return jsonResponse(request, {
          ok: true,
          service: "daily-news-web-push",
          publicKey: env.VAPID_PUBLIC_KEY || "",
        });
      }

      // Save / update a reader's push subscription + preferred language
      if (request.method === "POST" && url.pathname === "/subscribe") {
        const body = await request.json();
        const sub = body.subscription || body;
        if (!validateSubscription(sub)) {
          return jsonResponse(request, { ok: false, error: "Invalid push subscription" }, 400);
        }
        const lang = body.lang === "en" ? "en" : "zh";
        const keyId = "sub:" + (await sha256Hex(sub.endpoint));
        const { device, pushNet } = detectDeviceSummary(request.headers.get("User-Agent"), sub.endpoint);
        const cf = request.cf || {};
        await env.PUSH_SUBS.put(
          keyId,
          JSON.stringify({
            subscription: { endpoint: sub.endpoint, keys: { p256dh: sub.keys.p256dh, auth: sub.keys.auth } },
            lang,
            device,
            pushNet,
            country: cf.country || "Unknown",
            city: cf.city || "",
            updatedAt: new Date().toISOString(),
          })
        );
        console.log(JSON.stringify({ event: "subscribe", keyId: keyId.slice(0, 16), lang, device, country: cf.country || "" }));
        return jsonResponse(request, { ok: true, lang });
      }

      // Unsubscribe a device
      if (request.method === "POST" && url.pathname === "/unsubscribe") {
        const body = await request.json();
        const endpoint = body.endpoint || (body.subscription && body.subscription.endpoint);
        if (typeof endpoint !== "string" || !endpoint.startsWith("https://")) {
          return jsonResponse(request, { ok: false, error: "Invalid endpoint" }, 400);
        }
        const keyId = "sub:" + (await sha256Hex(endpoint));
        await env.PUSH_SUBS.delete(keyId);
        console.log(JSON.stringify({ event: "unsubscribe", keyId: keyId.slice(0, 16) }));
        return jsonResponse(request, { ok: true });
      }

      // Send a REAL end-to-end push test back to ONLY the caller's own device (optional 0-10s delay so user can lock phone!)
      if (request.method === "POST" && url.pathname === "/test") {
        const body = await request.json();
        const sub = body.subscription || body;
        if (!validateSubscription(sub)) {
          return jsonResponse(request, { ok: false, error: "Invalid push subscription" }, 400);
        }
        const lang = body.lang === "en" ? "en" : "zh";
        const delayMs = Math.min(10000, Math.max(0, Number(body.delay_ms) || 0));
        const payload =
          lang === "zh"
            ? {
                title: "Daily 每日早报 · 推送测试成功 ✅",
                body: "恭喜！您的手机已成功接入真实云端推送，今后每日 07:30 新早报上线将自动提醒。",
                url: "https://news.zwyco.com/",
                tag: "daily-test",
              }
            : {
                title: "Daily · Push Notification Test ✅",
                body: "Success! Real Cloudflare Web Push is working on your device. You'll get morning alerts at 07:30 AM MYT.",
                url: "https://news.zwyco.com/",
                tag: "daily-test",
              };

        if (delayMs > 0) {
          ctx.waitUntil(
            new Promise((resolve) => setTimeout(resolve, delayMs)).then(() => sendOnePush(sub, payload, env))
          );
          return jsonResponse(request, { ok: true, scheduled_delay_ms: delayMs });
        }

        const res = await sendOnePush(sub, payload, env);
        console.log(JSON.stringify({ event: "test_push", ok: res.ok, status: res.status }));
        return jsonResponse(request, { ok: res.ok, status: res.status, error: res.error || undefined }, res.ok ? 200 : 502);
      }

      // Broadcast morning edition to ALL subscribers (admin secret protected)
      if (request.method === "POST" && url.pathname === "/broadcast") {
        const auth = request.headers.get("Authorization") || "";
        const token = auth.startsWith("Bearer ") ? auth.slice(7).trim() : "";
        const authorized = await timingSafeEqualSecret(token, env.PUSH_ADMIN_SECRET || "");
        if (!authorized) {
          return jsonResponse(request, { ok: false, error: "Unauthorized" }, 401);
        }

        const body = await request.json();
        const date = String(body.date || "Today");
        const titleEn = String(body.title_en || `Daily (${date})`);
        const bodyEn = String(body.body_en || "Today's Malaysia & World briefing is ready.");
        const titleZh = String(body.title_zh || `Daily 每日早报（${date}）`);
        const bodyZh = String(body.body_zh || "今日马来西亚与国际深度早报已更新，点击阅读。");
        const targetUrlEn = String(body.url_en || `https://news.zwyco.com/#${date}-en`);
        const targetUrlZh = String(body.url_zh || `https://news.zwyco.com/#${date}-zh`);

        let cursor = undefined;
        let sent = 0;
        let failed = 0;
        let pruned = 0;
        let total = 0;

        do {
          const list = await env.PUSH_SUBS.list({ prefix: "sub:", cursor });
          cursor = list.list_complete ? undefined : list.cursor;

          await Promise.all(
            list.keys.map(async (k) => {
              total++;
              const raw = await env.PUSH_SUBS.get(k.name);
              if (!raw) return;
              let record;
              try {
                record = JSON.parse(raw);
              } catch {
                return;
              }
              if (!validateSubscription(record.subscription)) return;
              const isEn = record.lang === "en";
              const payload = {
                title: isEn ? titleEn : titleZh,
                body: isEn ? bodyEn : bodyZh,
                url: isEn ? targetUrlEn : targetUrlZh,
                tag: `daily-${date}`,
              };
              const res = await sendOnePush(record.subscription, payload, env);
              if (res.ok) {
                sent++;
              } else if (res.gone) {
                pruned++;
                await env.PUSH_SUBS.delete(k.name);
              } else {
                failed++;
                console.error(JSON.stringify({ event: "push_fail", status: res.status, error: res.error }));
              }
            })
          );
        } while (cursor);

        const broadcastSummary = {
          date,
          sent_at: new Date().toISOString(),
          total,
          sent,
          failed,
          pruned,
        };
        await env.PUSH_SUBS.put("meta:last_broadcast", JSON.stringify(broadcastSummary));
        console.log(JSON.stringify({ event: "broadcast", ...broadcastSummary }));
        return jsonResponse(request, { ok: true, ...broadcastSummary });
      }

      // Admin-only anonymous subscriber & last-broadcast stats
      if (request.method === "GET" && url.pathname === "/stats") {
        const auth = request.headers.get("Authorization") || "";
        const token = auth.startsWith("Bearer ") ? auth.slice(7).trim() : "";
        const authorized = await timingSafeEqualSecret(token, env.PUSH_ADMIN_SECRET || "");
        if (!authorized) {
          return jsonResponse(request, { ok: false, error: "Unauthorized" }, 401);
        }

        const byLang = {};
        const byDevice = {};
        const byPushNet = {};
        const byCountry = {};
        let total = 0;
        let cursor = undefined;

        do {
          const list = await env.PUSH_SUBS.list({ prefix: "sub:", cursor });
          cursor = list.list_complete ? undefined : list.cursor;
          await Promise.all(
            list.keys.map(async (k) => {
              const raw = await env.PUSH_SUBS.get(k.name);
              if (!raw) return;
              try {
                const rec = JSON.parse(raw);
                total++;
                const l = rec.lang || "zh";
                const d = rec.device || "Unknown";
                const p = rec.pushNet || detectDeviceSummary("", rec.subscription?.endpoint).pushNet;
                const c = rec.country || "Unknown";
                byLang[l] = (byLang[l] || 0) + 1;
                byDevice[d] = (byDevice[d] || 0) + 1;
                byPushNet[p] = (byPushNet[p] || 0) + 1;
                byCountry[c] = (byCountry[c] || 0) + 1;
              } catch {}
            })
          );
        } while (cursor);

        let lastBroadcast = null;
        try {
          const lb = await env.PUSH_SUBS.get("meta:last_broadcast");
          if (lb) lastBroadcast = JSON.parse(lb);
        } catch {}

        return jsonResponse(request, {
          ok: true,
          total_subscribers: total,
          by_lang: byLang,
          by_device: byDevice,
          by_push_network: byPushNet,
          by_country: byCountry,
          last_broadcast: lastBroadcast,
        });
      }

      return jsonResponse(request, { ok: false, error: "Not found" }, 404);
    } catch (err) {
      const msg = err instanceof Error ? err.message : String(err);
      console.error(JSON.stringify({ event: "unhandled_error", path: url.pathname, error: msg }));
      return jsonResponse(request, { ok: false, error: "Internal server error" }, 500);
    }
  },
};
