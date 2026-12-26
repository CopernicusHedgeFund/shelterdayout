// One-off foundation outreach (approved by Ward Dec 25, 2026). Sent once per recipient from hello@charityrated.com,
// triggered by POST /api/outreach-send/ with the private key whose SHA-256 is below. Already-sent recipients are skipped.
const KEY_SHA256 = "87c738519127de015353e5b4c4fefea23af94b925af818b363bf879211ea9b36";
const FROM = { email: "hello@charityrated.com", name: "Philip \"Ward\" McKinley III (CharityRated)" };
const MSGS = [
 {
  "to": "info@gatesfoundation.org",
  "subject": "A charity rating site that runs for under $100 a year",
  "text": "Hello Gates Foundation team,\n\nI'm writing because the Gates Foundation has been one of Charity Navigator's largest funders, and I think you'll find this useful.\n\nI built CharityRated (https://charityrated.com), a free, independent rating site that scores U.S. charities directly from their public IRS filings. It covers about 1.66 million IRS-registered charities, and 491,396 of them have a full 0-100 score from a published formula. Because it is fully automated, it costs less than $100 a year to run.\n\nFor comparison, the other major charity evaluators report yearly spending of $579,029 (CharityWatch), $2,284,379 (BBB Wise Giving Alliance), $7,840,893 (Charity Navigator) and $41,312,473 (Candid) on their tax year 2025 Form 990s. Those totals cover each organization's full operation, not just its website. There is a side-by-side comparison here:\nhttps://charityrated.com/charity-rating-sites-compared/\n\nI'm sharing this so your team knows a low-cost, open option exists for donors and for grantmaking research. I'm open to a few paths forward: a partnership, an acquisition of the site, or moving CharityRated into our nonprofit, Charity Good (https://charitygood.org), so it could take grant support to grow further. I'd welcome a short conversation if any of these fit your work or that of one of your grantees.\n\nThank you for your time.\n\nPhilip \"Ward\" McKinley III\nFounder, CharityRated\nAltMountain LLC, PO Box 2341, Vail, CO 81658\nhello@charityrated.com\n"
 },
 {
  "to": "4answers@macfound.org",
  "subject": "A charity rating site that runs for under $100 a year",
  "text": "Hello MacArthur Foundation team,\n\nI'm writing because MacArthur has supported both Charity Navigator and Candid, and I think you'll find this useful.\n\nI built CharityRated (https://charityrated.com), a free, independent rating site that scores U.S. charities directly from their public IRS filings. It covers about 1.66 million IRS-registered charities, and 491,396 of them have a full 0-100 score from a published formula. Because it is fully automated, it costs less than $100 a year to run.\n\nFor comparison, the other major charity evaluators report yearly spending of $579,029 (CharityWatch), $2,284,379 (BBB Wise Giving Alliance), $7,840,893 (Charity Navigator) and $41,312,473 (Candid) on their tax year 2025 Form 990s. Those totals cover each organization's full operation, not just its website. There is a side-by-side comparison here:\nhttps://charityrated.com/charity-rating-sites-compared/\n\nI'm sharing this so your team knows a low-cost, open option exists for donors and for grantmaking research. I'm open to a few paths forward: a partnership, an acquisition of the site, or moving CharityRated into our nonprofit, Charity Good (https://charitygood.org), so it could take grant support to grow further. I'd welcome a short conversation if any of these fit your work or that of one of your grantees.\n\nThank you for your time.\n\nPhilip \"Ward\" McKinley III\nFounder, CharityRated\nAltMountain LLC, PO Box 2341, Vail, CO 81658\nhello@charityrated.com\n"
 },
 {
  "to": "info@mott.org",
  "subject": "A charity rating site that runs for under $100 a year",
  "text": "Hello Mott Foundation team,\n\nI'm writing because the Mott Foundation supports Candid's work on nonprofit data, and I think you'll find this useful.\n\nI built CharityRated (https://charityrated.com), a free, independent rating site that scores U.S. charities directly from their public IRS filings. It covers about 1.66 million IRS-registered charities, and 491,396 of them have a full 0-100 score from a published formula. Because it is fully automated, it costs less than $100 a year to run.\n\nFor comparison, the other major charity evaluators report yearly spending of $579,029 (CharityWatch), $2,284,379 (BBB Wise Giving Alliance), $7,840,893 (Charity Navigator) and $41,312,473 (Candid) on their tax year 2025 Form 990s. Those totals cover each organization's full operation, not just its website. There is a side-by-side comparison here:\nhttps://charityrated.com/charity-rating-sites-compared/\n\nI'm sharing this so your team knows a low-cost, open option exists for donors and for grantmaking research. I'm open to a few paths forward: a partnership, an acquisition of the site, or moving CharityRated into our nonprofit, Charity Good (https://charitygood.org), so it could take grant support to grow further. I'd welcome a short conversation if any of these fit your work or that of one of your grantees.\n\nThank you for your time.\n\nPhilip \"Ward\" McKinley III\nFounder, CharityRated\nAltMountain LLC, PO Box 2341, Vail, CO 81658\nhello@charityrated.com\n"
 },
 {
  "to": "info@kresge.org",
  "subject": "A charity rating site that runs for under $100 a year",
  "text": "Hello Kresge Foundation team,\n\nI'm writing because Kresge has supported Candid's work on nonprofit data, and I think you'll find this useful.\n\nI built CharityRated (https://charityrated.com), a free, independent rating site that scores U.S. charities directly from their public IRS filings. It covers about 1.66 million IRS-registered charities, and 491,396 of them have a full 0-100 score from a published formula. Because it is fully automated, it costs less than $100 a year to run.\n\nFor comparison, the other major charity evaluators report yearly spending of $579,029 (CharityWatch), $2,284,379 (BBB Wise Giving Alliance), $7,840,893 (Charity Navigator) and $41,312,473 (Candid) on their tax year 2025 Form 990s. Those totals cover each organization's full operation, not just its website. There is a side-by-side comparison here:\nhttps://charityrated.com/charity-rating-sites-compared/\n\nI'm sharing this so your team knows a low-cost, open option exists for donors and for grantmaking research. I'm open to a few paths forward: a partnership, an acquisition of the site, or moving CharityRated into our nonprofit, Charity Good (https://charitygood.org), so it could take grant support to grow further. I'd welcome a short conversation if any of these fit your work or that of one of your grantees.\n\nThank you for your time.\n\nPhilip \"Ward\" McKinley III\nFounder, CharityRated\nAltMountain LLC, PO Box 2341, Vail, CO 81658\nhello@charityrated.com\n"
 },
 {
  "to": "info@hluce.org",
  "subject": "A charity rating site that runs for under $100 a year",
  "text": "Hello Henry Luce Foundation team,\n\nI'm writing because the Luce Foundation has supported Candid, and I think you'll find this useful.\n\nI built CharityRated (https://charityrated.com), a free, independent rating site that scores U.S. charities directly from their public IRS filings. It covers about 1.66 million IRS-registered charities, and 491,396 of them have a full 0-100 score from a published formula. Because it is fully automated, it costs less than $100 a year to run.\n\nFor comparison, the other major charity evaluators report yearly spending of $579,029 (CharityWatch), $2,284,379 (BBB Wise Giving Alliance), $7,840,893 (Charity Navigator) and $41,312,473 (Candid) on their tax year 2025 Form 990s. Those totals cover each organization's full operation, not just its website. There is a side-by-side comparison here:\nhttps://charityrated.com/charity-rating-sites-compared/\n\nI'm sharing this so your team knows a low-cost, open option exists for donors and for grantmaking research. I'm open to a few paths forward: a partnership, an acquisition of the site, or moving CharityRated into our nonprofit, Charity Good (https://charitygood.org), so it could take grant support to grow further. I'd welcome a short conversation if any of these fit your work or that of one of your grantees.\n\nThank you for your time.\n\nPhilip \"Ward\" McKinley III\nFounder, CharityRated\nAltMountain LLC, PO Box 2341, Vail, CO 81658\nhello@charityrated.com\n"
 },
 {
  "to": "support.sf@hearstfdn.org",
  "subject": "A charity rating site that runs for under $100 a year",
  "text": "Hello Hearst Foundations team,\n\nI'm writing because the Hearst Foundations have supported BBB Wise Giving Alliance, and I think you'll find this useful.\n\nI built CharityRated (https://charityrated.com), a free, independent rating site that scores U.S. charities directly from their public IRS filings. It covers about 1.66 million IRS-registered charities, and 491,396 of them have a full 0-100 score from a published formula. Because it is fully automated, it costs less than $100 a year to run.\n\nFor comparison, the other major charity evaluators report yearly spending of $579,029 (CharityWatch), $2,284,379 (BBB Wise Giving Alliance), $7,840,893 (Charity Navigator) and $41,312,473 (Candid) on their tax year 2025 Form 990s. Those totals cover each organization's full operation, not just its website. There is a side-by-side comparison here:\nhttps://charityrated.com/charity-rating-sites-compared/\n\nI'm sharing this so your team knows a low-cost, open option exists for donors and for grantmaking research. I'm open to a few paths forward: a partnership, an acquisition of the site, or moving CharityRated into our nonprofit, Charity Good (https://charitygood.org), so it could take grant support to grow further. I'd welcome a short conversation if any of these fit your work or that of one of your grantees.\n\nThank you for your time.\n\nPhilip \"Ward\" McKinley III\nFounder, CharityRated\nAltMountain LLC, PO Box 2341, Vail, CO 81658\nhello@charityrated.com\n"
 },
 {
  "to": "mail@rwjf.org",
  "subject": "A charity rating site that runs for under $100 a year",
  "text": "Hello Robert Wood Johnson Foundation team,\n\nI'm writing because RWJF supports Candid's general operations, and I think you'll find this useful.\n\nI built CharityRated (https://charityrated.com), a free, independent rating site that scores U.S. charities directly from their public IRS filings. It covers about 1.66 million IRS-registered charities, and 491,396 of them have a full 0-100 score from a published formula. Because it is fully automated, it costs less than $100 a year to run.\n\nFor comparison, the other major charity evaluators report yearly spending of $579,029 (CharityWatch), $2,284,379 (BBB Wise Giving Alliance), $7,840,893 (Charity Navigator) and $41,312,473 (Candid) on their tax year 2025 Form 990s. Those totals cover each organization's full operation, not just its website. There is a side-by-side comparison here:\nhttps://charityrated.com/charity-rating-sites-compared/\n\nI'm sharing this so your team knows a low-cost, open option exists for donors and for grantmaking research. I'm open to a few paths forward: a partnership, an acquisition of the site, or moving CharityRated into our nonprofit, Charity Good (https://charitygood.org), so it could take grant support to grow further. I'd welcome a short conversation if any of these fit your work or that of one of your grantees.\n\nThank you for your time.\n\nPhilip \"Ward\" McKinley III\nFounder, CharityRated\nAltMountain LLC, PO Box 2341, Vail, CO 81658\nhello@charityrated.com\n"
 }
];
async function sha(s) { const b = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s)); return [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, "0")).join(""); }
export async function outreachSend(env, req) {
  if (req.method !== "POST" || (await sha(req.headers.get("x-key") || "")) !== KEY_SHA256) return new Response("no", { status: 404 });
  await env.DB.prepare("CREATE TABLE IF NOT EXISTS mail_out(id INTEGER PRIMARY KEY, sent TEXT, rcpt TEXT, subject TEXT, kind TEXT, ok INTEGER, err TEXT)").run();
  const out = [];
  for (const m of MSGS) {
    const done = await env.DB.prepare("SELECT 1 FROM mail_out WHERE kind='outreach' AND ok=1 AND rcpt=?").bind(m.to).first();
    if (done) { out.push({ to: m.to, status: "already sent" }); continue; }
    let ok = 1, err = null;
    try { await env.EMAIL.send({ to: m.to, from: FROM, bcc: "allmail@shelterdayout.com", subject: m.subject, text: m.text }); }
    catch (e) { ok = 0; err = String((e && (e.code || e.message)) || e).slice(0, 300); }
    await env.DB.prepare("INSERT INTO mail_out(sent,rcpt,subject,kind,ok,err) VALUES(?,?,?,?,?,?)").bind(new Date().toISOString(), m.to, m.subject, "outreach", ok, err).run();
    out.push({ to: m.to, status: ok ? "sent" : "failed: " + err });
  }
  return new Response(JSON.stringify(out), { headers: { "content-type": "application/json", "x-robots-tag": "noindex" } });
}

// Daily check (runs with the site's morning cron): if a foundation replied to hello@charityrated.com, email Ward the reply.
const WATCH = /@([a-z0-9-]+\.)*(gatesfoundation\.org|macfound\.org|mott\.org|kresge\.org|hluce\.org|hearstfdn\.org|rwjf\.org)\b/i;
const NOTIFY = "mckinley@copernicushedgefund.com";
export async function outreachReplies(env) {
  await env.DB.prepare("CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT)").run();
  const last = Number((await env.DB.prepare("SELECT v FROM kv WHERE k='outreach_seen'").first())?.v || 0);
  let rows = [];
  try { rows = (await env.DB.prepare("SELECT id, received, mail_from, subject, body FROM mail_in WHERE id > ? ORDER BY id").bind(last).all()).results || []; } catch { return 0; }
  let n = 0, max = last;
  for (const r of rows) {
    max = Math.max(max, r.id);
    if (!WATCH.test(r.mail_from || "") && !/under \$100 a year/i.test(r.subject || "")) continue;
    if (/^(automatic reply|auto(matic)?[- ]?reply|out of (the )?office)/i.test(r.subject || "") || /postmaster@|mailer-daemon@/i.test(r.mail_from || "")) continue;
    const text = `A foundation replied to the CharityRated outreach email.\n\nFrom: ${r.mail_from}\nReceived: ${r.received}\nSubject: ${r.subject}\n\n${String(r.body || "").slice(0, 20000)}\n\nReply to them from hello@charityrated.com, or ask Claude to draft the answer.`;
    try { await env.EMAIL.send({ to: NOTIFY, from: { email: "hello@charityrated.com", name: "CharityRated" }, subject: `Foundation reply: ${r.subject || r.mail_from}`.slice(0, 200), text }); n++; } catch (e) { console.log("NOTIFY ERR", String(e && e.message || e)); return n; }
  }
  if (max > last) await env.DB.prepare("INSERT INTO kv(k,v) VALUES('outreach_seen',?) ON CONFLICT(k) DO UPDATE SET v=excluded.v").bind(String(max)).run();
  return n;
}
