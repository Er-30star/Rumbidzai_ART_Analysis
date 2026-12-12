#!/usr/bin/env python3
"""
Build SYNTHETIC reference summaries (one per patient) from the synthetic ART tables.

Each summary describes the patient as at their INDEX VISIT (their last recorded visit) and
uses only information recorded on or before that date. Summaries are already de-identified:
no names, ID numbers, phone numbers, addresses or calendar dates. Times are given relative
to the index visit, so they stay valid after per-patient date shifting.

Three writing styles (A, B, C) are used so that the summaries are not one fixed template.

Usage: python3 generate_summaries.py DATA_DIR
"""
import re
import sys
import random
from datetime import datetime, date

import difflib

import pandas as pd

BARRIERS = ["forgets doses when working night shift", "travelled and pills ran out",
            "not disclosed to partner so hides pills and skips evening dose",
            "side effects (nausea) in first weeks", "alcohol on weekends", "no food at home some days",
            "pill burden / tired of taking meds", "relies on church prayers, stopped pills for a month",
            "stays with relatives who do not know status", "school boarding - no privacy to take pills",
            "works away from home", "caregiver changed (moved from mother to gogo)", "lost job, stressed"]

D = sys.argv[1] if len(sys.argv) > 1 else "."
R = random.Random(777)

P = pd.read_csv(f"{D}/SYNTHETIC_patients.csv", dtype=str, keep_default_na=False)
V = pd.read_csv(f"{D}/SYNTHETIC_visits.csv", dtype=str, keep_default_na=False).drop_duplicates()
RG = pd.read_csv(f"{D}/SYNTHETIC_regimens.csv", dtype=str, keep_default_na=False)
L = pd.read_csv(f"{D}/SYNTHETIC_labs.csv", dtype=str, keep_default_na=False)
C = pd.read_csv(f"{D}/SYNTHETIC_clinical.csv", dtype=str, keep_default_na=False).drop_duplicates("visit_id")
N = pd.read_csv(f"{D}/SYNTHETIC_notes.csv", dtype=str, keep_default_na=False)

# ---------------------------------------------------------------- cleaning helpers
def pdate(s):
    if not s:
        return None
    for f in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(s, f).date()
        except ValueError:
            pass
    return None

REG_CANON = {
    "TLD": "TDF/3TC/DTG", "TDF+3TC+DTG": "TDF/3TC/DTG", "tdf/3tc/dtg": "TDF/3TC/DTG", "TLD 1 OD": "TDF/3TC/DTG",
    "TLE": "TDF/3TC/EFV", "TDF+3TC+EFV": "TDF/3TC/EFV",
    "AZT/3TC + ATV/r": "AZT/3TC/ATV/r", "ZDV/3TC/ATVr": "AZT/3TC/ATV/r",
    "AZT/3TC/LPVr": "AZT/3TC/LPV/r", "pALD": "ABC/3TC/DTG", "ABC/3TC + DTG": "ABC/3TC/DTG",
    "ABC/3TC/LPVr": "ABC/3TC/LPV/r", "Triomune": "d4T/3TC/NVP",
    "TLD + extra DTG 50 (on RIF)": "TDF/3TC/DTG + DTG 50mg",
}
LINE = {"AZT/3TC/ATV/r": "second-line", "AZT/3TC/LPV/r": "second-line", "DRV/r + DTG + AZT/3TC": "third-line"}

def canon(r):
    return REG_CANON.get(r.strip(), r.strip())

def vl_num(s):
    s = s.strip().lower()
    if not s:
        return None
    if any(t in s for t in ("<", "ldl", "tnd", "target")):
        return 0
    digits = re.sub(r"[^0-9]", "", s.replace("cp/ml", ""))
    return int(digits) if digits else None

def vl_txt(v):
    return "suppressed (<50 copies/mL)" if v < 50 else f"{v:,} copies/mL"

def ago(d0, d1):
    days = (d1 - d0).days
    if days < 21:
        return "at this visit" if days <= 3 else f"{max(1, days // 7)} weeks earlier"
    m = round(days / 30.4)
    if m < 24:
        return f"{m} month{'s' if m != 1 else ''} earlier"
    return f"{m // 12} years earlier"

def age_band(a):
    for lo, hi, lab in [(0, 4, "0-4"), (5, 14, "5-14"), (15, 24, "15-24"), (25, 49, "25-49"), (50, 200, "50+")]:
        if lo <= a <= hi:
            return lab

def has(text, pat):
    return re.search(pat, text, re.I) is not None

# ---------------------------------------------------------------- split (stratified)
split = {}
for stage, grp in P.groupby("care_stage"):
    ids = sorted(grp.patient_id)
    R.shuffle(ids)
    nv = round(len(ids) * 0.15)
    for k, pid in enumerate(ids):
        split[pid] = "validation" if k < nv else "test" if k < 2 * nv else "train"

V["d"] = V.visit_date.map(pdate)
L["sd"] = L.sample_date.map(pdate)
L["rd"] = L.result_date.map(pdate)
RG["sd"] = RG.start_date.map(pdate)
N = N.merge(V[["visit_id", "d"]], on="visit_id", how="left")

rows = []
for p in P.itertuples():
    pid = p.patient_id
    pv = V[V.patient_id == pid].sort_values("d")
    idx = pv.iloc[-1]
    idate = idx.d
    dob = pdate(p.date_of_birth)
    age = idate.year - dob.year - ((idate.month, idate.day) < (dob.month, dob.day))
    sex = "female" if p.sex.strip().upper().startswith("F") else "male"
    art_start = pdate(p.art_start_date)
    yrs_art = (idate - art_start).days / 365.25
    child = age < 15
    adol = 10 <= age <= 19

    notes = N[(N.patient_id == pid) & (N.d <= idate)].sort_values("d")
    alltext = " \n ".join(notes.note_text)
    lastnotes = " ".join(notes[notes.d == idate].note_text)
    clin = C[C.patient_id == pid].merge(pv[["visit_id", "d"]], on="visit_id").sort_values("d")
    clin = clin[clin.d <= idate]
    lc = clin.iloc[-1] if len(clin) else None

    facts = {}
    # ---------------- regimen
    rg = RG[(RG.patient_id == pid) & (RG.sd <= idate)].sort_values("sd")
    cur = canon(rg.iloc[-1].regimen) if len(rg) else "unknown regimen"
    line = LINE.get(cur, "first-line")
    prev = [canon(x) for x in rg.regimen.iloc[:-1]]
    last_switch = None
    if len(rg) > 1:
        last_switch = (rg.iloc[-1].sd, rg.iloc[-1].reason_for_change, canon(rg.iloc[-2].regimen))
    facts["regimen"] = cur
    # ---------------- viral load
    vl = L[(L.patient_id == pid) & (L.test == "Viral load")].copy()
    vl_res = vl[(vl.rd.notna()) & (vl.rd <= idate) & (vl.result != "")].sort_values("sd")
    vl_res = vl_res.assign(v=vl_res.result.map(vl_num)).dropna(subset=["v"])
    vl_pending = vl[(vl.sd.notna()) & (vl.sd <= idate) & ((vl.rd.isna()) | (vl.rd > idate))]
    latest = vl_res.iloc[-1] if len(vl_res) else None
    if latest is not None:
        lv = int(latest.v)
        facts["viral_load"] = "suppressed" if lv < 1000 and lv < 50 else ("low-level viraemia" if lv < 1000 else f"unsuppressed {lv}")
    else:
        facts["viral_load"] = "no result"
    # ---------------- CD4 / WHO
    cd4 = L[(L.patient_id == pid) & (L.test == "CD4") & (L.result != "") & (L.sd <= idate)]
    who = next((w for w in reversed(clin.who_stage.tolist()) if w), "") if len(clin) else ""
    # ---------------- TB
    tb = ""
    tbs = clin.tb_screen.tolist() if len(clin) else []
    if has(alltext, r"TB Rx completed"):
        tb = "completed TB treatment during the period"
    elif tbs and tbs[-1] == "On TB treatment" or has(lastnotes, r"On TB Rx|RHZE|TB Rx month"):
        tb = "currently on TB treatment (RHZE)"
    elif tbs and tbs[-1] == "Presumptive TB":
        tb = "presumptive TB, GeneXpert sent"
    tpt = next((t for t in reversed(clin.tpt_status.tolist()) if t), "") if len(clin) else ""
    ctx = lc.cotrimoxazole if lc is not None else ""
    if tb:
        facts["tb"] = tb
    # ---------------- adherence / retention
    recent = pv[(pv.d > pd.Timestamp(idate).date().replace(year=idate.year - 1))]
    n_late = (recent.appointment_status == "Late").sum()
    n_iit = (recent.appointment_status == "Returned after IIT").sum()
    eac = int((pv[pv.d <= idate].visit_type == "EAC session").sum())
    barriers = re.findall(r"Barriers identified: ([^.]+)\.", alltext)
    dsd = idx.dsd_model
    mmd = idx.months_dispensed
    # ---------------- psychosocial
    mh = has(alltext, r"PHQ-9|Friendship Bench|low mood|depression|tearful") or \
        (len(clin) and clin.other_conditions.str.contains("Depression").any())
    alc = has(alltext, r"alcohol|kachasu|AUDIT")
    food = has(alltext, r"food insecure|no food|struggling with food|nutrition support")
    notdisc = has(alltext, r"not yet disclosed|afraid to tell|has not disclosed|not ready")
    disc_now = has(alltext, r"disclosed to partner since|partner supportive")
    stigma = has(alltext, r"stigma|will find out|hides pills|hide.*pills")
    mobile = has(alltext, r"cross-border|travels often")
    sup = re.search(r"\(([a-z]+)\)$", p.treatment_supporter)
    sup_rel = sup.group(1) if sup else ""
    # ---------------- pregnancy
    preg = ""
    if lc is not None and lc.pregnancy_status == "Pregnant":
        ga = lc.gestational_age_weeks
        preg = f"currently pregnant ({ga} weeks)" if ga else "currently pregnant"
    elif lc is not None and lc.pregnancy_status == "Breastfeeding" or (sex == "female" and has(alltext, r"Delivered (SVD|C/S)")):
        m = re.findall(r"Delivered (SVD|C/S)", alltext)
        pcr = "infant DNA PCR negative at 6 weeks" if has(alltext, r"DNA PCR 6 wks negative") else \
            "infant DNA PCR pending" if has(alltext, r"DNA PCR done, result pending") else "infant on prophylaxis"
        preg = f"postnatal and breastfeeding ({'caesarean' if m and m[-1] == 'C/S' else 'vaginal'} delivery), {pcr}" if m else "breastfeeding"
    if preg:
        facts["pregnancy"] = preg
    # ---------------- comorbidity / allergy
    conds = sorted({c.strip() for s in clin.other_conditions for c in s.split(";") if c.strip() and c.strip() != "Depression"}) if len(clin) else []
    allergy = next((a for a in clin.allergies if a and a != "NKDA"), "") if len(clin) else ""
    if not allergy:
        m = re.search(r"Allergy: ([^.]+)\.", alltext)
        allergy = m.group(1) if m else ""
    side = []
    if has(alltext, r"insomnia"):
        side.append("insomnia on DTG")
    if has(alltext, r"vivid dreams"):
        side.append("vivid dreams on EFV")
    if has(alltext, r"gynaecomastia"):
        side.append("gynaecomastia")
    # ---------------- status / pending actions
    pend = []
    switched_after_vl = last_switch and last_switch[0] and latest is not None and last_switch[0] >= latest.sd
    confirmed = has(alltext, r"Confirmed treatment failure")
    if confirmed and not (last_switch and last_switch[0] and last_switch[0] > max(notes[notes.note_text.str.contains("Confirmed treatment failure")].d)):
        if has(alltext, r"Failing 2nd line|On 2nd line\. For HIVDR"):
            pend.append("drug-resistance test and review for third-line ART")
        else:
            pend.append("switch to second-line ART")
    hivdr = L[(L.patient_id == pid) & (L.test == "HIV drug resistance test") & (L.sd <= idate)]
    if len(hivdr) and ((hivdr.rd.isna()) | (hivdr.rd > idate)).any():
        pend.append("drug-resistance test result outstanding")
    if has(lastnotes, r"stock-out of ATV/r"):
        pend.append("switch delayed by ATV/r stock-out")
    if len(vl_pending):
        pend.append("viral load result pending")
    if has(lastnotes, r"Due for VL"):
        pend.append("viral load due")
    if has(lastnotes, r"Creat result pending"):
        pend.append("creatinine result pending")
    if latest is not None and 50 <= latest.v < 1000 and not switched_after_vl:
        pend.append("repeat viral load in 3 months" if (idate - latest.rd).days < 120 else "repeat viral load overdue")
    if switched_after_vl and not len(vl_pending):
        pend.append("viral load due 3 months after regimen change" if (idate - last_switch[0]).days < 120
                    else "post-switch viral load overdue")
    elif latest is not None and latest.v >= 1000 and not confirmed and eac < 3:
        pend.append("enhanced adherence counselling and repeat viral load")
    pend = list(dict.fromkeys(pend))
    outcome = p.outcome
    if pend:
        facts["pending"] = "; ".join(pend)
    if eac or n_iit or n_late:
        facts["adherence"] = f"EAC={eac}; late={n_late}; IIT={n_iit}"
    if mh:
        facts["mental_health"] = "yes"
    if alc:
        facts["alcohol"] = "yes"
    soc = [k for k, f in [("non-disclosure", notdisc and not disc_now), ("stigma", stigma),
                          ("food insecurity", food), ("mobility", mobile)] if f]
    if soc:
        facts["social"] = ", ".join(soc)
    if allergy:
        facts["allergy"] = allergy

    # ================================================================ write summary
    style = R.choice("ABC")
    S = []  # list of sentences

    # --- 1. who
    if child:
        who_s = f"{'Girl' if sex == 'female' else 'Boy'} aged {age_band(age)} years"
        if sup_rel:
            who_s += f", cared for by {'grandmother' if sup_rel == 'gogo' else sup_rel}"
    else:
        who_s = f"{'Woman' if sex == 'female' else 'Man'} aged {age_band(age)}" if style != "B" else \
            f"{age_band(age)} {sex}"
    if yrs_art < 1:
        art_s = f"started ART {max(1, round(yrs_art * 12))} month{'s' if yrs_art * 12 >= 1.5 else ''} before this visit"
    else:
        art_s = f"on ART for {int(yrs_art)} year{'s' if int(yrs_art) != 1 else ''}"
    stage_txt = {"initiation": "recently initiated", "stable follow-up": "in stable follow-up",
                 "regimen switch": "with a recent regimen change", "treatment failure": "with treatment failure"}[p.care_stage]
    if style == "B":
        S.append(f"Patient: {who_s}, {art_s}" + (f", WHO stage {who}" if who else "") + ".")
    else:
        S.append(f"{who_s}, {art_s}" + (f" (WHO stage {who})" if who and R.random() < 0.6 else "") + f", {stage_txt}.")

    # --- 2. regimen
    reg_s = f"Current regimen {cur} ({line})"
    if last_switch and last_switch[0] and (idate - last_switch[0]).days < 730:
        why = (last_switch[1][0].lower() + last_switch[1][1:]) if last_switch[1] else "reason not recorded"
        reg_s += f", changed from {last_switch[2]} {ago(last_switch[0], idate)} ({why})"
    elif prev and R.random() < 0.5:
        reg_s += f"; previously on {', '.join(dict.fromkeys(prev))}"
    if "DTG 50mg" in cur:
        reg_s += ", with DTG twice daily while on rifampicin"
    S.append(("Regimen: " + reg_s[len("Current regimen "):] if style == "B" else reg_s) + ".")

    # --- 3. viral load
    if latest is not None:
        lv = int(latest.v)
        s = f"Latest viral load {vl_txt(lv)}" + (" (low-level viraemia)" if 50 <= lv < 1000 else "") + f", {ago(latest.sd, idate)}"
        if len(vl_res) > 1:
            pv_ = int(vl_res.iloc[-2].v)
            if (pv_ >= 1000) != (lv >= 1000) or (pv_ >= 1000 and lv >= 1000):
                s += f"; previous {vl_txt(pv_)}"
        if lv >= 1000 and confirmed:
            s += ". Treatment failure confirmed after enhanced adherence counselling"
        S.append(("VL: " + s[len("Latest viral load "):] if style == "B" else s) + ".")
    else:
        S.append("No viral load result recorded in this period." if style != "B" else "VL: none recorded in this period.")
    if len(cd4) and (p.care_stage == "initiation" or R.random() < 0.3):
        S.append(f"Baseline CD4 {cd4.iloc[0].result} cells/uL.")

    # --- 4. TB / prophylaxis
    tbp = []
    if tb:
        tbp.append(tb)
    if tpt and not tb and (p.care_stage == "initiation" or R.random() < 0.4):
        tbp.append({"Completed": "TPT completed", "On 3HP": "on 3HP preventive therapy",
                    "Started 3HP": "3HP preventive therapy started"}.get(tpt, tpt))
    if ctx == "Yes":
        tbp.append("on cotrimoxazole")
    elif ctx == "No (allergy)":
        tbp.append("no cotrimoxazole due to sulfa allergy")
    if tbp:
        t = "; ".join(tbp)
        S.append(("TB/prophylaxis: " + t if style == "B" else t[0].upper() + t[1:]) + ".")

    # --- 5. pregnancy
    if preg:
        S.append(("Pregnancy: " + preg if style == "B" else preg[0].upper() + preg[1:]) + ".")

    # --- 6. adherence / retention
    adh = []
    if eac:
        adh.append(f"{min(eac, 3)} EAC session{'s' if eac > 1 else ''} completed" if eac >= 3 else f"{eac} EAC session{'s' if eac > 1 else ''} so far")
    if barriers:
        b0 = barriers[-1].split(";")[0].strip()
        b0 = (difflib.get_close_matches(b0, BARRIERS, n=1, cutoff=0.6) or [b0])[0]  # undo note typos
        adh.append("barriers: " + b0)
    if n_iit:
        adh.append(f"{n_iit} treatment interruption{'s' if n_iit > 1 else ''} (>28 days late) in the past year")
    elif n_late >= 2:
        adh.append(f"late for {n_late} appointments in the past year")
    elif not eac and p.care_stage == "stable follow-up":
        adh.append("attends on time")
    if dsd and dsd != "Standard care" and not child:
        adh.append(f"in {dsd} with {mmd}-month refills" if mmd else f"in {dsd}")
    if adh:
        a = "; ".join(adh)
        S.append(("Adherence: " + a if style == "B" else a[0].upper() + a[1:]) + ".")

    # --- 7. psychosocial
    ps = []
    if mh:
        ps.append("depression screened positive, referred to Friendship Bench" if has(alltext, "PHQ-9|Friendship") else "low mood noted")
    if alc:
        ps.append("alcohol use affecting adherence" if has(alltext, "affecting adherence|hazardous") else "alcohol use")
    if notdisc and not disc_now:
        ps.append("has not disclosed status to partner/family")
    elif disc_now:
        ps.append("has now disclosed to partner")
    if stigma:
        ps.append("reports stigma concerns")
    if food:
        ps.append("food insecurity")
    if mobile:
        ps.append("frequent cross-border travel")
    if child and has(alltext, r"refuses meds"):
        ps.append("caregiver reports medicine refusal")
    if child and age >= 6:
        m = re.findall(r"Disclosure: (partial|not yet done)|(full disclosure)", alltext)
        if m:
            last = m[-1]
            ps.append("disclosure " + ("partial" if last[0] == "partial" else "not yet done" if last[0] else "complete"))
    if adol and has(alltext, r"Zvandiri|Teen club|CATS"):
        ps.append("in adolescent support group")
    if ps:
        x = "; ".join(ps)
        S.append(("Psychosocial: " + x if style == "B" else x[0].upper() + x[1:]) + ".")

    # --- 8. comorbidity / allergy / side effects
    co = []
    if conds:
        co.append(" and ".join(c.lower() for c in conds))
    if side:
        co.append(", ".join(side))
    if allergy:
        co.append(f"allergy: {allergy}")
    if co:
        x = "; ".join(co)
        S.append(("Other: " + x if style == "B" else x[0].upper() + x[1:]) + ".")

    # --- 9. outcome / pending
    if outcome != "Active":
        pend_outcome = ({"Lost to follow-up": "Did not return after this visit and is now lost to follow-up.",
                  "Transferred out": "Transferred out after this visit.",
                  "Died": "Died after this visit."}[outcome])
    else:
        pend_outcome = None
    if pend:
        x = "; ".join(pend)
        S.append(("Pending: " + x if style == "B" else ("Outstanding: " if style == "A" else "Next steps: ") + x) + ".")
    elif p.care_stage == "stable follow-up" and outcome == "Active" and style != "B" and R.random() < 0.5:
        S.append("No outstanding issues.")

    # style C: merge some short sentences into flowing text
    if style == "C" and len(S) > 3:
        head, mid, tail = S[:3], S[3:-1], S[-1:]
        R.shuffle(mid)
        S = head + mid + tail
    # outcome after the index visit is future information: not included in the summary
    sep = "\n" if style == "B" else " "
    text = sep.join(S)
    text = re.sub(r"\.\.", ".", text)

    rows.append(dict(summary_id=f"S{len(rows) + 1:04d}", patient_id=pid, index_visit_id=idx.visit_id,
                     index_visit_date=idx.visit_date, care_stage=p.care_stage, split=split[pid],
                     summary_text=text, writer_style=style, word_count=len(text.split()),
                     key_facts=" | ".join(f"{k}: {v}" for k, v in facts.items())))

out = pd.DataFrame(rows)
out.to_csv(f"{D}/SYNTHETIC_summaries.csv", index=False)
print(out.split.value_counts().to_dict(), out.writer_style.value_counts().to_dict())
print(out.word_count.describe().round(1).to_dict())
