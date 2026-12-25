// charityrated.com engagement features that need email: rating alerts (follow a charity) and claimed profiles.
// Mail is sent through Cloudflare Email Service (env.EMAIL) from hello@charityrated.com; every message is
// copied (Bcc) to allmail@shelterdayout.com so Ward can read all site mail in one place.
// Visitor data kept: only the email address someone gives us, used for what they asked for. One-click unsubscribe.

const FROM = { email: "hello@charityrated.com", name: "CharityRated" };
const COPY = "allmail@shelterdayout.com";

const SCHEMA = [
  "CREATE TABLE IF NOT EXISTS follows(id INTEGER PRIMARY KEY, email TEXT, ein TEXT, token TEXT UNIQUE, confirmed INTEGER DEFAULT 0, last_score REAL, last_band TEXT, created TEXT, ip TEXT, UNIQUE(email, ein))",
  "CREATE TABLE IF NOT EXISTS claims(ein TEXT PRIMARY KEY, email TEXT, status TEXT DEFAULT 'live', about TEXT, impact TEXT, donate TEXT, volunteer TEXT, verified TEXT, updated TEXT)",
  "CREATE TABLE IF NOT EXISTS claim_tokens(token TEXT PRIMARY KEY, ein TEXT, email TEXT, expires INTEGER, ip TEXT)",
  "CREATE TABLE IF NOT EXISTS mail_in(id INTEGER PRIMARY KEY, received TEXT, mail_from TEXT, rcpt TEXT, subject TEXT, body TEXT)",
  "CREATE TABLE IF NOT EXISTS mail_out(id INTEGER PRIMARY KEY, sent TEXT, rcpt TEXT, subject TEXT, kind TEXT, ok INTEGER, err TEXT)",
];
let ready = false;
async function ensure(env) { if (ready) return; await env.DB.batch(SCHEMA.map((s) => env.DB.prepare(s))); ready = true; }

const poss = (n) => (/s$/i.test(n) ? n + "’" : n + "’s");
const now = () => new Date().toISOString();
const okEmail = (e) => /^[^\s@<>"']{1,64}@[A-Za-z0-9.-]{1,190}\.[A-Za-z]{2,24}$/.test(e || "");
const clean = (s, n) => String(s || "").replace(/<[^>]*>/g, "").replace(/[\u0000-\u0008\u000b-\u001f]/g, "").trim().slice(0, n);
const regDomain = (h) => String(h || "").toLowerCase().replace(/^https?:\/\//, "").replace(/\/.*$/, "").replace(/:\d+$/, "").replace(/^www\./, "");

export function makeEngage(H) {
  const { page, esc, titleCase, charityPath, SITE } = H;
  const base = `https://${SITE}`;

  function mailHtml(title, paras, button, footer) {
    return `<!doctype html><html><body style="margin:0;background:#f4f7f6;font-family:Helvetica,Arial,sans-serif"><table width="100%" cellpadding="0" cellspacing="0"><tr><td align="center" style="padding:24px 12px">
<table width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;background:#fff;border:1px solid #e3e7ec;border-radius:12px"><tr><td style="padding:18px 24px;border-bottom:4px solid #1b6b5a"><a href="${base}/" style="text-decoration:none;font-size:22px;font-weight:800;color:#1d2430">Charity<span style="color:#1b6b5a">Rated</span></a></td></tr>
<tr><td style="padding:24px;color:#1d2430;font-size:15px;line-height:1.55"><h1 style="font-size:21px;margin:0 0 12px">${esc(title)}</h1>${paras.map((p) => `<p style="margin:0 0 12px">${p}</p>`).join("")}
${button ? `<p style="margin:18px 0"><a href="${esc(button[1])}" style="display:inline-block;background:#1b6b5a;color:#fff;padding:12px 20px;border-radius:8px;text-decoration:none;font-weight:700">${esc(button[0])}</a></p>` : ""}</td></tr>
<tr><td style="padding:14px 24px;background:#f9fbfa;color:#5d6673;font-size:12px;border-top:1px solid #e3e7ec">${footer || ""}CharityRated is free and independent. Ratings come from public IRS filings. CharityRated is operated by AltMountain LLC, PO Box 2341, Vail, CO 81658.</td></tr></table></td></tr></table></body></html>`;
  }

  async function send(env, kind, to, subject, html, text, extra = {}) {
    let ok = 1, err = null;
    try { await env.EMAIL.send({ to, from: FROM, bcc: COPY, subject, html, text, ...extra }); }
    catch (e) { ok = 0; err = String((e && (e.code || e.message)) || e).slice(0, 300); console.log("MAIL ERR", kind, err); }
    try { await env.DB.prepare("INSERT INTO mail_out(sent,rcpt,subject,kind,ok,err) VALUES(?,?,?,?,?,?)").bind(now(), to, subject, kind, ok, err).run(); } catch {}
    return ok === 1;
  }

  const notice = (env, title, html, path = "/notice/") => new Response(page(env, { title: `${title} | CharityRated`, desc: "", path, index: false, body: `<h1>${esc(title)}</h1><div class="card">${html}</div>` }), { headers: { "content-type": "text/html; charset=utf-8", "cache-control": "no-store" } });

  async function form(req) { try { return await req.formData(); } catch { return new FormData(); } }

  // ---------- rating alerts ----------
  async function follow(req, env) {
    await ensure(env);
    const f = await form(req), email = clean(f.get("email"), 254).toLowerCase(), ein = String(f.get("ein") || "").replace(/\D/g, "");
    if (f.get("website")) return notice(env, "Thanks", "<p>Done.</p>");   // honeypot
    if (!okEmail(email) || ein.length !== 9) return notice(env, "Please check your email address", `<p>That doesn't look like a valid email address. <a href="javascript:history.back()">Go back</a> and try again.</p>`);
    const c = await env.DB.prepare("SELECT ein,name,score,band FROM charity WHERE ein=?").bind(ein).first();
    if (!c) return notice(env, "Charity not found", "<p>We couldn't find that charity.</p>");
    const ip = req.headers.get("cf-connecting-ip") || "";
    const recent = await env.DB.prepare("SELECT COUNT(*) n FROM follows WHERE ip=? AND created>?").bind(ip, new Date(Date.now() - 3600e3).toISOString()).first();
    if ((recent?.n || 0) >= 15) return notice(env, "Please try again later", "<p>Too many requests from your connection in the last hour.</p>");
    const name = titleCase(c.name);
    let row = await env.DB.prepare("SELECT token, confirmed FROM follows WHERE email=? AND ein=?").bind(email, ein).first();
    if (row && row.confirmed) return notice(env, "You're already following " + name, `<p>We'll email <b>${esc(email)}</b> when ${esc(poss(name))} rating changes.</p>`);
    const token = row ? row.token : crypto.randomUUID();
    if (!row) await env.DB.prepare("INSERT INTO follows(email,ein,token,confirmed,last_score,last_band,created,ip) VALUES(?,?,?,0,?,?,?,?)").bind(email, ein, token, c.score, c.band, now(), ip).run();
    const link = `${base}/follow/confirm/?t=${token}`, stop = `${base}/follow/stop/?t=${token}`;
    await send(env, "follow-confirm", email, `Confirm rating alerts for ${name}`,
      mailHtml(`Confirm your rating alerts`, [`You asked CharityRated to email you when <b>${esc(name)}</b>’s rating changes.`, "Please confirm with the button below. If you didn't ask for this, ignore this email and nothing will happen."], ["Yes, send me alerts", link], `<a href="${stop}" style="color:#5d6673">Not you? Remove this address</a><br>`),
      `You asked CharityRated to email you when ${poss(name)} rating changes. Confirm here: ${link}\n\nIf you didn't ask for this, ignore this email.`);
    return notice(env, "Check your email", `<p>We sent a confirmation link to <b>${esc(email)}</b>. Click it and we'll email you whenever <b>${esc(name)}</b>'s rating changes.</p><p class="note">We use your address only for these alerts and never share it.</p>`);
  }

  async function followToken(env, t, mode) {
    await ensure(env);
    const r = await env.DB.prepare("SELECT f.*, c.name, c.score, c.band FROM follows f LEFT JOIN charity c ON c.ein=f.ein WHERE f.token=?").bind(String(t || "")).first();
    if (!r) return notice(env, mode === "stop" ? "You're unsubscribed" : "Link not found", mode === "stop" ? "<p>This address won't get any more alerts.</p>" : "<p>This link is no longer valid.</p>");
    const name = titleCase(r.name || ""), path = r.name ? charityPath({ name: r.name, ein: r.ein }) : "/";
    if (mode === "stop") { await env.DB.prepare("DELETE FROM follows WHERE token=?").bind(t).run(); return notice(env, "You're unsubscribed", `<p>No more alerts for <a href="${path}">${esc(name)}</a>.</p>`); }
    await env.DB.prepare("UPDATE follows SET confirmed=1, last_score=?, last_band=? WHERE token=?").bind(r.score, r.band, t).run();
    return notice(env, "Alerts are on 🔔", `<p>We'll email you when <a href="${path}">${esc(name)}</a>'s rating changes. Right now it is <b>${r.score != null ? Number(r.score).toFixed(0) + "/100 " : ""}${esc(r.band)}</b>.</p><p class="note">Every alert has a one-click unsubscribe link.</p>`);
  }

  // daily: email followers when a rating moved (band change, or 3+ points)
  async function sendAlerts(env) {
    await ensure(env);
    const rs = await env.DB.prepare("SELECT f.id,f.email,f.token,f.last_score,f.last_band,c.ein,c.name,c.score,c.band FROM follows f JOIN charity c ON c.ein=f.ein WHERE f.confirmed=1 AND (IFNULL(c.band,'')<>IFNULL(f.last_band,'') OR ABS(IFNULL(c.score,0)-IFNULL(f.last_score,0))>=3) LIMIT 300").all();
    for (const r of rs.results) {
      const name = titleCase(r.name), url = `${base}${charityPath(r)}`, stop = `${base}/follow/stop/?t=${r.token}`;
      const was = `${r.last_score != null ? Number(r.last_score).toFixed(0) + "/100 " : ""}${r.last_band || ""}`.trim(), is = `${r.score != null ? Number(r.score).toFixed(0) + "/100 " : ""}${r.band || ""}`.trim();
      const ok = await send(env, "alert", r.email, `${poss(name)} rating changed: now ${is}`,
        mailHtml(`${poss(name)} rating changed`, [`<b>${esc(name)}</b> was <b>${esc(was || "not rated")}</b> and is now <b>${esc(is)}</b> on CharityRated, after new IRS data arrived.`, "See what changed on its profile."], ["See the rating", url], `<a href="${stop}" style="color:#5d6673">Unsubscribe from alerts for ${esc(name)}</a><br>`),
        `${name} was ${was || "not rated"} and is now ${is} on CharityRated.\n${url}\n\nUnsubscribe: ${stop}`,
        { headers: { "List-Unsubscribe": `<${stop}>` } });
      if (ok) await env.DB.prepare("UPDATE follows SET last_score=?, last_band=? WHERE id=?").bind(r.score, r.band, r.id).run();
    }
    return rs.results.length;
  }

  // ---------- claimed profiles ----------
  const siteOf = (c) => regDomain(c.web_final || c.website || "");
  const domainOk = (email, site) => { const d = email.split("@")[1] || ""; return !!site && (d === site || d.endsWith("." + site) || site.endsWith("." + d)); };

  async function claimForm(env, ein, msg = "") {
    const c = ein ? await env.DB.prepare("SELECT ein,name,city,state,website,web_final FROM charity WHERE ein=?").bind(ein).first() : null;
    if (!c) return notice(env, "Claim your charity's profile", `<p>Find your charity, then use the <b>Claim this profile</b> link on its page.</p><form action="/search/"><input name="q" style="padding:12px;width:100%;max-width:520px;border:1px solid #ccd;border-radius:8px" placeholder="Your charity's name or EIN"></form>`, "/claim/");
    const name = titleCase(c.name), site = siteOf(c);
    const how = site ? `<p>We'll email a sign-in link to an address at <b>${esc(site)}</b>, your website on file, to confirm you work there.</p>
<form method="post" action="/claim/"><input type="hidden" name="ein" value="${c.ein}"><input type="text" name="website" style="display:none" tabindex="-1" autocomplete="off">
<label>Your work email<br><input name="email" type="email" required placeholder="you@${esc(site)}" style="padding:12px;width:100%;max-width:420px;border:1px solid #ccd;border-radius:8px;margin:6px 0 10px"></label><br><button class="donate" style="border:0;cursor:pointer;font:inherit;font-weight:700">Email me a sign-in link</button></form>`
      : `<p>We don't have a website on file for ${esc(name)} from the IRS, so we can't confirm a work email automatically. Email <b>hello@${SITE}</b> from your charity's address with its EIN (${c.ein.slice(0, 2)}-${c.ein.slice(2)}) and we'll set it up by hand.</p>`;
    return notice(env, `Claim ${name}`, `${msg}<p>Claiming is free. It lets your charity add a description, impact numbers and links to its CharityRated profile. It never changes your score, which always comes from your IRS filings.</p>${how}`, "/claim/");
  }

  async function claimStart(req, env) {
    await ensure(env);
    const f = await form(req), email = clean(f.get("email"), 254).toLowerCase(), ein = String(f.get("ein") || "").replace(/\D/g, "");
    if (f.get("website")) return notice(env, "Thanks", "<p>Done.</p>");
    const c = await env.DB.prepare("SELECT ein,name,website,web_final FROM charity WHERE ein=?").bind(ein).first();
    if (!c) return claimForm(env, "");
    if (!okEmail(email)) return claimForm(env, ein, `<div class="flag">Please enter a valid email address.</div>`);
    const site = siteOf(c);
    if (!domainOk(email, site)) return claimForm(env, ein, `<div class="flag">The address must end in <b>@${esc(site)}</b>, your charity's website on file.</div>`);
    const recent = await env.DB.prepare("SELECT COUNT(*) n FROM claim_tokens WHERE ein=? AND expires>?").bind(ein, Date.now()).first();
    if ((recent?.n || 0) >= 5) return notice(env, "Please try again later", "<p>Several sign-in links were sent recently. Please use the newest one in your inbox.</p>");
    const token = crypto.randomUUID(), name = titleCase(c.name), link = `${base}/claim/edit/?t=${token}`;
    await env.DB.prepare("INSERT INTO claim_tokens(token,ein,email,expires,ip) VALUES(?,?,?,?,?)").bind(token, ein, email, Date.now() + 48 * 3600e3, req.headers.get("cf-connecting-ip") || "").run();
    await send(env, "claim-link", email, `Your sign-in link to claim ${name} on CharityRated`,
      mailHtml(`Claim ${name}`, [`Use the button below to claim and edit <b>${esc(name)}</b>’s free profile on CharityRated. The link works for 48 hours.`, "If you didn't ask for this, ignore this email."], ["Edit our profile", link]),
      `Claim and edit ${name}'s CharityRated profile (link works for 48 hours): ${link}\n\nIf you didn't ask for this, ignore this email.`);
    return notice(env, "Check your email", `<p>We sent a sign-in link to <b>${esc(email)}</b>. It works for 48 hours.</p>`);
  }

  async function tokenRow(env, t) {
    await ensure(env);
    return env.DB.prepare("SELECT t.*, c.name, c.website, c.web_final FROM claim_tokens t JOIN charity c ON c.ein=t.ein WHERE t.token=? AND t.expires>?").bind(String(t || ""), Date.now()).first();
  }

  async function claimEdit(env, t, saved = "") {
    const r = await tokenRow(env, t);
    if (!r) return notice(env, "This link has expired", `<p>Sign-in links work for 48 hours. <a href="/claim/">Request a new one</a>.</p>`);
    const cl = (await env.DB.prepare("SELECT * FROM claims WHERE ein=?").bind(r.ein).first()) || {};
    const name = titleCase(r.name), site = siteOf(r), inp = "padding:10px;width:100%;border:1px solid #ccd;border-radius:8px;margin:6px 0 12px;font:inherit";
    return notice(env, `Edit ${poss(name)} profile`, `${saved}<form method="post" action="/claim/save/"><input type="hidden" name="t" value="${esc(t)}">
<label><b>About your charity</b> (up to 800 characters)<textarea name="about" rows="5" maxlength="800" style="${inp}">${esc(cl.about || "")}</textarea></label>
<label><b>Impact numbers</b>, one per line, like "Meals served in 2025: 120,000" (up to 5 lines)<textarea name="impact" rows="5" maxlength="600" style="${inp}">${esc(cl.impact || "")}</textarea></label>
<label><b>Donate page</b> (must be on ${esc(site)})<input name="donate" value="${esc(cl.donate || "")}" placeholder="https://${esc(site)}/donate" style="${inp}"></label>
<label><b>Volunteer page</b> (must be on ${esc(site)})<input name="volunteer" value="${esc(cl.volunteer || "")}" placeholder="https://${esc(site)}/volunteer" style="${inp}"></label>
<button class="donate" style="border:0;cursor:pointer;font:inherit;font-weight:700">Save profile</button></form>
<p class="note">What you add shows on your profile marked "From the charity." It never changes your score. Changes can take up to a day to appear everywhere.</p>`, "/claim/edit/");
  }

  async function claimSave(req, env) {
    const f = await form(req), t = String(f.get("t") || ""), r = await tokenRow(env, t);
    if (!r) return notice(env, "This link has expired", `<p><a href="/claim/">Request a new sign-in link</a>.</p>`);
    const site = siteOf(r);
    const url = (v) => { v = clean(v, 300); if (!v) return ""; try { const u = new URL(/^https?:/i.test(v) ? v : "https://" + v); return u.protocol === "https:" && domainOk("x@" + u.hostname.replace(/^www\./, ""), site) ? u.toString() : null; } catch { return null; } };
    const donate = url(f.get("donate")), volunteer = url(f.get("volunteer"));
    if (donate === null || volunteer === null) return claimEdit(env, t, `<div class="flag">Links must be secure (https) pages on ${esc(site)}.</div>`);
    const about = clean(f.get("about"), 800), impact = clean(f.get("impact"), 600).split(/\r?\n/).map((x) => x.trim()).filter(Boolean).slice(0, 5).join("\n");
    await env.DB.prepare("INSERT INTO claims(ein,email,status,about,impact,donate,volunteer,verified,updated) VALUES(?,?, 'live',?,?,?,?,?,?) ON CONFLICT(ein) DO UPDATE SET email=excluded.email, about=excluded.about, impact=excluded.impact, donate=excluded.donate, volunteer=excluded.volunteer, updated=excluded.updated")
      .bind(r.ein, r.email, about, impact, donate, volunteer, now(), now()).run();
    try { const k = new URL(`${base}${charityPath(r)}`); await caches.default.delete(new Request(k.toString())); } catch {}
    await send(env, "claim-saved", r.email, `${poss(titleCase(r.name))} CharityRated profile was updated`, mailHtml("Your profile was updated", [`Thanks! The changes to <b>${esc(titleCase(r.name))}</b>'s profile are saved.`], ["View the profile", `${base}${charityPath(r)}`]), `Your changes to ${titleCase(r.name)}'s CharityRated profile are saved: ${base}${charityPath(r)}`);
    return claimEdit(env, t, `<div class="card" style="border-color:#1b7f4b;background:#eef8f2"><b>✓ Saved.</b> <a href="${charityPath(r)}">View your profile</a>.</div>`);
  }

  async function claimBlock(env, ein) {
    try { await ensure(env); const c = await env.DB.prepare("SELECT about,impact,donate,volunteer,updated FROM claims WHERE ein=? AND status='live'").bind(ein).first(); return c || null; } catch { return null; }
  }

  // ---------- incoming mail to hello@charityrated.com: keep a copy, forward to Ward's all-mail inbox ----------
  async function incoming(message, env) {
    try {
      await ensure(env);
      const raw = await new Response(message.raw).text();
      const body = raw.split(/\r?\n\r?\n/).slice(1).join("\n\n").slice(0, 60000);
      await env.DB.prepare("INSERT INTO mail_in(received,mail_from,rcpt,subject,body) VALUES(?,?,?,?,?)").bind(now(), message.from, message.to, (message.headers.get("subject") || "").slice(0, 300), body).run();
    } catch (e) { console.log("MAIL IN store failed", e && e.message); }
    try { await message.forward(COPY); } catch (e) { console.log("MAIL IN forward failed", e && e.message); }
  }

  return { follow, followToken, sendAlerts, claimForm, claimStart, claimEdit, claimSave, claimBlock, incoming };
}
