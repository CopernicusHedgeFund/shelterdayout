#!/usr/bin/env python3
"""charityrated.com XML lane: reads ONE IRS Form 990-series e-file zip (public domain, apps.irs.gov TEOS downloads) and
keeps only organization-level facts needed for ratings. Run as one GitHub job per zip (the "lanes").
Usage: xml_lane.py <zip url> <out.jsonl.gz>
Kept: EIN, form, tax period, website, mission text (the organization's own words on its return, max 600 chars),
financial totals incl. Part IX functional expenses, Part VI governance answers, audit, employees/volunteers,
the single highest reported compensation AMOUNT (no names), formation year, top program descriptions.
Never kept: any person's name, address, signature, preparer details. 990-PF and 990-T returns are skipped."""
import gzip, io, json, os, re, sys, time, urllib.request, zipfile
import xml.etree.ElementTree as ET

url, outp = sys.argv[1], sys.argv[2]
UA = {"User-Agent": "charityrated.com data job (Charity Good, a 501(c)(3)); contact hello@charityrated.com"}
tmp = "/tmp/lane.zip"
if url.startswith('/'): tmp = url
for attempt in range(0 if url.startswith('/') else 5):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=1800) as r, open(tmp, "wb") as f:
            while (b := r.read(1 << 22)): f.write(b)
        break
    except Exception as e:
        print("retry", attempt, e); time.sleep(20 * (attempt + 1))
else:
    if not url.startswith('/'): sys.exit("download failed")

def strip_ns(root):
    for el in root.iter():
        if "}" in el.tag: el.tag = el.tag.split("}", 1)[1]
    return root
def txt(node, path):
    if node is None: return None
    el = node.find(path)
    return el.text.strip() if el is not None and el.text else None
def amt(node, path):
    v = txt(node, path)
    try: return float(v) if v is not None else None
    except: return None
def yn(node, path):
    v = txt(node, path)
    if v is None: return None
    return 1 if v.lower() in ("1", "true", "x", "y", "yes") else 0

z = zipfile.ZipFile(tmp); n = kept = bad = 0
with gzip.open(outp, "wt", encoding="utf-8") as out:
    for m in z.infolist():
        if not m.filename.lower().endswith(".xml"): continue
        n += 1
        try:
            root = strip_ns(ET.fromstring(z.read(m)))
        except Exception:
            bad += 1; continue
        hdr = root.find("ReturnHeader"); data = root.find("ReturnData")
        if hdr is None or data is None: bad += 1; continue
        rtype = txt(hdr, "ReturnTypeCd") or ""
        ein = txt(hdr, "Filer/EIN")
        if not ein or rtype not in ("990", "990EZ"): continue
        d = {"ein": ein.zfill(9), "form": rtype, "tax_end": txt(hdr, "TaxPeriodEndDt"), "tax_yr": txt(hdr, "TaxYr"),
             "amended": 1 if root.find(".//AmendedReturnInd") is not None else 0,
             "filer_name": " ".join(x for x in (txt(hdr, "Filer/BusinessName/BusinessNameLine1Txt"), txt(hdr, "Filer/BusinessName/BusinessNameLine2Txt")) if x) or None, "obj": m.filename.rsplit("/", 1)[-1][:-4]}
        if rtype == "990":
            f = data.find("IRS990")
            if f is None: continue
            d.update({
                "website": txt(f, "WebsiteAddressTxt"),
                "mission": (txt(f, "ActivityOrMissionDesc") or txt(f, "MissionDesc") or "")[:600] or None,
                "formation_yr": txt(f, "FormationYr"),
                "revenue": amt(f, "CYTotalRevenueAmt"), "expenses": amt(f, "CYTotalExpensesAmt"),
                "contributions": amt(f, "CYContributionsGrantsAmt"), "prior_revenue": amt(f, "PYTotalRevenueAmt"), "prior_expenses": amt(f, "PYTotalExpensesAmt"),
                "func_total": amt(f, "TotalFunctionalExpensesGrp/TotalAmt"), "program_exp": amt(f, "TotalFunctionalExpensesGrp/ProgramServicesAmt"),
                "mgmt_exp": amt(f, "TotalFunctionalExpensesGrp/ManagementAndGeneralAmt"), "fundraising_exp": amt(f, "TotalFunctionalExpensesGrp/FundraisingAmt"),
                "assets_end": amt(f, "TotalAssetsEOYAmt"), "liab_end": amt(f, "TotalLiabilitiesEOYAmt"), "net_assets_end": amt(f, "NetAssetsOrFundBalancesEOYAmt"),
                "voting_members": amt(f, "VotingMembersGoverningBodyCnt"), "independent_members": amt(f, "VotingMembersIndependentCnt"),
                "employees": amt(f, "TotalEmployeeCnt"), "volunteers": amt(f, "TotalVolunteersCnt"),
                "coi_policy": yn(f, "ConflictOfInterestPolicyInd"), "whistleblower": yn(f, "WhistleblowerPolicyInd"),
                "doc_retention": yn(f, "DocumentRetentionPolicyInd"), "audited": yn(f, "FSAuditedInd"),
                "material_diversion": yn(f, "MaterialDiversionOrMisuseInd"), "family_business_rel": yn(f, "FamilyOrBusinessRlnInd"),
                "excess_benefit": yn(f, "EngagedInExcessBenefitTransInd"), "loan_to_officer": yn(f, "LoanOutstandingInd"),
                "minutes": yn(f, "MinutesOfGoverningBodyInd"), "form990_to_board": yn(f, "Form990ProvidedToGoverningBodyInd"),
            })
            comps = [amt(g, "ReportableCompFromOrgAmt") or 0 for g in f.findall("Form990PartVIISectionAGrp")]
            d["top_comp"] = max(comps) if comps else None
            progs = []
            for tag in ("ProgramServiceAccomplishmentGrp", "ProgSrvcAccomActy2Grp", "ProgSrvcAccomActy3Grp"):
                for g in f.findall(tag):
                    desc = txt(g, "Desc")
                    if desc: progs.append({"desc": desc[:500], "exp": amt(g, "ExpenseAmt")})
            if not progs:
                for g in f.iter():
                    if g.tag.startswith("ProgSrvcAccomActy") and g.find("Desc") is not None:
                        progs.append({"desc": (txt(g, "Desc") or "")[:500], "exp": amt(g, "ExpenseAmt")})
            d["programs"] = progs[:3] or None
        else:
            f = data.find("IRS990EZ")
            if f is None: continue
            d.update({
                "website": txt(f, "WebsiteAddressTxt"),
                "mission": (txt(f, "PrimaryExemptPurposeTxt") or "")[:600] or None,
                "revenue": amt(f, "TotalRevenueAmt"), "expenses": amt(f, "TotalExpensesAmt"),
                "contributions": amt(f, "ContributionsGiftsGrantsEtcAmt"), "program_exp": amt(f, "TotalProgramServiceExpensesAmt"),
                "assets_end": amt(f, "Form990TotalAssetsGrp/EOYAmt"), "liab_end": amt(f, "SumOfTotalLiabilitiesGrp/EOYAmt"),
                "net_assets_end": amt(f, "NetAssetsOrFundBalancesGrp/EOYAmt"),
            })
        out.write(json.dumps({k: v for k, v in d.items() if v is not None}, separators=(",", ":")) + "\n"); kept += 1
print(f"{url}: {n} xml files, kept {kept} 990/990-EZ returns, {bad} unreadable")
