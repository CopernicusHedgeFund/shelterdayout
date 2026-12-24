// charityrated.com — a Charity Good program. Cloudflare Worker that renders every page from the D1 database and caches it.
// Until env.LAUNCHED === "yes" every response carries X-Robots-Tag: noindex (nothing is offered to Google before launch).
// After launch a profile is indexable only if its row is in the current release (release_rank <= env.RELEASED), so pages are
// released in small batches (Ward: never add a bunch of pages at once).

const SITE = "charityrated.com";
const NTEE = {
  A: ["Arts, culture and humanities", "arts-culture", "Arts and Culture"], B: ["Education", "education"], C: ["Environment", "environment"],
  D: ["Animals", "animals", "Animal"], E: ["Health care", "health-care", "Health Care"], F: ["Mental health", "mental-health", "Mental Health"],
  G: ["Disease and disorder research", "diseases", "Disease"], H: ["Medical research", "medical-research", "Medical Research"], I: ["Crime and legal help", "legal-help", "Legal Aid"],
  J: ["Jobs and employment", "employment", "Employment"], K: ["Food, agriculture and nutrition", "food", "Food"], L: ["Housing and shelter", "housing", "Housing"],
  M: ["Public safety and disaster relief", "disaster-relief", "Disaster Relief"], N: ["Recreation and sports", "sports-recreation", "Sports and Recreation"],
  O: ["Youth development", "youth", "Youth"], P: ["Human services", "human-services", "Human Services"], Q: ["International aid and affairs", "international", "International Aid"],
  R: ["Civil rights and advocacy", "civil-rights", "Civil Rights"], S: ["Community improvement", "community", "Community"], T: ["Philanthropy and grantmaking", "grantmaking", "Grantmaking"],
  U: ["Science and technology", "science", "Science"], V: ["Social science", "social-science", "Social Science"], W: ["Public and society benefit", "public-benefit", "Public Benefit"],
  X: ["Religion", "religion"], Y: ["Mutual and membership benefit", "membership", "Membership"], Z: ["Unclassified", "unclassified"],
};
const SLUG2NTEE = Object.fromEntries(Object.entries(NTEE).map(([k, v]) => [v[1], k]));
const STATES = { AL: "Alabama", AK: "Alaska", AZ: "Arizona", AR: "Arkansas", CA: "California", CO: "Colorado", CT: "Connecticut", DE: "Delaware", DC: "District of Columbia", FL: "Florida", GA: "Georgia", HI: "Hawaii", ID: "Idaho", IL: "Illinois", IN: "Indiana", IA: "Iowa", KS: "Kansas", KY: "Kentucky", LA: "Louisiana", ME: "Maine", MD: "Maryland", MA: "Massachusetts", MI: "Michigan", MN: "Minnesota", MS: "Mississippi", MO: "Missouri", MT: "Montana", NE: "Nebraska", NV: "Nevada", NH: "New Hampshire", NJ: "New Jersey", NM: "New Mexico", NY: "New York", NC: "North Carolina", ND: "North Dakota", OH: "Ohio", OK: "Oklahoma", OR: "Oregon", PA: "Pennsylvania", RI: "Rhode Island", SC: "South Carolina", SD: "South Dakota", TN: "Tennessee", TX: "Texas", UT: "Utah", VT: "Vermont", VA: "Virginia", WA: "Washington", WV: "West Virginia", WI: "Wisconsin", WY: "Wyoming", PR: "Puerto Rico" };
const ST_SLUG = Object.fromEntries(Object.entries(STATES).map(([k, v]) => [v.toLowerCase().replace(/ /g, "-"), k]));

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const slug = (s) => String(s || "").toLowerCase().replace(/&/g, " and ").replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 70);
export const charityPath = (r) => `/charity/${slug(r.name)}-${r.ein}`;
const ACR = new Set("USA US ASPCA SPCA YMCA YWCA NAACP UNICEF AARP ACLU PTA PTO PTSA VFW BSA NFL NBA MLB NHL AIDS HIV ALS JDRF UCLA USC NYU MIT LGBT LGBTQ CEO II III IV DBA NW NE SW SE".split(" "));
const STREETW = new Set("ST RD DR LN CT PL BLVD PKWY HWY STE FL SQ TRL CTR MT FT".split(" "));
const SMALL = new Set("of and the for in to a an at on by with".split(" "));
const titleCase = (s) => String(s || "").split(/(\s+|-|\/)/).map((w, i) => {
  const u = w.toUpperCase(), l = w.toLowerCase();
  if (ACR.has(u.replace(/[^A-Z]/g, ""))) return u;
  if (/^[A-Z]{2,4}$/.test(u) && !/[AEIOUY]/.test(u) && !STREETW.has(u)) return u;
  if (i > 0 && SMALL.has(l)) return l;
  return l.charAt(0).toUpperCase() + l.slice(1);
}).join("");
const fmtEin = (e) => `${e.slice(0, 2)}-${e.slice(2)}`;
const money = (n) => (n == null ? "—" : "$" + Math.round(n).toLocaleString("en-US"));
const pct = (x) => (x == null || !isFinite(x) ? "—" : (x * 100).toFixed(1) + "%");
const taxYear = (tp) => (tp && tp.length >= 4 ? tp.slice(0, 4) : "");
const bandColor = { Exceptional: "#1b7f4b", Strong: "#2f8f9d", Fair: "#c98a12", Concerns: "#b3412e", Verified: "#2f6db3", "Not verified": "#8a8a8a" };

const FLAG_TEXT = {
  revoked: "The IRS automatically revoked this organization's tax-exempt status for not filing for three years in a row, and it has not been reinstated.",
  revoked_then_reinstated: "The IRS revoked this organization's exemption in the past; it was later reinstated.",
  not_in_pub78: "Not listed in IRS Publication 78, the list of organizations eligible to receive tax-deductible gifts.",
  large_deficit: "Spent more than 25% beyond its revenue in the latest year on file.",
  program_share_under_50pct: "Less than half of its spending went to programs in the latest year on file.",
  fundraising_over_50c_per_dollar: "Spent more than 50 cents to raise each dollar of contributions.",
  board_under_3: "Reported fewer than three voting board members.",
  material_diversion: "Reported on its Form 990 that it became aware of a significant diversion or misuse of its assets.",
  excess_benefit: "Reported on its Form 990 that it engaged in an excess benefit transaction with a disqualified person.",
  loan_to_officer: "Reported a loan outstanding to or from a current or former officer, director, trustee or key employee.",
};

const CSS = `:root{--ink:#1d2430;--muted:#5d6673;--line:#e3e7ec;--bg:#fbfcfd;--brand:#1b6b5a;--brand2:#e8f3ef}
*{box-sizing:border-box}body{margin:0;font:16px/1.55 -apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,Arial,sans-serif;color:var(--ink);background:var(--bg)}
a{color:var(--brand)}header{background:#fff;border-bottom:1px solid var(--line)}.wrap{max-width:1060px;margin:0 auto;padding:0 18px}
.top{display:flex;align-items:center;gap:18px;height:62px}.logo{font-weight:800;font-size:20px;text-decoration:none;color:var(--ink)}.logo b{color:var(--brand)}
nav a{margin-right:14px;text-decoration:none;color:var(--muted);font-size:15px}.sbox{margin-left:auto}.sbox input{padding:8px 10px;border:1px solid var(--line);border-radius:6px;width:220px}
h1{font-size:30px;line-height:1.2;margin:26px 0 6px}h2{font-size:21px;margin:30px 0 10px}.sub{color:var(--muted)}
.card{background:#fff;border:1px solid var(--line);border-radius:8px;padding:18px;margin:14px 0}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:14px}
table{border-collapse:collapse;width:100%;background:#fff}td,th{padding:8px 10px;border-bottom:1px solid var(--line);text-align:left;font-size:15px}th{color:var(--muted);font-weight:600}
.num{text-align:right;font-variant-numeric:tabular-nums}.pill{display:inline-block;padding:2px 9px;border-radius:20px;color:#fff;font-size:13px;font-weight:700}
.bar{height:10px;background:#edf0f3;border-radius:6px;overflow:hidden}.bar i{display:block;height:100%;background:var(--brand)}
.hero{display:flex;gap:26px;align-items:center;flex-wrap:wrap}.flag{border-left:4px solid #b3412e;padding:8px 12px;background:#fff5f3;margin:8px 0}
.note{font-size:13px;color:var(--muted)}footer{margin-top:50px;padding:26px 0;border-top:1px solid var(--line);background:#fff;font-size:14px;color:var(--muted)}
.lst a{display:block;padding:7px 0;border-bottom:1px solid var(--line);text-decoration:none}.cols{columns:3 210px}.cols a{display:block;padding:3px 0}
@media(max-width:640px){nav,.sbox{display:none}h1{font-size:25px}}`;

function ring(score, band) {
  const c = bandColor[band] || "#888";
  if (score == null) return `<svg width="120" height="120" viewBox="0 0 120 120" role="img" aria-label="${esc(band)}"><circle cx="60" cy="60" r="50" fill="none" stroke="${c}" stroke-width="10"/><path d="M38 61l15 15 30-32" fill="none" stroke="${c}" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/></svg>`;
  const L = 2 * Math.PI * 50, d = (L * score) / 100;
  return `<svg width="120" height="120" viewBox="0 0 120 120" role="img" aria-label="Score ${score} out of 100"><circle cx="60" cy="60" r="50" fill="none" stroke="#edf0f3" stroke-width="10"/><circle cx="60" cy="60" r="50" fill="none" stroke="${c}" stroke-width="10" stroke-dasharray="${d.toFixed(1)} ${L.toFixed(1)}" transform="rotate(-90 60 60)" stroke-linecap="round"/><text x="60" y="66" text-anchor="middle" font-size="30" font-weight="800" fill="${c}">${Number(score).toFixed(0)}</text><text x="60" y="84" text-anchor="middle" font-size="11" fill="#5d6673">out of 100</text></svg>`;
}

function page(env, { title, desc, path, body, index = true, jsonld = [] }) {
  const canon = `https://${SITE}${path}`;
  const robots = env.LAUNCHED === "yes" && index ? "index,follow" : "noindex,follow";
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>${esc(title)}</title><meta name="description" content="${esc(desc)}"><link rel="canonical" href="${canon}"><meta name="robots" content="${robots}">
<meta property="og:title" content="${esc(title)}"><meta property="og:description" content="${esc(desc)}"><meta property="og:url" content="${canon}"><meta property="og:type" content="website">
<style>${CSS}</style>${jsonld.map((j) => `<script type="application/ld+json">${JSON.stringify(j).replace(/</g, "\\u003c")}</script>`).join("")}</head><body>
<header><div class="wrap top"><a class="logo" href="/">Charity<b>Rated</b></a><nav><a href="/states/">States</a><a href="/causes/">Causes</a><a href="/how-we-rate/">How we rate</a><a href="/about/">About</a></nav>
<form class="sbox" action="/search/"><input name="q" placeholder="Search 1.5M+ charities" aria-label="Search charities"></form></div></header>
<main class="wrap">${body}</main>
<footer><div class="wrap">CharityRated is a free program of <a href="https://charitygood.org">Charity Good</a>, a 501(c)(3) public charity. Ratings are computed from public IRS filings; we never accept payment for a rating.
<br><a href="/how-we-rate/">How we rate</a> · <a href="/data-sources/">Data sources</a> · <a href="/corrections/">Corrections</a> · <a href="/privacy/">Privacy</a> · <a href="/terms/">Terms</a> · <a href="/about/">About</a></div></footer></body></html>`;
}

const crumbs = (items) => ({ "@context": "https://schema.org", "@type": "BreadcrumbList", itemListElement: items.map(([n, p], i) => ({ "@type": "ListItem", position: i + 1, name: n, item: `https://${SITE}${p}` })) });


function trendSvg(hist) {
  const h = (hist || []).filter((x) => x[1] != null).slice(-6); if (h.length < 2) return "";
  const max = Math.max(...h.map((x) => Math.max(x[1] || 0, x[2] || 0))) || 1, W = 560, H = 170, bw = W / h.length;
  const bars = h.map((x, i) => { const r = (x[1] || 0) / max * 120, e = (x[2] || 0) / max * 120, X = i * bw + 14;
    return `<rect x="${X}" y="${140 - r}" width="${bw / 2 - 10}" height="${r}" fill="#1b6b5a"><title>Revenue ${money(x[1])}</title></rect><rect x="${X + bw / 2 - 8}" y="${140 - e}" width="${bw / 2 - 10}" height="${e}" fill="#b9c7d3"><title>Expenses ${money(x[2])}</title></rect><text x="${X + bw / 2 - 12}" y="158" font-size="12" text-anchor="middle" fill="#5d6673">${String(x[0]).slice(0, 4)}</text>`; }).join("");
  return `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="Revenue and expenses by year">${bars}</svg><p class="note"><span style="color:#1b6b5a">■</span> Revenue <span style="color:#b9c7d3">■</span> Expenses, by tax period, as filed.</p>`;
}
const yesno = (v) => (v == null ? "Not reported" : v ? "Yes" : "No");

async function charityPage(env, ein) {
  const r = await env.DB.prepare("SELECT * FROM charity WHERE ein=?").bind(ein).first();
  if (!r) return null;
  const name = titleCase(r.name), stN = STATES[r.state] || r.state, cause = NTEE[(r.ntee || "Z")[0]] || NTEE.Z;
  const released = r.indexable === 1 && (r.release_rank ?? 1e12) <= Number(env.RELEASED || 0);
  const yr = taxYear(r.tax_pd);
  const flags = (r.flags || "").split(",").filter((f) => FLAG_TEXT[f]);
  const peers = await env.DB.prepare("SELECT ein,name,city,state,score,band FROM charity WHERE state=? AND substr(ntee,1,1)=? AND ein<>? AND depth<>'Verified' ORDER BY revenue DESC LIMIT 8").bind(r.state, (r.ntee || "Z")[0], ein).all();
  const near = await env.DB.prepare("SELECT ein,name,city,state,score,band FROM charity WHERE state=? AND city=? AND ein<>? ORDER BY (depth='Verified'), revenue DESC LIMIT 8").bind(r.state, r.city, ein).all();
  const verdict = r.depth === "Verified"
    ? (r.band === "Verified" ? `${name} is a registered 501(c)(3) charity in good standing with the IRS. It is a small organization that files the short 990-N postcard, so there are no financial figures to rate.` : `We could not verify ${name}'s standing with the IRS. See the notes below.`)
    : `${name} scores ${r.score} out of 100 (${r.band}) on CharityRated, based on its ${r.form === "990" ? "Form 990" : "Form 990-EZ"} for tax year ${yr} filed with the IRS.`;
  const legit = r.revoked && !String(r.flags).includes("reinstated") ? "No: its tax-exempt status is revoked." : r.pub78 ? "Yes. It is a registered 501(c)(3) and is listed by the IRS as eligible to receive tax-deductible donations." : "It is recognized by the IRS as a 501(c)(3), but it is not currently listed in Publication 78.";
  const pill = (label, v, weight) => v == null ? "" : `<tr><td>${label}</td><td style="width:45%"><div class="bar"><i style="width:${Math.max(2, v).toFixed(0)}%"></i></div></td><td class="num">${v.toFixed(0)}</td><td class="note">${weight}</td></tr>`;
  let money_html = "";
  if (r.expenses > 0) {
    const prog = r.program_exp, fund = r.fundraising_exp, other = r.program_exp != null ? r.expenses - r.program_exp - (fund || 0) : null;
    money_html = `<h2>Where the money goes (tax year ${yr})</h2><div class="card"><table>
<tr><th>Item</th><th class="num">Amount</th><th class="num">Share</th></tr>
<tr><td>Total revenue</td><td class="num">${money(r.revenue)}</td><td></td></tr>
<tr><td>Total expenses</td><td class="num">${money(r.expenses)}</td><td class="num">100.0%</td></tr>
${prog != null ? `<tr><td>Programs</td><td class="num">${money(prog)}</td><td class="num">${pct(prog / r.expenses)}</td></tr>` : ""}
${fund != null ? `<tr><td>Fundraising</td><td class="num">${money(fund)}</td><td class="num">${pct(fund / r.expenses)}</td></tr>` : ""}
${other != null && other >= 0 ? `<tr><td>Management and general</td><td class="num">${money(other)}</td><td class="num">${pct(other / r.expenses)}</td></tr>` : ""}
<tr><td>Net assets at year end</td><td class="num">${money(r.net_assets)}</td><td></td></tr>
${r.net_assets != null ? `<tr><td>Months of spending covered by net assets</td><td class="num">${(12 * r.net_assets / r.expenses).toFixed(1)}</td><td></td></tr>` : ""}
</table><p class="note">Source: the organization's Form ${r.form === "990" ? "990" : "990-EZ"} for tax year ${yr}, from IRS public e-file and Statistics of Income data. Figures are as filed.</p></div>`;
  }
  let hist = []; try { hist = JSON.parse(r.history || "[]"); } catch {}
  let progs = []; try { progs = JSON.parse(r.programs || "[]"); } catch {}
  const what = r.mission || progs.length ? `<h2>What ${esc(name)} does</h2><div class="card">${r.mission ? `<p>In its own words on its tax return: “${esc(r.mission)}”</p>` : ""}${progs.length ? `<table><tr><th>Largest programs reported</th><th class="num">Spending</th></tr>${progs.map((g) => `<tr><td>${esc(g.desc)}</td><td class="num">${money(g.exp)}</td></tr>`).join("")}</table>` : ""}</div>` : "";
  const gov = r.form === "990" ? `<h2>Board and policies</h2><div class="card"><table>
<tr><td>Voting board members</td><td>${r.voting_members ?? "Not reported"}${r.independent_members != null ? ` (${r.independent_members} independent)` : ""}</td></tr>
<tr><td>Financial statements audited by an independent accountant</td><td>${yesno(r.audited)}</td></tr>
<tr><td>Conflict-of-interest policy</td><td>${yesno(r.coi_policy)}</td></tr><tr><td>Whistleblower policy</td><td>${yesno(r.whistleblower)}</td></tr>
<tr><td>Document retention policy</td><td>${yesno(r.doc_retention)}</td></tr>
${r.employees != null ? `<tr><td>Employees</td><td>${Number(r.employees).toLocaleString("en-US")}</td></tr>` : ""}${r.volunteers ? `<tr><td>Volunteers</td><td>${Number(r.volunteers).toLocaleString("en-US")}</td></tr>` : ""}
${r.top_comp ? `<tr><td>Highest compensation reported for one person</td><td>${money(r.top_comp)}${r.top_comp_peer ? ` (median for similar charities: ${money(r.top_comp_peer)})` : ""}</td></tr>` : ""}
${r.peer_prog_share != null && r.expenses > 0 && r.program_exp != null ? `<tr><td>Program spending share vs similar charities</td><td>${pct(r.program_exp / r.expenses)} vs median ${pct(r.peer_prog_share)}</td></tr>` : ""}
</table><p class="note">Answers as reported on Form 990, Parts VI, VII, IX and XII.</p></div>` : "";
  const trend = hist.length >= 2 ? `<h2>Revenue and expenses over time</h2><div class="card">${trendSvg(hist)}</div>` : "";
  const list = (rows) => rows.results.map((p) => `<a href="${charityPath(p)}">${esc(titleCase(p.name))} <span class="note">${esc(titleCase(p.city))}, ${p.state} · ${p.score != null ? p.score.toFixed(0) + "/100" : esc(p.band)}</span></a>`).join("");
  const faq = { "@context": "https://schema.org", "@type": "FAQPage", mainEntity: [
    { "@type": "Question", name: `Is ${name} a legitimate charity?`, acceptedAnswer: { "@type": "Answer", text: legit } },
    { "@type": "Question", name: `What is ${name}'s charity rating?`, acceptedAnswer: { "@type": "Answer", text: verdict } }] };
  const org = { "@context": "https://schema.org", "@type": "NGO", name, taxID: fmtEin(r.ein), address: { "@type": "PostalAddress", addressLocality: titleCase(r.city), addressRegion: r.state, addressCountry: "US" }, ...(r.website ? { url: /^https?:/.test(r.website) ? r.website : "https://" + r.website } : {}), nonprofitStatus: "Nonprofit501c3" };
  const body = `<p class="note"><a href="/">Home</a> › <a href="/state/${slug(stN)}/">${esc(stN)}</a> › <a href="/state/${slug(stN)}/${slug(r.city)}/">${esc(titleCase(r.city))}</a></p>
<div class="hero">${ring(r.score, r.band)}<div><h1>${esc(name)}</h1><div class="sub">${esc(titleCase(r.city))}, ${esc(stN)} · EIN ${fmtEin(r.ein)} · ${esc(cause[0])}</div>
<p><span class="pill" style="background:${bandColor[r.band] || "#888"}">${esc(r.band)}</span> <span class="note">Data depth: ${esc(r.depth)}${yr ? ` · latest filing: tax year ${yr}` : ""}</span></p></div></div>
<div class="card"><p><strong>Rating summary.</strong> ${esc(verdict)}</p><p><strong>Is it legit?</strong> ${esc(legit)}</p></div>
${flags.length ? `<h2>Things to know</h2>${flags.map((f) => `<div class="flag">${esc(FLAG_TEXT[f])}</div>`).join("")}` : ""}
${r.score != null ? `<h2>How the score breaks down</h2><div class="card"><table><tr><th>Pillar</th><th></th><th class="num">Score</th><th>Weight</th></tr>
${pill("Legitimacy", r.p_legit, "25%")}${pill("Financial health", r.p_fin, "25%")}${pill("Efficiency vs similar charities", r.p_eff, "25%")}${pill("Accountability", r.p_acct, "15%")}${pill("Transparency", r.p_transp, "10%")}
</table><p class="note">Pillars without data are left out and the rest re-weighted. <a href="/how-we-rate/">How we rate</a>.</p></div>` : ""}
${what}${money_html}${trend}${gov}
<h2>Details</h2><div class="card"><table>
<tr><td>Legal name</td><td>${esc(r.name)}</td></tr><tr><td>EIN</td><td>${fmtEin(r.ein)}</td></tr>
<tr><td>Location</td><td>${r.street ? esc(titleCase(r.street)) + ", " : ""}${esc(titleCase(r.city))}, ${esc(r.state)} ${esc(r.zip)}</td></tr>
<tr><td>Cause</td><td><a href="/cause/${cause[1]}/">${esc(cause[0])}</a>${r.ntee ? ` (NTEE ${esc(r.ntee)})` : ""}</td></tr>
<tr><td>IRS ruling year</td><td>${esc((r.ruling || "").slice(0, 4))}</td></tr>
<tr><td>Tax-deductible gifts (Pub 78)</td><td>${r.pub78 ? "Yes" : "Not listed"}</td></tr>
${r.website ? `<tr><td>Website (as given to the IRS)</td><td>${esc(r.website)}</td></tr>` : ""}
<tr><td>IRS record</td><td><a href="https://apps.irs.gov/app/eos/details/?ein=${r.ein}" rel="nofollow">IRS Tax Exempt Organization Search</a></td></tr>
</table></div>
${peers.results.length ? `<h2>Similar charities in ${esc(stN)}</h2><div class="card lst">${list(peers)}</div>` : ""}
${near.results.length ? `<h2>Other charities in ${esc(titleCase(r.city))}</h2><div class="card lst">${list(near)}</div>` : ""}
<p class="note">Is something wrong on this page? <a href="/corrections/?ein=${r.ein}">Request a correction</a>. Are you this charity? Claiming profiles is coming soon.</p>`;
  const t = r.depth === "Verified" ? `${name} — Is it legit? IRS status | CharityRated` : `${name} Rating: ${r.score?.toFixed(0)}/100 | CharityRated`;
  return page(env, { title: t, desc: verdict.slice(0, 155), path: charityPath(r), body, index: released, jsonld: [org, faq, crumbs([["Home", "/"], [stN, `/state/${slug(stN)}/`], [name, charityPath(r)]])] });
}

const rowList = (rs) => `<table><tr><th>Charity</th><th>City</th><th class="num">Revenue</th><th>Rating</th></tr>${rs.map((p) => `<tr><td><a href="${charityPath(p)}">${esc(titleCase(p.name))}</a></td><td>${esc(titleCase(p.city))}</td><td class="num">${money(p.revenue)}</td><td><span class="pill" style="background:${bandColor[p.band] || "#888"}">${p.score != null ? p.score.toFixed(0) : esc(p.band)}</span></td></tr>`).join("")}</table>`;

async function statePage(env, st, citySlug) {
  const stN = STATES[st];
  if (citySlug) {
    const cities = await env.DB.prepare("SELECT city, n FROM city_counts WHERE state=?").bind(st).all();
    const c = cities.results.find((x) => slug(x.city) === citySlug); if (!c) return null;
    const rs = await env.DB.prepare("SELECT ein,name,city,state,revenue,score,band FROM charity WHERE state=? AND city=? ORDER BY (depth='Verified'), revenue DESC LIMIT 300").bind(st, c.city).all();
    const rated = rs.results.filter((x) => x.score != null).length;
    const body = `<p class="note"><a href="/">Home</a> › <a href="/state/${slug(stN)}/">${esc(stN)}</a></p><h1>Charities in ${esc(titleCase(c.city))}, ${esc(st)}</h1>
<p class="sub">${c.n.toLocaleString("en-US")} IRS-registered 501(c)(3) charities are based in ${esc(titleCase(c.city))}. ${rated.toLocaleString("en-US")} of those shown file full financial returns and carry a CharityRated score.</p>${rowList(rs.results)}`;
    return page(env, { title: `Best Charities in ${titleCase(c.city)}, ${st}: Ratings | CharityRated`, desc: `Ratings and IRS status for ${c.n} charities in ${titleCase(c.city)}, ${stN}.`, path: `/state/${slug(stN)}/${citySlug}/`, body, index: rated >= 3 && c.n >= 5, jsonld: [crumbs([["Home", "/"], [stN, `/state/${slug(stN)}/`], [titleCase(c.city), `/state/${slug(stN)}/${citySlug}/`]])] });
  }
  const tot = await env.DB.prepare("SELECT n, rated FROM state_counts WHERE state=?").bind(st).first();
  const top = await env.DB.prepare("SELECT ein,name,city,state,revenue,score,band FROM charity WHERE state=? AND depth='Full' ORDER BY revenue DESC LIMIT 50").bind(st).all();
  const cities = await env.DB.prepare("SELECT city, n FROM city_counts WHERE state=? AND n>=5 ORDER BY n DESC LIMIT 120").bind(st).all();
  const body = `<p class="note"><a href="/">Home</a> › <a href="/states/">States</a></p><h1>Charities in ${esc(stN)}</h1>
<p class="sub">${(tot?.n || 0).toLocaleString("en-US")} IRS-registered 501(c)(3) charities, ${(tot?.rated || 0).toLocaleString("en-US")} with a CharityRated score.</p>
<h2>Largest rated charities in ${esc(stN)}</h2>${rowList(top.results)}<h2>Charities by city</h2><div class="card cols">${cities.results.map((c) => `<a href="/state/${slug(stN)}/${slug(c.city)}/">${esc(titleCase(c.city))} <span class="note">${c.n}</span></a>`).join("")}</div>`;
  return page(env, { title: `${stN} Charity Ratings: ${(tot?.n || 0).toLocaleString("en-US")} Charities | CharityRated`, desc: `Ratings and IRS status for every 501(c)(3) charity in ${stN}.`, path: `/state/${slug(stN)}/`, body, jsonld: [crumbs([["Home", "/"], [stN, `/state/${slug(stN)}/`]])] });
}

async function causePage(env, letter, cslug) {
  const [label] = NTEE[letter];
  const top = await env.DB.prepare("SELECT ein,name,city,state,revenue,score,band FROM charity WHERE substr(ntee,1,1)=? AND depth='Full' AND score IS NOT NULL ORDER BY revenue DESC LIMIT 100").bind(letter).all();
  const n = await env.DB.prepare("SELECT n FROM cause_counts WHERE letter=?").bind(letter).first();
  const body = `<p class="note"><a href="/">Home</a> › <a href="/causes/">Causes</a></p><h1>${esc(label)} charity ratings</h1><p class="sub">${(n?.n || 0).toLocaleString("en-US")} registered 501(c)(3) charities work in ${esc(label.toLowerCase())}. These are the 100 largest that file a full Form 990, with their CharityRated scores.</p>${rowList(top.results)}`;
  return page(env, { title: `Best ${NTEE[letter][2] || label} Charities: Ratings | CharityRated`, desc: `Ratings for the largest ${label.toLowerCase()} charities, computed from their IRS filings.`, path: `/cause/${cslug}/`, body });
}

async function search(env, q) {
  q = (q || "").trim().slice(0, 80);
  let rs = { results: [] };
  if (/^\d{2}-?\d{7}$/.test(q)) rs = await env.DB.prepare("SELECT ein,name,city,state,revenue,score,band FROM charity WHERE ein=?").bind(q.replace("-", "")).all();
  else if (q.length >= 3) rs = await env.DB.prepare("SELECT ein,name,city,state,revenue,score,band FROM charity WHERE name LIKE ? ORDER BY (depth='Verified'), revenue DESC LIMIT 50").bind(q.toUpperCase().replace(/[%_]/g, "") + "%").all();
  const body = `<h1>Search charities</h1><form action="/search/"><input name="q" value="${esc(q)}" style="padding:10px;width:100%;max-width:520px;border:1px solid #ccd;border-radius:6px" placeholder="Charity name or EIN"></form>${q ? `<p class="sub">${rs.results.length} result(s) for “${esc(q)}”. Names starting with these words, largest first.</p>${rowList(rs.results)}` : ""}`;
  return page(env, { title: "Search charities | CharityRated", desc: "Search IRS-registered charities by name or EIN.", path: "/search/", body, index: false });
}

const STATIC = {
  "/how-we-rate/": ["How CharityRated rates charities", "Our 0–100 score, its five pillars and exactly where each number comes from.", `<h1>How we rate charities</h1>
<p>Every CharityRated score is computed from the charity's own filings with the IRS. No charity can pay for a rating or pay to change one.</p>
<h2>The five pillars</h2><table><tr><th>Pillar</th><th>Weight</th><th>What it checks</th></tr>
<tr><td>Legitimacy</td><td>25%</td><td>Recognized 501(c)(3); never had its exemption revoked; listed in IRS Publication 78 as eligible for tax-deductible gifts; active IRS status.</td></tr>
<tr><td>Financial health</td><td>25%</td><td>Months of spending covered by net assets (12 months or more earns full marks), surplus or deficit, and liabilities compared with assets.</td></tr>
<tr><td>Efficiency</td><td>25%</td><td>Share of spending that goes to programs, compared with the median of similar charities (same cause and size), and fundraising cost per dollar raised.</td></tr>
<tr><td>Accountability</td><td>15%</td><td>Independent board members, audited financial statements, and conflict-of-interest, whistleblower and document-retention policies, as answered on Form 990.</td></tr>
<tr><td>Transparency</td><td>10%</td><td>Whether the charity lists a website with the IRS. Claimed and completed profiles will count here when claiming opens.</td></tr></table>
<h2>Score bands</h2><p><b>85–100 Exceptional</b> · <b>70–84 Strong</b> · <b>50–69 Fair</b> · <b>below 50 Concerns</b>. A charity whose exemption is revoked scores 0.</p>
<h2>Data depth</h2><p><b>Full</b>: files Form 990, all five pillars. <b>Basic</b>: files Form 990-EZ, so no functional expense or governance answers; those pillars are left out and the others re-weighted. <b>Verified</b>: very small charities that file the 990-N postcard. There are no financial figures to judge, so we show IRS standing only (Verified / Not verified) and no number.</p>
<h2>What a score is not</h2><p>A score measures financial health and accountability from public filings. It does not measure a charity's impact, and a small or new charity can do excellent work with a modest score. We update every month as the IRS publishes new data.</p>`],
  "/data-sources/": ["Data sources | CharityRated", "Every source CharityRated uses, all public IRS records.", `<h1>Data sources</h1><p>All data comes from public records published by the U.S. Internal Revenue Service, which are U.S. government works free to reuse. We do not copy data from other rating sites.</p>
<table><tr><th>Source</th><th>Used for</th></tr><tr><td>IRS Exempt Organizations Business Master File</td><td>Every registered 501(c)(3): name, city, state, cause code, ruling year, status</td></tr>
<tr><td>IRS Publication 78 data</td><td>Eligibility to receive tax-deductible gifts</td></tr><tr><td>IRS Automatic Revocation List</td><td>Revoked and reinstated exemptions</td></tr>
<tr><td>IRS Form 990-N (e-Postcard) data</td><td>Filing year and website for small charities</td></tr><tr><td>IRS Statistics of Income annual extracts of Forms 990 and 990-EZ</td><td>Financial figures and governance answers used in scores</td></tr></table>
<p>Updated monthly. For small charities that file the postcard, we show city and state only, never a street address, because those addresses are often a volunteer's home.</p>`],
  "/about/": ["About CharityRated", "CharityRated is a free charity rating program of Charity Good, a 501(c)(3) public charity.", `<h1>About CharityRated</h1><p>CharityRated helps donors check any U.S. charity before they give: whether it is legitimate, how healthy its finances are and where its money goes. It covers every IRS-registered 501(c)(3), not just the largest.</p>
<p>CharityRated is run by <a href="https://charitygood.org">Charity Good</a>, a 501(c)(3) public charity founded by Philip "Ward" McKinley III and Philip McKinley IV. Ratings are free to use. We never accept payment for a rating.</p>
<h2>Conflict of interest</h2><p>Charity Good itself is a small charity and appears in our database like any other. It is scored by the same formula, with no adjustment.</p>`],
  "/corrections/": ["Request a correction | CharityRated", "How to report an error on a CharityRated profile.", `<h1>Request a correction</h1><p>Our figures come straight from IRS filings. If a figure is wrong because the IRS data is wrong or out of date, or if we made an error, email <b>hello@charityrated.com</b> with the charity's EIN, the figure, and a link to the filing that shows the correct number. We review every request and reply within 10 business days.</p><p>We cannot remove a registered charity's public IRS record, but we will always fix a mistake.</p>`],
  "/privacy/": ["Privacy | CharityRated", "CharityRated privacy policy.", `<h1>Privacy</h1><p>We do not use advertising cookies or sell any data. We count page views without cookies to understand traffic. If you email us, we use your address only to reply.</p><p>Charity profiles contain organization records from the IRS. For very small charities we show city and state only, not a street address.</p>`],
  "/terms/": ["Terms of use | CharityRated", "CharityRated terms of use.", `<h1>Terms of use</h1><p>CharityRated is provided for information. Scores are opinions computed by a published formula from public filings and are not financial, legal or tax advice. Check a charity's own documents before making a large gift.</p><p>You may link to and quote CharityRated pages with attribution. Automated copying, scraping or bulk downloading of the site is not permitted; the underlying IRS data is available free from the IRS.</p>`],
};

async function home(env) {
  const s = await env.DB.prepare("SELECT SUM(n) n, SUM(rated) rated FROM state_counts").first();
  const states = Object.entries(STATES).map(([k, v]) => `<a href="/state/${slug(v)}/">${v}</a>`).join("");
  const causes = Object.entries(NTEE).map(([, v]) => `<a href="/cause/${v[1]}/">${v[0]}</a>`).join("");
  const body = `<div style="padding:34px 0 10px"><h1 style="font-size:38px">Check any charity before you give</h1><p class="sub" style="font-size:18px">Free ratings for all ${(s?.n || 0).toLocaleString("en-US")} IRS-registered charities in the U.S., computed from their own tax filings. ${(s?.rated || 0).toLocaleString("en-US")} have a full 0–100 score.</p>
<form action="/search/"><input name="q" style="padding:14px;width:100%;max-width:620px;font-size:17px;border:1px solid #ccd;border-radius:8px" placeholder="Search by charity name or EIN"></form></div>
<div class="grid"><div class="card"><b>Is it legit?</b><br><span class="note">IRS status, revocations and tax-deductibility for every charity.</span></div><div class="card"><b>Where does the money go?</b><br><span class="note">Programs, fundraising and overhead, straight from the Form 990.</span></div><div class="card"><b>Compared with peers</b><br><span class="note">Each charity is measured against similar charities of the same cause and size.</span></div></div>
<h2>Browse by state</h2><div class="card cols">${states}</div><h2>Browse by cause</h2><div class="card cols">${causes}</div>`;
  return page(env, { title: "CharityRated: Charity Ratings for Every U.S. Charity", desc: "Free charity ratings and IRS status for every U.S. 501(c)(3), computed from their tax filings. Check any charity before you give.", path: "/", body, jsonld: [{ "@context": "https://schema.org", "@type": "WebSite", name: "CharityRated", url: `https://${SITE}/`, potentialAction: { "@type": "SearchAction", target: `https://${SITE}/search/?q={q}`, "query-input": "required name=q" } }] });
}

async function sitemap(env, path) {
  const base = `https://${SITE}`;
  if (path === "/sitemap.xml") {
    const n = Number(env.RELEASED || 0), parts = Math.ceil(n / 40000);
    const maps = ["/sitemap-hubs.xml", ...Array.from({ length: parts }, (_, i) => `/sitemap-charities-${i + 1}.xml`)];
    return `<?xml version="1.0" encoding="UTF-8"?><sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">${maps.map((m) => `<sitemap><loc>${base}${m}</loc></sitemap>`).join("")}</sitemapindex>`;
  }
  let urls = [];
  if (path === "/sitemap-hubs.xml") {
    urls = ["/", "/how-we-rate/", "/data-sources/", "/about/", "/states/", "/causes/", ...Object.values(STATES).map((v) => `/state/${slug(v)}/`), ...Object.values(NTEE).map((v) => `/cause/${v[1]}/`)];
  } else {
    const m = path.match(/^\/sitemap-charities-(\d+)\.xml$/); if (!m) return null;
    const i = Number(m[1]), lo = (i - 1) * 40000, hi = Math.min(i * 40000, Number(env.RELEASED || 0));
    const rs = await env.DB.prepare("SELECT ein,name FROM charity WHERE indexable=1 AND release_rank>? AND release_rank<=? ORDER BY release_rank").bind(lo, hi).all();
    urls = rs.results.map(charityPath);
  }
  return `<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">${urls.map((u) => `<url><loc>${base}${u}</loc></url>`).join("")}</urlset>`;
}

async function route(req, env) {
  const url = new URL(req.url); let p = url.pathname;
  const html = (s, status = 200) => s == null ? null : new Response(s, { status, headers: { "content-type": "text/html; charset=utf-8" } });
  if (p === "/robots.txt") return new Response(env.LAUNCHED === "yes" ? `User-agent: *\nAllow: /\nDisallow: /search/\nSitemap: https://${SITE}/sitemap.xml\n` : "User-agent: *\nDisallow: /\n", { headers: { "content-type": "text/plain" } });
  if (p.startsWith("/sitemap")) { const x = await sitemap(env, p); return x ? new Response(x, { headers: { "content-type": "application/xml" } }) : null; }
  if (p !== "/" && !p.endsWith("/") && !p.includes(".")) return Response.redirect(`${url.origin}${p}/${url.search}`, 301);
  if (p === "/") return html(await home(env));
  if (p === "/search/") return html(await search(env, url.searchParams.get("q")));
  if (STATIC[p]) { const [t, d, b] = STATIC[p]; return html(page(env, { title: t, desc: d, path: p, body: b })); }
  if (p === "/states/") return html(page(env, { title: "Charities by State | CharityRated", desc: "Browse charity ratings in every U.S. state.", path: p, body: `<h1>Charities by state</h1><div class="card cols">${Object.values(STATES).map((v) => `<a href="/state/${slug(v)}/">${v}</a>`).join("")}</div>` }));
  if (p === "/causes/") return html(page(env, { title: "Charities by Cause | CharityRated", desc: "Browse charity ratings by cause.", path: p, body: `<h1>Charities by cause</h1><div class="card cols">${Object.values(NTEE).map((v) => `<a href="/cause/${v[1]}/">${v[0]}</a>`).join("")}</div>` }));
  let m;
  if ((m = p.match(/^\/charity\/(?:[a-z0-9-]*-)?(\d{9})\/$/))) {
    const r = await env.DB.prepare("SELECT ein,name FROM charity WHERE ein=?").bind(m[1]).first();
    if (r && charityPath(r) + "/" !== p) return Response.redirect(`${url.origin}${charityPath(r)}/`, 301);
    return html(await charityPage(env, m[1]));
  }
  if ((m = p.match(/^\/state\/([a-z-]+)\/(?:([a-z0-9-]+)\/)?$/)) && ST_SLUG[m[1]]) return html(await statePage(env, ST_SLUG[m[1]], m[2]));
  if ((m = p.match(/^\/cause\/([a-z-]+)\/$/)) && SLUG2NTEE[m[1]]) return html(await causePage(env, SLUG2NTEE[m[1]], m[1]));
  return null;
}

export default {
  async fetch(req, env, ctx) {
    if (req.method !== "GET" && req.method !== "HEAD") return new Response("Method not allowed", { status: 405 });
    const cache = caches.default, key = new Request(new URL(req.url).toString(), { method: "GET" });
    let res = await cache.match(key);
    if (!res) {
      try { res = await route(req, env); } catch (e) { console.log("ERR", req.url, e && e.stack); res = new Response("Temporary error", { status: 503, headers: { "retry-after": "60" } }); }
      if (!res) res = new Response(page(env, { title: "Page not found | CharityRated", desc: "", path: new URL(req.url).pathname, body: `<h1>Page not found</h1><p><a href="/search/">Search charities</a></p>`, index: false }), { status: 404, headers: { "content-type": "text/html; charset=utf-8" } });
      res = new Response(res.body, res);
      if (res.status === 200) res.headers.set("cache-control", "public, max-age=3600, s-maxage=86400");
      if (env.LAUNCHED !== "yes") res.headers.set("x-robots-tag", "noindex, nofollow");
      if (res.status === 200 && req.method === "GET") ctx.waitUntil(cache.put(key, res.clone()));
    }
    return res;
  },
};
