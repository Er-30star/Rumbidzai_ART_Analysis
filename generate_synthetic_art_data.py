#!/usr/bin/env python3
"""
Generate a SYNTHETIC HIV/ART clinic dataset modelled on Impilo-style records
from four Chitungwiza City Health clinics.

EVERYTHING IN THE OUTPUT IS MADE UP. No real patient, clinician, ID number or
phone number is used. Identifiers are deliberately planted (in structured
fields and inside free-text notes) so that a de-identification pipeline can be
run and its precision / recall measured against SYNTHETIC_identifier_key.csv.

Usage:  python3 generate_synthetic_art_data.py OUTPUT_DIR
"""
import csv
import os
import random
import sys
from datetime import date, timedelta

SEED = 20261212
R = random.Random(SEED)
OUT = sys.argv[1] if len(sys.argv) > 1 else "synthetic_art_data"
N_PATIENTS = 500
WIN_START = date(2023, 1, 1)   # extract window start
WIN_END = date(2026, 6, 30)    # extract window end (extract date)

# --------------------------------------------------------------------------
# Reference lists
# --------------------------------------------------------------------------
FACILITIES = {  # name: (code, share of patients, suburbs served)
    "St Mary's": ("SMY", 0.30, ["St Mary's", "Makoni", "Zengeza 1"]),
    "Zengeza": ("ZGZ", 0.28, ["Zengeza 2", "Zengeza 3", "Zengeza 4", "Zengeza 5"]),
    "Seke North": ("SKN", 0.22, ["Unit E", "Unit F", "Unit G", "Unit H", "Unit J",
                                 "Unit K", "Unit L", "Unit M", "Unit N"]),
    "Seke South": ("SKS", 0.20, ["Unit A", "Unit B", "Unit C", "Unit D", "Unit O",
                                 "Unit P", "Manyame Park", "Nyatsime"]),
}
FIRST_F = ["Tsitsi", "Rutendo", "Chipo", "Nyasha", "Fadzai", "Ruvimbo", "Vimbai", "Tendai",
           "Tariro", "Chiedza", "Kudzai", "Memory", "Precious", "Loveness", "Blessing",
           "Grace", "Patience", "Sharon", "Nokuthula", "Thandiwe", "Shamiso", "Ropafadzo",
           "Tatenda", "Netsai", "Mercy", "Faith", "Shingai", "Farirai", "Yeukai", "Anesu",
           "Tinotenda", "Primrose", "Spiwe", "Agnes", "Beauty", "Constance", "Gladys",
           "Sekai", "Matipa", "Ruth", "Eunice", "Sithembiso", "Chenai", "Rudo"]
FIRST_M = ["Tinashe", "Malcom", "Tendai", "Farai", "Tafadzwa", "Takudzwa", "Munyaradzi",
           "Simbarashe", "Tapiwa", "Tatenda", "Kudakwashe", "Tonderai", "Brian", "Gift",
           "Blessing", "Learnmore", "Givemore", "Takunda", "Panashe", "Tawanda", "Godfrey",
           "Edmore", "Lovemore", "Trust", "Prosper", "Admire", "Clever", "Nigel", "Itai",
           "Tichaona", "Sipho", "Themba", "Kuda", "Fungai", "Obert", "Lameck", "Shepherd",
           "Peter", "Joseph", "Collen", "Wellington", "Douglas"]
SURNAMES = ["Makanda", "Banda", "Moyo", "Ncube", "Sibanda", "Dube", "Ndlovu", "Mhlanga",
            "Nyathi", "Gumbo", "Zhou", "Shumba", "Mapfumo", "Chikwanha", "Mutasa", "Chiweshe",
            "Phiri", "Tembo", "Mazarura", "Chimombe", "Marufu", "Mukwena", "Kanengoni",
            "Chirwa", "Mlambo", "Mpofu", "Matanda", "Muchengeti", "Nyamayaro", "Mushonga",
            "Chigumba", "Mandaza", "Hove", "Gwaze", "Mutambara", "Chakanetsa", "Sithole",
            "Musona", "Kamba", "Machingura", "Chinembiri", "Mangena", "Mwale", "Zulu",
            "Gondo", "Jera", "Masuku", "Dzvairo", "Rusike", "Chari", "Bhebhe", "Murambiwa",
            "Kativhu", "Nyakudya", "Chabata", "Mudzingwa"]
RURAL_HOMES = ["Murehwa", "Mutoko", "Hwedza", "Buhera", "Chivhu", "Gutu", "Mhondoro",
               "Domboshava", "Marondera", "Mudzi", "Masvingo", "Mt Darwin"]
TRAVEL = ["South Africa", "Mozambique", "Botswana", "Beitbridge", "Harare CBD", "Mutare"]
SCHOOLS = ["Seke {n} Primary", "Zengeza {n} High", "Chitungwiza {n} Primary",
           "St Mary's {n} Primary", "Seke {n} High"]

# --------------------------------------------------------------------------
# Small helpers
# --------------------------------------------------------------------------
def rdate(a, b):
    if b <= a:
        return a
    return a + timedelta(days=R.randint(0, (b - a).days))

def wchoice(pairs):
    items, weights = zip(*pairs)
    return R.choices(items, weights=weights, k=1)[0]

def age_on(dob, d):
    return d.year - dob.year - ((d.month, d.day) < (dob.month, dob.day))

def fmt_date(d, messy=0.0):
    """ISO date, occasionally dd/mm/yyyy (mixed formats in an extract)."""
    if d is None:
        return ""
    if R.random() < messy:
        return d.strftime("%d/%m/%Y")
    return d.isoformat()

def note_date(d):
    return R.choice([d.strftime("%d/%m/%y"), d.strftime("%d/%m/%Y"),
                     d.strftime("%d %b %y"), d.strftime("%-d/%-m")])

def phone():
    return "0" + R.choice("29") + "".join(R.choice("0123456789") for _ in range(7))

def messy_phone(p):
    r = R.random()
    if r < 0.06:
        return p[:3] + " " + p[3:6] + " " + p[6:]
    if r < 0.10:
        return "+263 " + p[1:]
    if r < 0.13:
        return p[1:]
    return p

def national_id():
    mid = "".join(R.choice("0123456789") for _ in range(R.choice([6, 7, 7, 7])))
    return f"{R.randint(1, 86):02d}-{mid}-{R.choice('ABCDEFGHJKLMNPQRSTVWXYZ')}{R.randint(10, 99)}"

def messy_id(i):
    r = R.random()
    if r < 0.05:
        return i.replace("-", "")
    if r < 0.08:
        return i.replace("-", " ")
    if r < 0.10:
        return i.lower()
    return i

def typo(text):
    """Introduce 1-2 keyboard typos in a plain-text fragment."""
    words = text.split(" ")
    cand = [k for k, w in enumerate(words) if len(w) > 4 and w.isalpha()]
    if not cand:
        return text
    for k in R.sample(cand, min(len(cand), R.choice([1, 1, 2]))):
        w = words[k]
        j = R.randint(1, len(w) - 2)
        op = R.random()
        if op < 0.4:
            w = w[:j] + w[j + 1] + w[j] + w[j + 2:]
        elif op < 0.7:
            w = w[:j] + w[j + 1:]
        else:
            w = w[:j] + w[j] + w[j:]
        words[k] = w
    return " ".join(words)

# --------------------------------------------------------------------------
# Regimens
# --------------------------------------------------------------------------
REG_VARIANTS = {
    "TDF/3TC/DTG": [("TDF/3TC/DTG", 60), ("TLD", 25), ("TDF+3TC+DTG", 8), ("tdf/3tc/dtg", 4), ("TLD 1 OD", 3)],
    "TDF/3TC/EFV": [("TDF/3TC/EFV", 70), ("TLE", 20), ("TDF+3TC+EFV", 10)],
    "AZT/3TC/ATV/r": [("AZT/3TC/ATV/r", 70), ("AZT/3TC + ATV/r", 20), ("ZDV/3TC/ATVr", 10)],
    "AZT/3TC/LPV/r": [("AZT/3TC/LPV/r", 80), ("AZT/3TC/LPVr", 20)],
    "ABC/3TC/DTG": [("ABC/3TC/DTG", 60), ("pALD", 25), ("ABC/3TC + DTG", 15)],
    "ABC/3TC/LPV/r": [("ABC/3TC/LPV/r", 75), ("ABC/3TC/LPVr", 25)],
    "AZT/3TC/NVP": [("AZT/3TC/NVP", 100)],
    "d4T/3TC/NVP": [("d4T/3TC/NVP", 70), ("Triomune", 30)],
    "TDF/3TC/DTG + DTG 50mg": [("TDF/3TC/DTG + DTG 50mg", 60), ("TLD + extra DTG 50 (on RIF)", 40)],
    "DRV/r + DTG + AZT/3TC": [("DRV/r + DTG + AZT/3TC", 100)],
}
LINE = {"TDF/3TC/DTG": "1st", "TDF/3TC/EFV": "1st", "AZT/3TC/NVP": "1st", "d4T/3TC/NVP": "1st",
        "ABC/3TC/DTG": "1st", "ABC/3TC/LPV/r": "1st", "TDF/3TC/DTG + DTG 50mg": "1st",
        "AZT/3TC/ATV/r": "2nd", "AZT/3TC/LPV/r": "2nd", "DRV/r + DTG + AZT/3TC": "3rd"}

def reg_str(canon):
    return wchoice(REG_VARIANTS[canon])

def vl_str(v):
    if v < 50:
        return wchoice([("<50", 40), ("LDL", 25), ("TND", 12), ("Target Not Detected", 8),
                        ("<20", 8), ("< 50 copies/ml", 7)])
    s = str(int(v))
    r = R.random()
    if r < 0.15 and v >= 1000:
        return f"{int(v):,}"
    if r < 0.22:
        return s + " cp/ml"
    return s

def rand_high_vl():
    return int(10 ** R.uniform(3.05, 5.6))

# --------------------------------------------------------------------------
# Note builder: tracks planted identifiers with character offsets
# --------------------------------------------------------------------------
class Note:
    def __init__(self, typo_rate):
        self.segs = []
        self.typo_rate = typo_rate

    def t(self, text):
        if text:
            if R.random() < self.typo_rate:
                text = typo(text)
            self.segs.append((text, None))
        return self

    def i(self, kind, value):
        self.segs.append((value, kind))
        return self

    def build(self):
        out, spans, pos = [], [], 0
        for text, kind in self.segs:
            if kind:
                spans.append((kind, text, pos, pos + len(text)))
            out.append(text)
            pos += len(text)
        full = "".join(out)
        stripped = full.lstrip()
        shift = len(full) - len(stripped)
        spans = [(k, v, a - shift, b - shift) for k, v, a, b in spans]
        return stripped.rstrip(), spans

    def empty(self):
        return not self.segs

# --------------------------------------------------------------------------
# Patients
# --------------------------------------------------------------------------
STAGES = ["initiation"] * 100 + ["stable follow-up"] * 150 + ["regimen switch"] * 125 + \
         ["treatment failure"] * 125
R.shuffle(STAGES)

AGE_W = {  # (group, weight) per care stage
    "initiation": [("infant", 3), ("child", 4), ("adol", 7), ("ya", 14), ("adult", 60), ("older", 12)],
    "stable follow-up": [("child", 4), ("adol", 4), ("ya", 4), ("adult", 58), ("older", 30)],
    "regimen switch": [("child", 10), ("adol", 6), ("ya", 5), ("adult", 55), ("older", 24)],
    "treatment failure": [("child", 8), ("adol", 12), ("ya", 8), ("adult", 56), ("older", 16)],
}
AGE_RANGE = {"infant": (0, 1), "child": (2, 14), "adol": (15, 19), "ya": (20, 24),
             "adult": (25, 49), "older": (50, 74)}

used_names, used_ids = set(), set()
staff = {}
for fac in FACILITIES:
    titles = ["Sr", "Sr", "Sr", "Dr", "Mr", "Mrs", "Sr", "Ms"]
    roles = ["nurse", "nurse", "nurse", "doctor", "counsellor", "counsellor", "nurse", "counsellor"]
    staff[fac] = []
    for t_, role in zip(titles, roles):
        nm = f"{t_} {R.choice('ABCDEFGHKLMNPRSTW')}. {R.choice(SURNAMES)}"
        staff[fac].append((nm, role))

def new_name(sex):
    while True:
        fn = R.choice(FIRST_F if sex == "F" else FIRST_M)
        sn = R.choice(SURNAMES)
        if (fn, sn) not in used_names or R.random() < 0.05:
            used_names.add((fn, sn))
            return fn, sn

def address(fac):
    sub = R.choice(FACILITIES[fac][2]) if R.random() < 0.88 else \
        R.choice([s for f in FACILITIES for s in FACILITIES[f][2]])
    n = R.randint(1, 9999)
    form = R.random()
    if sub.startswith("Unit"):
        a = f"No. {n} {sub}, Seke" if form < 0.6 else f"{n} {sub} Seke"
    elif sub in ("Nyatsime", "Manyame Park"):
        a = f"Stand {n} {sub}"
    else:
        a = f"{n} {sub}" if form < 0.7 else f"House {n}, {sub}, Chitungwiza"
    if R.random() < 0.06:
        a = "Lodger at " + a
    return a, sub

patients = []
art_seq = {f: R.randint(200, 900) for f in FACILITIES}
for idx in range(N_PATIENTS):
    pid = f"P{idx + 1:04d}"
    stage = STAGES[idx]
    fac = wchoice([(f, v[1]) for f, v in FACILITIES.items()])
    grp = wchoice(AGE_W[stage])
    lo, hi = AGE_RANGE[grp]
    if grp in ("infant", "child"):
        sex = R.choice("FM")
    elif grp == "adol":
        sex = "F" if R.random() < 0.60 else "M"
    elif grp == "older":
        sex = "F" if R.random() < 0.58 else "M"
    else:
        sex = "F" if R.random() < 0.65 else "M"
    p = dict(pid=pid, stage=stage, fac=fac, grp=grp, sex=sex)
    p["first"], p["surname"] = new_name(sex)
    age_end = R.randint(lo, hi)
    p["dob"] = WIN_END - timedelta(days=365 * age_end + R.randint(0, 364))
    p["dob_default"] = grp in ("adult", "older") and R.random() < 0.08  # recorded as 01/01
    patients.append(p)

# --------------------------------------------------------------------------
# Visit simulation
# --------------------------------------------------------------------------
visits, notes, labs, clinical, regimens, key_rows = [], [], [], [], [], []
vid = nid = lid = rid = 0

def add_reg(p, canon, start, end, reason, recorded=True):
    global rid
    rid += 1
    regimens.append(dict(regimen_id=f"R{rid:05d}", patient_id=p["pid"],
                         regimen=reg_str(canon),
                         line=LINE.get(canon, "") if R.random() > 0.07 else "",
                         start_date=fmt_date(start, 0.02),
                         end_date=fmt_date(end, 0.02) if end else "",
                         reason_for_change=reason))
    return canon

def add_lab(p, test, sample, result, unit, comment="", delay=(7, 40), lost=0.05):
    global lid
    lid += 1
    if R.random() < lost and test in ("Viral load", "CD4"):
        res_date, result, comment = None, "", R.choice(
            ["Sample rejected - haemolysed", "Result not returned from lab", "Sample lost in transit"])
    else:
        res_date = sample + timedelta(days=R.randint(*delay))
        if res_date > WIN_END:
            res_date, result, comment = None, "", "Pending"
    labs.append(dict(lab_id=f"L{lid:05d}", patient_id=p["pid"], test=test,
                     sample_date=fmt_date(sample, 0.02), result_date=fmt_date(res_date),
                     result=result, unit=unit if result else "", comment=comment))
    return result != ""

def weight_for(p, d):
    a = (d - p["dob"]).days / 365.25
    if a < 1:
        return round(3.2 + a * 6.5 + R.uniform(-0.4, 0.4), 1)
    if a < 10:
        return round(9 + a * 2.3 + R.uniform(-1.5, 1.5), 1)
    if a < 18:
        return round(28 + (a - 10) * 3.8 + R.uniform(-3, 3), 1)
    return round(p["base_wt"] + R.uniform(-1.5, 1.5), 1)

def height_for(p, d):
    a = (d - p["dob"]).days / 365.25
    if a < 1:
        return round(50 + a * 25, 0)
    return round(min(165, 75 + a * 6.2 + R.uniform(-4, 4)), 0)

def sign(nb, fac, role=None):
    opts = [s for s in staff[fac] if role is None or s[1] == role] or staff[fac]
    nm = R.choice(opts)[0]
    last = nb.segs[-1][0] if nb.segs else ""
    if last.endswith(" "):
        sep = R.choice(["- ", "-- ", "\n", ""])
    else:
        sep = R.choice([" - ", " -- ", "\n", " "]) if last.endswith(".") else R.choice([". ", " - ", "\n"])
    nb.t(sep).i("CLINICIAN_NAME", nm)

SHONA = ["pt says 'ndiri kunzwa zviri nani'.", "hapana side effects.",
         "says akanga aenda kumusha.", "'mapiritsi ndiri kunwa zvakanaka' per pt.",
         "ambuya vanomuyeuchidza kunwa mapiritsi."]

for p in patients:
    stage, fac = p["stage"], p["fac"]
    female_rep = p["sex"] == "F"
    p["base_wt"] = R.gauss(66 if female_rep else 63, 11)
    # ------------- number of visits and scheduled intervals -------------
    if stage == "initiation":
        n = R.randint(5, 10)
        base = [14, 14, 30, 60, 90, 90, 90, 90, 90]
    elif stage == "stable follow-up":
        n = wchoice([(3, 30), (4, 30), (5, 22), (6, 12), (7, 6)])
        base = [R.choice([90, 90, 180, 180, 60]) for _ in range(9)]
    elif stage == "regimen switch":
        n = R.randint(4, 9)
        base = [R.choice([30, 60, 90, 90]) for _ in range(9)]
    else:
        n = R.randint(5, 10)
        base = [R.choice([30, 30, 30, 60, 90]) for _ in range(9)]
    sched = base[:n - 1]
    late_p = 0.30 if stage == "treatment failure" else 0.20
    lateness = []
    for _ in sched:
        r = R.random()
        if r < 1 - late_p:
            lateness.append(R.randint(-4, 3))
        elif r < 1 - late_p * 0.35:
            lateness.append(R.randint(4, 27))
        else:
            lateness.append(R.randint(28, 120))
    span = sum(sched) + sum(lateness)
    # ------------- outcome -------------
    outcome = wchoice([("Active", 90), ("Lost to follow-up", 5), ("Transferred out", 3), ("Died", 1.2)])
    if stage == "treatment failure":
        outcome = wchoice([("Active", 86), ("Lost to follow-up", 8), ("Transferred out", 3), ("Died", 3)])
    end_gap = R.randint(0, 150) if outcome == "Active" else R.randint(120, 420)
    # ------------- ART start and window start -------------
    if stage == "initiation":
        latest = WIN_END - timedelta(days=span + end_gap)
        earliest = date(2024, 1, 1)
        if latest < earliest:
            latest = earliest
        p["art_start"] = rdate(earliest, latest)
        if p["grp"] == "infant":
            p["dob"] = p["art_start"] - timedelta(days=R.randint(42, 300))
        else:
            # keep stated age group at initiation
            pass
        first_visit = p["art_start"]
    else:
        last_target = WIN_END - timedelta(days=end_gap)
        if p["grp"] in ("child", "adol") or (p["grp"] == "ya" and R.random() < 0.3):
            lo_ = p["dob"] + timedelta(days=60)
            hi_ = min(WIN_START - timedelta(days=200), p["dob"] + timedelta(days=365 * 6))
            if hi_ <= lo_:
                hi_ = lo_ + timedelta(days=200)
            p["art_start"] = rdate(lo_, hi_)
        else:
            lo_ = max(date(2006, 1, 1), p["dob"] + timedelta(days=365 * 16))
            p["art_start"] = rdate(lo_, date(2022, 6, 30))
        earliest = max(WIN_START, p["art_start"] + timedelta(days=60))
        first_visit = last_target - timedelta(days=span)
        if first_visit < earliest:
            scale = max(0.15, (last_target - earliest).days / max(span, 1))
            sched = [max(14, int(s * scale)) for s in sched]
            lateness = [int(l * scale) for l in lateness]
            first_visit = earliest
    dates = [first_visit]
    sched_dates = [None]
    for s, l in zip(sched, lateness):
        sd = dates[-1] + timedelta(days=s)
        sched_dates.append(sd)
        dates.append(max(dates[-1] + timedelta(days=7), sd + timedelta(days=l)))
    keep = [k for k, d in enumerate(dates) if d <= WIN_END]
    if len(keep) < 3:
        # squeeze the schedule into the window
        step = max(14, (WIN_END - dates[0]).days // (len(dates)))
        dates = [dates[0] + timedelta(days=step * k) for k in range(len(dates))]
        sched_dates = [None] + dates[1:]
        lateness = [0] * len(lateness)
        keep = [k for k, d in enumerate(dates) if d <= WIN_END]
    dates = [dates[k] for k in keep]
    sched_dates = [sched_dates[k] for k in keep]
    n = len(dates)
    p["n_visits"] = n
    p["outcome"] = outcome
    if outcome != "Active" and dates[-1] > WIN_END - timedelta(days=100):
        p["outcome"] = outcome = "Active"

    # ------------- regimen history (pre-window and in-window) -------------
    is_child = (p["art_start"] - p["dob"]).days < 365 * 12
    sy = p["art_start"].year
    cur = None
    hist = []
    if stage == "initiation":
        if p["grp"] == "infant" or (dates[0] - p["dob"]).days < 365 * 10 and p["grp"] == "child":
            cur = "ABC/3TC/DTG"
        else:
            cur = "TDF/3TC/DTG"
        hist.append((cur, p["art_start"], None, ""))
    elif is_child and sy >= 2021:
        cur = "ABC/3TC/DTG"
        hist.append((cur, p["art_start"], None, ""))
    elif is_child:
        first = "AZT/3TC/NVP" if sy < 2014 else "ABC/3TC/LPV/r"
        t1 = date(R.randint(max(sy + 1, 2020), 2022), R.randint(1, 12), R.randint(1, 28))
        if t1 <= p["art_start"]:
            t1 = p["art_start"] + timedelta(days=400)
        hist.append((first, p["art_start"], t1, ""))
        if stage == "regimen switch" and R.random() < 0.5:
            cur = first  # switch happens in window
            hist[-1] = (first, p["art_start"], None, "")
        else:
            cur = "ABC/3TC/DTG"
            hist.append((cur, t1, None, R.choice(["Transition to DTG (pALD)", "Optimisation to DTG-based regimen"])))
    else:
        chain = []
        if sy < 2013:
            chain.append(R.choice(["d4T/3TC/NVP", "AZT/3TC/NVP"]))
            chain.append("TDF/3TC/EFV")
        elif sy < 2019:
            chain.append("TDF/3TC/EFV")
        chain.append("TDF/3TC/DTG")
        t = p["art_start"]
        for k, c in enumerate(chain):
            if k + 1 < len(chain):
                if chain[k + 1] == "TDF/3TC/EFV":
                    nxt = date(R.randint(max(sy, 2013), 2016), R.randint(1, 12), R.randint(1, 28))
                    why = R.choice(["d4T phase-out", "Toxicity: peripheral neuropathy", "Toxicity: lipodystrophy",
                                    "National guideline change"])
                else:
                    nxt = date(R.randint(max(sy, 2019), 2022), R.randint(1, 12), R.randint(1, 28))
                    why = R.choice(["Transition to DTG", "Optimisation to DTG-based regimen",
                                    "National guideline change"])
                if nxt <= t:
                    nxt = t + timedelta(days=R.randint(200, 700))
                hist.append((c, t, nxt, ""))
                t = nxt
                hist.append(("__reason__", why, None, None))
            else:
                hist.append((c, t, None, ""))
        # resolve reason placeholders
        fixed, why = [], ""
        for h in hist:
            if h[0] == "__reason__":
                why = h[1]
                continue
            fixed.append((h[0], h[1], h[2], why if fixed else ""))
            why = ""
        hist = fixed
        # some still on EFV at window start (late transition) -> switch candidates
        if stage == "regimen switch" and R.random() < 0.3 and len(hist) >= 2 and hist[-2][0] == "TDF/3TC/EFV":
            hist.pop()
            h = hist[-1]
            hist[-1] = (h[0], h[1], None, h[3])
        # some failure patients already on 2nd line
        if stage == "treatment failure" and R.random() < 0.2:
            h = hist[-1]
            sw = rdate(max(h[1] + timedelta(days=300), date(2019, 1, 1)), WIN_START - timedelta(days=200))
            hist[-1] = (h[0], h[1], sw, h[3])
            hist.append(("AZT/3TC/ATV/r", sw, None, "Confirmed virological failure"))
        cur = hist[-1][0]
    p["second_line"] = cur in ("AZT/3TC/ATV/r", "AZT/3TC/LPV/r")

    # ------------- patient-level features -------------
    a0 = age_on(p["dob"], dates[0])
    p["is_child_now"] = a0 < 15
    preg_p = {"initiation": 0.33, "stable follow-up": 0.09, "regimen switch": 0.08, "treatment failure": 0.11}[stage]
    p["preg"] = p["sex"] == "F" and 15 <= a0 <= 45 and R.random() < preg_p
    if stage == "initiation" and p["preg"] and a0 > 40:
        p["preg"] = False
    p["tb"] = R.random() < (0.12 if stage == "initiation" else 0.04)
    p["depression"] = (not p["is_child_now"]) and R.random() < 0.09
    p["alcohol"] = (not p["is_child_now"]) and a0 >= 17 and R.random() < (0.13 if p["sex"] == "M" else 0.04)
    p["food_insec"] = R.random() < 0.12
    p["disclosed"] = R.random() < (0.55 if stage in ("treatment failure",) else 0.72)
    p["mobile"] = (not p["is_child_now"]) and R.random() < 0.10
    p["stigma"] = R.random() < 0.08
    p["htn"] = a0 >= 35 and R.random() < (0.10 + 0.01 * max(0, a0 - 35))
    p["dm"] = a0 >= 40 and R.random() < 0.05
    p["allergy"] = wchoice([(None, 92), ("Sulfa (cotrimoxazole) - rash", 4), ("Penicillin", 2.5),
                            ("NVP - skin reaction", 1.5)])
    rel_opts = ["mother", "mother", "gogo", "aunt", "father"] if p["is_child_now"] else \
        ["mother", "sister", "husband" if p["sex"] == "F" else "wife", "aunt", "brother", "friend", "daughter", "son"]
    rel = R.choice(rel_opts)
    male_rel = rel in ("husband", "brother", "father", "son") or (rel == "friend" and R.random() < 0.4)
    p["supporter"] = (rel, R.choice(FIRST_M if male_rel else FIRST_F),
                      p["surname"] if rel in ("husband", "wife", "son", "daughter", "father") and R.random() < 0.8
                      else R.choice(SURNAMES), phone())
    p["phone"] = phone()
    p["address"], p["suburb"] = address(fac)
    p["school"] = R.choice(SCHOOLS).format(n=R.randint(1, 5))
    p["rural"] = R.choice(RURAL_HOMES)
    who0 = wchoice([(1, 55), (2, 22), (3, 16), (4, 7)])
    p["who"] = who0
    cd40 = int(max(15, R.gauss(380 if who0 <= 2 else 150, 150)))
    p["preferred_staff"] = R.choice(staff[fac])
    # some clinicians copy the previous note forward and write long reviews
    p["verbose"] = R.random() < {"treatment failure": 0.35, "regimen switch": 0.28}.get(stage, 0.12)
    p["prev_segs"] = None
    p["vl_hist"] = []

    # ------------- choose event positions -------------
    ev = {}
    if stage == "treatment failure":
        h = R.randint(0, max(0, n - 5))
        ev["high_vl_result"] = h
        ev["eac"] = [h + 1, h + 2, h + 3]
        ev["repeat_vl_drawn"] = h + 3
        ev["confirmed"] = h + 4
    elif stage == "regimen switch":
        s = R.randint(1, max(1, n - 2))
        ev["switch"] = s
        if cur in ("TDF/3TC/EFV",):
            ev["switch_to"], ev["switch_reason"] = "TDF/3TC/DTG", "Optimisation to DTG-based regimen"
        elif cur in ("AZT/3TC/NVP", "ABC/3TC/LPV/r"):
            ev["switch_to"], ev["switch_reason"] = "ABC/3TC/DTG", R.choice(
                ["Transition to DTG (pALD)", "Weight-band change / optimisation"])
        elif p["is_child_now"] and cur == "ABC/3TC/DTG":
            ev["switch_to"], ev["switch_reason"] = "TDF/3TC/DTG", "Weight >=30kg: changed to adult TLD"
        else:
            r = R.random()
            if p["tb"] or r < 0.12:
                p["tb"] = True
                ev["switch_to"], ev["switch_reason"] = "TDF/3TC/DTG + DTG 50mg", "TB co-treatment (rifampicin): DTG twice daily"
            elif r < 0.27 and a0 >= 40:
                ev["switch_to"], ev["switch_reason"] = "ABC/3TC/DTG", "Toxicity: renal impairment on TDF"
            elif p["second_line"]:
                ev["switch_to"], ev["switch_reason"] = "DRV/r + DTG + AZT/3TC", "Failure on 2nd line (genotype-guided)"
            else:
                ev["switch_to"], ev["switch_reason"] = "AZT/3TC/ATV/r", "Confirmed virological failure"
                if s >= 1:
                    ev["pre_switch_high"] = 0
    if p["preg"]:
        if stage == "initiation":
            ev["anc"] = 0
        else:
            ev["anc"] = R.randint(0, max(0, n - 3))
        ev["ga"] = R.randint(10, 28)

    # ------------- regimens table rows -------------
    switch_date = dates[ev["switch"]] if "switch" in ev else None
    for k, (c, s_, e_, why) in enumerate(hist):
        last = k == len(hist) - 1
        add_reg(p, c, s_, switch_date if (last and switch_date) else e_, why)
    if switch_date:
        add_reg(p, ev["switch_to"], switch_date, None, ev["switch_reason"])

    # ------------- per-visit loop -------------
    preg_state = None
    edd = None
    delivered = None
    tb_start = None
    last_vl_val = None
    vl_due_idx = set()
    if stage == "initiation":
        for k, d in enumerate(dates):
            if (d - dates[0]).days >= 165:
                vl_due_idx.add(k)
                break
    elif stage == "stable follow-up":
        vl_due_idx = {R.randint(0, n - 1)}
        if n >= 5:
            vl_due_idx.add(R.randint(0, n - 1))
    elif stage == "regimen switch":
        vl_due_idx = {0}
        if "switch" in ev and ev["switch"] + 2 < n:
            vl_due_idx.add(ev["switch"] + 2)
    if p["tb"]:
        tb_idx = 0 if stage == "initiation" else R.randint(0, n - 2)
        if "switch" in ev and ev["switch_to"].startswith("TDF/3TC/DTG + DTG"):
            tb_idx = max(0, ev["switch"] - 1)
    else:
        tb_idx = None
    regimen_now = cur
    pending_vl = None  # (value) drawn, result reported at next visit
    eac_count = 0
    for k, d in enumerate(dates):
        vid += 1
        v_id = f"V{vid:06d}"
        age = age_on(p["dob"], d)
        is_child = age < 15
        if "switch" in ev and k == ev["switch"]:
            regimen_now = ev["switch_to"]
        late = 0 if k == 0 else (d - sched_dates[k]).days
        if k == 0:
            vtype = "Initiation" if stage == "initiation" else ("ANC booking" if ev.get("anc") == 0 and p["preg"] else "Follow-up")
        elif "eac" in ev and k in ev["eac"]:
            vtype = "EAC session"
        elif R.random() < 0.06:
            vtype = "Unscheduled"
        else:
            vtype = R.choice(["Follow-up", "Follow-up", "Follow-up", "Pharmacy refill"]) if stage == "stable follow-up" else "Follow-up"
        if k == 0:
            astat = "Unscheduled" if vtype == "Unscheduled" else "New" if stage == "initiation" else "On time"
        elif late <= 3:
            astat = "On time"
        elif late < 28:
            astat = "Late"
        else:
            astat = "Returned after IIT"
        if vtype == "Unscheduled":
            astat = "Unscheduled"
        # months dispensed / DSD
        if stage == "stable follow-up" and not is_child and not p["preg"]:
            mmd = R.choice([3, 3, 6, 6, 2])
            dsd = wchoice([("CARG", 25), ("Fast track", 30), ("Clinic club", 12), ("Standard care", 25),
                           ("Out-of-facility refill", 8)])
        else:
            mmd = 1 if (stage == "initiation" and k < 4) or "eac" in ev else R.choice([1, 2, 3])
            dsd = "Standard care"
        nxt_gap = sched[k] if k < len(sched) else mmd * 30
        nxt = d + timedelta(days=nxt_gap)
        if R.random() < 0.005:
            nxt = d - timedelta(days=R.randint(1, 30))  # entry error
        if outcome != "Active" and k == n - 1:
            astat_last = outcome
        entered = R.choice(staff[fac])[0] if R.random() < 0.6 else p["preferred_staff"][0]
        visits.append(dict(visit_id=v_id, patient_id=p["pid"], facility=fac,
                           visit_date=fmt_date(d, 0.02), visit_type=vtype,
                           scheduled_date=fmt_date(sched_dates[k]),
                           appointment_status=astat, days_late=max(0, late) if k else "",
                           months_dispensed=mmd if R.random() > 0.04 else "",
                           dsd_model=dsd if R.random() > 0.05 else "",
                           next_appointment_date=fmt_date(nxt) if not (k == n - 1 and outcome == "Died") else "",
                           entered_by=entered))
        if R.random() < 0.006:
            visits.append(dict(visits[-1]))  # duplicate row from double entry

        # ---- pregnancy state ----
        ga_now = None
        if p["preg"]:
            if k == ev["anc"]:
                preg_state = "Pregnant"
                ga_now = ev["ga"]
                edd = d + timedelta(weeks=40 - ev["ga"])
            elif preg_state == "Pregnant":
                if d >= edd + timedelta(days=R.randint(-14, 7)):
                    preg_state = "Breastfeeding"
                    delivered = min(d - timedelta(days=R.randint(3, 25)), edd + timedelta(days=7))
                else:
                    ga_now = 40 - (edd - d).days // 7
            elif preg_state == "Breastfeeding" and delivered and (d - delivered).days > 540:
                preg_state = "Not pregnant"
        # ---- TB state ----
        tb_note = None
        if tb_idx is not None:
            if k == tb_idx:
                tb_note = "presumptive"
            elif k == tb_idx + 1:
                tb_note = "diagnosed"
                tb_start = d
            elif tb_start and (d - tb_start).days < 185:
                tb_note = "on_treatment"
            elif tb_start and (d - tb_start).days >= 185 and tb_note != "done":
                tb_note = "completed"
                tb_start = None
                tb_idx = -99

        # ---- labs ----
        vl_result_now = None
        if pending_vl is not None:
            vl_result_now, pending_vl = pending_vl, None
        if vl_result_now is not None:
            p["vl_hist"].append((d, vl_result_now))
        draw_vl = None
        if stage == "treatment failure":
            if k == ev["high_vl_result"]:
                vl_result_now = rand_high_vl()
                add_lab(p, "Viral load", d - timedelta(days=R.randint(30, 80)), vl_str(vl_result_now), "copies/mL", lost=0)
            if k == ev["repeat_vl_drawn"] and k < n:
                v = rand_high_vl() if R.random() < 0.85 else R.randint(200, 990)
                draw_vl = v
            if k == 0 and ev["high_vl_result"] > 0:
                draw_vl = R.choice([R.randint(20, 49), 1500 + R.randint(0, 9000)])
        else:
            if k in vl_due_idx or (p["preg"] and preg_state == "Pregnant" and R.random() < 0.5):
                if stage == "initiation":
                    draw_vl = R.choice([R.randint(5, 49)] * 8 + [R.randint(60, 900), rand_high_vl()])
                elif stage == "regimen switch" and k == 0 and ev.get("switch_reason") == "Confirmed virological failure":
                    draw_vl = rand_high_vl()
                elif stage == "stable follow-up":
                    draw_vl = R.choice([R.randint(5, 49)] * 12 + [R.randint(55, 400)])
                else:
                    draw_vl = R.choice([R.randint(5, 49)] * 6 + [R.randint(60, 900)])
        if draw_vl is not None:
            ok = add_lab(p, "Viral load", d, vl_str(draw_vl), "copies/mL")
            if ok and k + 1 < n:
                pending_vl = draw_vl
        if k == 0 and stage == "initiation":
            if R.random() < 0.75:
                add_lab(p, "CD4", d, str(cd40), "cells/uL")
                if cd40 < 200:
                    add_lab(p, "CrAg", d, R.choice(["Negative"] * 9 + ["Positive"]), "", delay=(0, 2))
            if not is_child:
                add_lab(p, "Creatinine", d, str(R.randint(55, 115)), "umol/L", lost=0)
        if stage == "regimen switch" and k == ev.get("switch", -1) - 1 and "renal" in ev.get("switch_reason", ""):
            add_lab(p, "Creatinine", d, str(R.randint(150, 240)), "umol/L", "eGFR < 50", lost=0)
        if regimen_now and regimen_now.startswith("AZT") and k == ev.get("switch", ev.get("confirmed", -1)) and R.random() < 0.8:
            add_lab(p, "Haemoglobin", d, f"{R.uniform(9.5, 13.8):.1f}", "g/dL", lost=0)
        if stage == "treatment failure" and k == ev.get("confirmed") and R.random() < 0.35:
            add_lab(p, "HIV drug resistance test", d, "", "", "Sample sent to NMRL", lost=0, delay=(200, 300))
        neg_tb = tb_note is None and R.random() < 0.025
        if neg_tb:
            add_lab(p, "GeneXpert MTB/RIF", d, "MTB not detected", "", delay=(1, 7), lost=0)
        if tb_note == "presumptive":
            add_lab(p, "GeneXpert MTB/RIF", d, "MTB detected, RIF resistance not detected", "", delay=(1, 7), lost=0)

        # ---- clinical row ----
        wt = weight_for(p, d)
        if R.random() < 0.004:
            wt = wt * 10   # decimal point lost
        clinical.append(dict(
            visit_id=v_id, patient_id=p["pid"],
            weight_kg=("" if R.random() < 0.14 else wt),
            height_cm=(height_for(p, d) if is_child and R.random() < 0.7 else ""),
            bp=(f"{R.randint(105, 125) + (30 if p['htn'] else 0) + R.randint(-8, 8)}/"
                f"{R.randint(65, 82) + (15 if p['htn'] else 0)}" if age >= 18 and R.random() < 0.55 else ""),
            who_stage=(p["who"] if (k == 0 or R.random() < 0.4) else ""),
            tb_screen=("Presumptive TB" if tb_note == "presumptive" else
                       "On TB treatment" if tb_note in ("diagnosed", "on_treatment") else
                       "" if R.random() < 0.10 else "Negative"),
            tpt_status=("" if R.random() < 0.15 else
                        "Not eligible (on TB Rx)" if tb_note in ("diagnosed", "on_treatment") else
                        ("Started 3HP" if k == 0 and stage == "initiation" else
                         "On 3HP" if stage == "initiation" and k <= 3 else "Completed")),
            cotrimoxazole=("No (allergy)" if p["allergy"] and "Sulfa" in p["allergy"] else
                           "Yes" if (is_child and age < 5) or (stage == "initiation" and (p["who"] >= 3 or cd40 < 350))
                           or tb_note in ("diagnosed", "on_treatment") else
                           R.choice(["No", "No", "No", ""])),
            pregnancy_status=("" if p["sex"] == "M" or is_child or age > 49 else
                              preg_state if preg_state else
                              ("Not pregnant" if R.random() < 0.85 else "")),
            gestational_age_weeks=(ga_now if ga_now and R.random() < 0.9 else ""),
            edd=(fmt_date(edd) if preg_state == "Pregnant" and R.random() < 0.8 else ""),
            family_planning=("" if p["sex"] == "M" or is_child or age > 49 or preg_state == "Pregnant" else
                             wchoice([("Implant", 20), ("Injectable (Depo)", 22), ("Oral pills", 14),
                                      ("Condoms", 14), ("None", 15), ("", 15)])),
            other_conditions="; ".join([c for c, f in [("Hypertension", p["htn"]), ("Diabetes", p["dm"]),
                                                       ("Depression", p["depression"] and R.random() < 0.5)] if f]),
            allergies=(p["allergy"] if p["allergy"] and R.random() < 0.6 else
                       ("NKDA" if R.random() < 0.2 else "")),
        ))

        # ---- notes ----
        tr = 0.12
        nb = Note(tr)
        nm_first = p["first"]
        sup = p["supporter"]
        regtxt = reg_str(regimen_now) if regimen_now else ""
        vl_txt = vl_str(vl_result_now) if vl_result_now is not None else None
        if k == 0 and stage == "initiation":
            if p["preg"]:
                nb.t(R.choice(["ANC booking. ", "1st ANC visit. "]))
                nb.t(f"G{R.randint(1, 5)}P{R.randint(0, 3)} at {ev['ga']}/40. Tested HIV+ today at ANC. ")
            elif is_child:
                nb.t(f"Child brought by {sup[0]} ")
                if R.random() < 0.6:
                    nb.i("RELATIVE_NAME", f"{sup[1]} {sup[2]}" if R.random() < 0.5 else sup[1])
                    nb.t(". ")
                else:
                    nb.t(". ")
                nb.t(R.choice(["DNA PCR positive. ", "Tested HIV+ (EID) ", "Mother known positive, child tested HIV+. "]))
            else:
                nb.t(R.choice(["New pt, ", "New client. ", "NEW: "]))
                if R.random() < 0.35:
                    nb.i("PATIENT_NAME", nm_first if R.random() < 0.5 else f"{nm_first} {p['surname']}")
                    nb.t(", ")
                nb.t(f"{age}{p['sex']} tested HIV+ on ")
                nb.i("DATE", note_date(d - timedelta(days=R.randint(0, 6))))
                nb.t(R.choice([" at OPD. ", " via index testing. ", " at VCT. ", " (self-test confirmed). "]))
            nb.t(f"WHO stage {p['who']}. ")
            if not is_child and R.random() < 0.6:
                nb.t(f"Baseline CD4 {cd40}. " if R.random() < 0.75 else "CD4 sent. ")
            nb.t(R.choice(["TB screen neg. ", "Screened for TB - no symptoms. ", ""]) if not p["tb"] else "")
            nb.t(f"Started {regtxt} same day. " if R.random() < 0.7 else f"Initiated on {regtxt}. ")
            if not p["tb"] and R.random() < 0.7:
                nb.t("TPT (3HP) started. ")
            if p["who"] >= 3:
                nb.t("CTX started. " if not (p["allergy"] and "Sulfa" in p["allergy"]) else "Not for CTX - sulfa allergy. ")
            if not p["disclosed"]:
                nb.t(R.choice(["Not yet disclosed to partner. ", "Afraid to tell husband. ", "Has not disclosed. "]))
            if R.random() < 0.5:
                nb.t(f"Tx supporter: {sup[0]} ")
                nb.i("RELATIVE_NAME", sup[1])
                if R.random() < 0.6:
                    nb.t(" (")
                    nb.i("PHONE", messy_phone(sup[3]))
                    nb.t(")")
                nb.t(". ")
            if R.random() < 0.3:
                nb.t("Lives at ")
                nb.i("ADDRESS", p["address"])
                nb.t(". ")
            nb.t(R.choice(["Next visit 2/52.", "RV 2 wks.", "Review in 2 weeks."]))
        else:
            # opening
            if is_child:
                nb.t(R.choice([f"Came with {sup[0]}. ", f"Accompanied by {sup[0]}. ", ""]))
            if vtype == "EAC session":
                pass
            elif astat == "Returned after IIT":
                nb.t(f"Pt came {late // 7} wks late, ")
                nb.t(R.choice([f"says was at rural home in {p['rural']} for a funeral",
                               f"was in {R.choice(TRAVEL)} for work",
                               "was admitted at Chitungwiza Central Hospital",
                               "no money for transport", "forgot the date",
                               "akanga aenda kumusha"]))
                nb.t(f". Ran out of pills ~{max(1, (late - 7) // 7)} wks. Counselled on adherence. ")
            elif astat == "Late":
                nb.t(R.choice([f"Came {late} days late. ", "Late for appointment. ", ""]))
            else:
                nb.t(R.choice(["Doing well, no complaints. ", "Pt well. ", "No new complaints. ",
                               "Feels well. ", "C/o headache x 3/7. ", "Clinically stable. ", ""]))
                if R.random() < 0.05:
                    nb.t(R.choice(SHONA) + " ")
            # results
            if vl_txt is not None and vtype != "EAC session" and not (stage == "treatment failure" and k == ev.get("confirmed")):
                lbl = R.choice(["VL", "Viral load", "VL result"])
                if vl_result_now < 50:
                    nb.t(f"{lbl} {vl_txt} - suppressed. " if R.random() < 0.5 else f"{lbl} {vl_txt}. ")
                elif vl_result_now < 1000:
                    nb.t(f"{lbl} {vl_txt} (LLV). Adherence reinforced, repeat in 3 mths. ")
                else:
                    nb.t(f"{lbl} {vl_txt} cp/ml - unsuppressed. ")
                    if stage == "treatment failure" and k == ev.get("confirmed"):
                        pass
                    elif stage != "treatment failure":
                        nb.t("Refer for EAC. ")
                    else:
                        nb.t(R.choice(["Referred for EAC x3, repeat VL after. ", "Start EAC. Repeat VL in 3 mths. "]))
            if stage == "treatment failure" and k == ev["high_vl_result"] and vl_txt is None:
                pass
            # treatment-failure confirmation
            if stage == "treatment failure" and k == ev.get("confirmed"):
                if vl_result_now and vl_result_now >= 1000:
                    nb.t(R.choice([f"Repeat VL still {vl_str(vl_result_now)} after 3 EAC sessions. ",
                                   f"Repeat VL {vl_str(vl_result_now)} - not suppressed after EAC. "]))
                    nb.t("Confirmed treatment failure. ")
                    if p["second_line"]:
                        nb.t(R.choice(["Failing 2nd line. Genotype requested, refer to OI clinic doctor for 3rd line review. ",
                                       "On 2nd line. For HIVDR test and MDT discussion re 3rd line. "]))
                    else:
                        nb.t(R.choice(["Discussed at MDT - for switch to 2nd line AZT/3TC/ATV/r. Hb done. ",
                                       "Plan: switch to 2nd line once Hb back. ",
                                       "Awaiting doctor review for switch. "]))
                elif vl_result_now is not None:
                    nb.t(f"Repeat VL {vl_str(vl_result_now)} - improving but still detectable. Continue EAC, repeat VL 3/12. ")
                else:
                    nb.t("Repeat VL result not back yet. Follow up with lab. ")
            if stage == "treatment failure" and k > ev.get("confirmed", 99):
                nb.t(R.choice(["Still awaiting switch. ", "Awaiting resistance test results. ",
                               "Pt reports better adherence now. ", "Switch delayed - stock-out of ATV/r. ", ""]))
            # switch visit
            if "switch" in ev and k == ev["switch"]:
                why = ev["switch_reason"]
                nb.t(f"Switched to {reg_str(ev['switch_to'])} today. Reason: {why.lower()}. ")
                nb.t(R.choice(["Counselled on new regimen and side effects. ", "Explained dosing. ", ""]))
                if "renal" in why:
                    nb.t("Creat raised, TDF stopped. ")
            if "switch" in ev and k == ev["switch"] - 1:
                if ev["switch_reason"] == "Confirmed virological failure":
                    nb.t("Completed EAC, repeat VL still high. Plan switch to 2nd line. ")
                elif "renal" in ev["switch_reason"]:
                    nb.t("Creat elevated, eGFR low. Plan to change from TDF. ")
                elif "EFV" in reg_str(regimen_now) or regimen_now == "TDF/3TC/EFV":
                    nb.t("Still on EFV-based regimen, due for transition to TLD. ")
                elif is_child:
                    nb.t("Weight increasing, review regimen/dose next visit. ")
            # TB
            if neg_tb:
                nb.t(R.choice(["C/o cough 2/52. Xpert sent - MTB not detected. Treated with amoxicillin. ",
                               "Presumptive TB, Xpert negative. Continue TPT. "]))
            if tb_note == "presumptive":
                nb.t(R.choice(["C/o cough 3/52, night sweats, wt loss. Presumptive TB, sputum for GeneXpert. ",
                               "Presumptive TB - cough >2wks. Xpert sent. "]))
            elif tb_note == "diagnosed":
                nb.t("Xpert MTB detected, RIF res not detected. Started RHZE. ")
                if regimen_now and "DTG" in regimen_now:
                    nb.t("DTG increased to 50mg BD while on rifampicin. ")
            elif tb_note == "on_treatment" and R.random() < 0.6:
                nb.t(R.choice(["On TB Rx, tolerating. ", "TB Rx month {}. ".format(max(1, (d - tb_start).days // 30)), ""]))
            elif tb_note == "completed":
                nb.t("TB Rx completed. Back to DTG 50mg OD. ")
            # pregnancy
            if p["preg"] and ev.get("anc") == k and stage != "initiation":
                nb.t(f"Pregnant, {ev['ga']}/40 by dates. Booked ANC. VL to be done every 3 mths in pregnancy. ")
            elif preg_state == "Pregnant" and ga_now:
                nb.t(R.choice([f"{ga_now}/40. ", f"GA {ga_now} wks. ", f"Now {ga_now}/40, ANC attended. "]))
                if ga_now >= 32 and R.random() < 0.6:
                    nb.t("Infant prophylaxis (NVP+AZT) explained. Plan delivery at Chitungwiza Central Hospital. ")
            elif preg_state == "Breastfeeding" and delivered and (d - delivered).days < 120:
                nb.t(f"Delivered {R.choice(['SVD', 'SVD', 'C/S'])} on ")
                nb.i("DATE", note_date(delivered))
                nb.t(f", baby {R.choice(['girl', 'boy'])} {R.uniform(2.4, 3.8):.1f}kg. ")
                nb.t(R.choice(["Infant on NVP/AZT. ", "HEI on prophylaxis. "]))
                if (d - delivered).days > 42:
                    nb.t(R.choice(["DNA PCR 6 wks negative. ", "DNA PCR done, result pending. "]))
                nb.t(R.choice(["Exclusive breastfeeding. ", "EBF. ", ""]))
            elif preg_state == "Breastfeeding" and R.random() < 0.3:
                nb.t("Breastfeeding. HEI follow-up ongoing. ")
            # children
            if is_child:
                nb.t(f"Wt {wt}kg. ")
                if regimen_now == "ABC/3TC/DTG" and wt < 25:
                    nb.t(f"On pALD {max(1, min(6, int(wt // 3)))} tabs dispersible. ")
                if R.random() < 0.25:
                    nb.t(R.choice([f"{sup[0].capitalize()} reports child refuses meds sometimes. ",
                                   "Disclosure: partial. ", "Disclosure: not yet done. ",
                                   "Child aware of status (full disclosure). "]))
                if age >= 6 and R.random() < 0.15:
                    nb.t("In school at ")
                    nb.i("SCHOOL", p["school"])
                    nb.t(". ")
            elif 10 <= age <= 19 and R.random() < 0.3:
                nb.t(R.choice(["Attends Zvandiri support group. ", "Teen club member. ",
                               "Adolescent - CATS follow-up. "]))
            # psychosocial
            if p["depression"] and R.random() < 0.35:
                nb.t(R.choice([f"PHQ-9 = {R.randint(10, 19)}. Referred to Friendship Bench. ",
                               "Low mood, poor sleep. Screened for depression. ",
                               "Pt tearful, stressed about family issues. "]))
            if p["alcohol"] and R.random() < 0.35:
                nb.t(R.choice(["Drinks alcohol most weekends, counselled. ", "Admits to kachasu use. ",
                               "Alcohol use affecting adherence. "]))
            if p["food_insec"] and R.random() < 0.3:
                nb.t(R.choice(["Food insecure, referred to social welfare. ", "Lost job, struggling with food. ",
                               "No food at home sometimes, skips doses. "]))
            if p["mobile"] and R.random() < 0.3:
                nb.t(f"Travels often to {R.choice(TRAVEL)} (cross-border trader). Given extra supply. ")
            if p["stigma"] and R.random() < 0.35:
                nb.t(R.choice(["Fears people at church will find out. ", "Experienced stigma from in-laws. ",
                               "Hides pills from family. "]))
            # NCDs / allergy
            if p["htn"] and age >= 18 and R.random() < 0.3:
                nb.t(R.choice(["Known HTN on amlodipine 5mg. ", "BP high today, on HCTZ. ", "HTN - BP controlled. "]))
            if p["dm"] and R.random() < 0.3:
                nb.t("DM on metformin, FBS ok. ")
            if p["allergy"] and R.random() < 0.12:
                nb.t(f"Allergy: {p['allergy']}. ")
            # side effects
            if regimen_now and "DTG" in regimen_now and R.random() < 0.03:
                nb.t("C/o insomnia, advised to take DTG in the morning. ")
            if regimen_now and "EFV" in regimen_now and R.random() < 0.06:
                nb.t(R.choice(["Vivid dreams on EFV. ", "Gynaecomastia noted. "]))
            # identifiers sometimes mentioned in free text
            if R.random() < 0.05:
                nb.t(R.choice(["New phone number ", "Updated contact: ", "Cell "]))
                nb.i("PHONE", messy_phone(phone()))
                nb.t(". ")
            if R.random() < 0.03:
                nb.t(R.choice(["Moved to ", "Now staying at "]))
                nb.i("ADDRESS", address(fac)[0])
                nb.t(". ")
            if R.random() < 0.02 and not is_child:
                nb.t("ID ")
                nb.i("NATIONAL_ID", messy_id(national_id()))
                nb.t(" captured for records. ")
            if R.random() < 0.06:
                nb.i("PATIENT_NAME", nm_first)
                nb.t(R.choice([" reminded about VL date. ", " says she is coping well. " if p["sex"] == "F"
                               else " says he is coping well. ", " counselled on condom use. "]))
            # plan / pending
            if vtype != "EAC session":
                plan = R.choice([f"Given {mmd} month{'s' if mmd > 1 else ''} {regtxt}. ", f"Continue {regtxt}. ", "Continue same Rx. ",
                                 f"Refill {mmd}/12. ", "Plan: continue. ", ""])
                nb.t(plan)
                if dsd != "Standard care" and R.random() < 0.4:
                    nb.t(f"Remains in {dsd}. ")
                if k + 1 < n and pending_vl is not None and R.random() < 0.6:
                    nb.t(R.choice(["VL drawn today. ", "VL bled, result pending. ", "Awaiting VL result. "]))
                if R.random() < 0.10:
                    nb.t(R.choice(["Due for VL next visit. ", "Creat result pending. ", "Refer to doctor. ",
                                   "To bring treatment supporter next visit. "]))
                if R.random() < 0.06:
                    nb.t("RV ")
                    nb.i("DATE", note_date(nxt))
                    nb.t(". ")
            if R.random() < 0.04 and k > 0:
                nb = Note(0)
                nb.t(R.choice(["As above, continue.", "Ditto. Continue Rx.", "Same as last visit.", "Refill."]))
            if R.random() < 0.10 and vtype != "EAC session":
                nb = Note(0)  # no clinical note recorded for this visit
        if not nb.empty():
            own = list(nb.segs)
            if p["verbose"] and p["prev_segs"] and R.random() < 0.8:
                nb.segs.append((R.choice(["\n\nPrevious note: ", "\n--- copied from last visit ---\n",
                                          "\n[Prev] "]), None))
                nb.segs.extend(p["prev_segs"])
            # copy-forward compounds (as in real EHRs) but is capped
            p["prev_segs"] = list(nb.segs) if p["verbose"] and sum(len(x[0]) for x in nb.segs) < 4500 else own
            if R.random() < 0.35:
                sign(nb, fac, None)
            text, spans = nb.build()
            nid += 1
            n_id = f"N{nid:06d}"
            notes.append(dict(note_id=n_id, visit_id=v_id, patient_id=p["pid"],
                              author_role="clinician", note_text=text))
            for kind, val, s_, e_ in spans:
                key_rows.append(dict(note_id=n_id, identifier_type=kind, value=val, char_start=s_, char_end=e_))

        # ---- long doctor / MDT review notes for complex patients ----
        review = (stage == "treatment failure" and k == ev.get("confirmed")) or \
                 ("switch" in ev and k == ev["switch"]) or tb_note == "diagnosed"
        if review and (p["verbose"] or R.random() < 0.35):
            dn = Note(0.08)
            dn.t(R.choice(["DOCTOR REVIEW. ", "MDT review. ", "OI clinic doctor review. "]))
            if R.random() < 0.4:
                dn.i("PATIENT_NAME", f"{p['first']} {p['surname']}")
                dn.t(", ")
            dn.t(f"{age} y/o {'female' if p['sex'] == 'F' else 'male'}, on ART since ")
            dn.i("DATE", str(p["art_start"].year) if R.random() < 0.6 else note_date(p["art_start"]))
            dn.t(". ART history: ")
            dn.t("; ".join(f"{reg_str(h[0])} from {h[1].year}" for h in hist) + ". ")
            if p["vl_hist"] or R.random() < 0.5:
                dn.t("VL history: ")
                parts = []
                for dd, vv in p["vl_hist"][-6:]:
                    parts.append((vl_str(vv), dd))
                for j, (vs, dd) in enumerate(parts):
                    dn.t(f"{vs} (")
                    dn.i("DATE", note_date(dd))
                    dn.t(")" + ("; " if j < len(parts) - 1 else ". "))
            if stage == "treatment failure" or "failure" in ev.get("switch_reason", "").lower():
                dn.t(R.choice(["Adherence history: ", "Psychosocial: "]))
                dn.t(R.choice(["multiple missed appointments over past year, ", "self-reported good adherence but pill counts poor, ",
                               "adherence affected by travel and stock-outs, ", "inconsistent caregiver support, " if is_child else "works long shifts, "]))
                dn.t(R.choice(["completed 3 EAC sessions with counsellor. ", "attended EAC but missed session 2. ",
                               "EAC done, barriers partly addressed. "]))
            else:
                dn.t(R.choice(["Adherence reported good. ", "No adherence concerns raised. ", "Adherence fair. "]))
            dn.t(f"On exam: {'unwell looking' if p['who'] >= 3 else 'well'}, "
                 f"{'wasted, ' if p['who'] >= 3 and R.random() < 0.5 else ''}no oral thrush, chest clear"
                 f"{', mild pallor' if R.random() < 0.2 else ''}. Wt {wt}kg. ")
            if p["htn"]:
                dn.t("Comorbid HTN - BP reasonably controlled. ")
            if p["depression"]:
                dn.t("Depression noted by counsellor, on Friendship Bench follow-up. ")
            if p["alcohol"]:
                dn.t("Harmful alcohol use likely contributing to poor adherence. ")
            if tb_note == "diagnosed":
                assess, plan1 = "TB/HIV co-infection, newly diagnosed pulmonary TB", "start RHZE, adjust DTG to 50mg BD while on rifampicin"
            elif "switch" in ev and k == ev["switch"]:
                assess = ev["switch_reason"].lower()
                plan1 = f"switch to {reg_str(ev['switch_to'])} as per national guidelines"
            elif p["second_line"]:
                assess, plan1 = "failure on 2nd line, possible PI resistance", "request HIV drug resistance test, refer for 3rd line review"
            else:
                assess, plan1 = R.choice([("confirmed virological failure on 1st line", "switch to 2nd line AZT/3TC/ATV/r"),
                                          ("suboptimal adherence with unsuppressed VL", "switch to 2nd line after Hb result")])
            dn.t(f"Assessment: {assess}. ")
            dn.t(f"Plan: 1) {plan1}; 2) " +
                 R.choice(["repeat VL 3 months after change", "Hb and creatinine", "monthly review for 3 months"]) +
                 "; 3) " + R.choice(["continue EAC and home visit by CHW", "nutrition support referral",
                                    "treatment supporter to attend next visit", "screen for depression again"]) + "; 4) " +
                 R.choice(["CTX to continue", "counsel on condom use and partner testing", "review in 2 weeks",
                           "update contact details"]) + ". ")
            if R.random() < 0.7:
                sign(dn, fac, "doctor")
            text, spans = dn.build()
            nid += 1
            n_id = f"N{nid:06d}"
            notes.append(dict(note_id=n_id, visit_id=v_id, patient_id=p["pid"],
                              author_role="doctor", note_text=text))
            for kind, val, s_, e_ in spans:
                key_rows.append(dict(note_id=n_id, identifier_type=kind, value=val, char_start=s_, char_end=e_))

        # ---- counsellor notes (EAC / initiation / disclosure) ----
        cnote = None
        if "eac" in ev and k in ev["eac"]:
            eac_count += 1
            cnote = Note(0.15)
            cnote.t(f"EAC session {eac_count}. ")
            if R.random() < 0.5:
                cnote.t(R.choice(["Pt attended with ", "Came with "]) + f"{sup[0]} ")
                cnote.i("RELATIVE_NAME", R.choice([sup[1], f"{sup[1]} {sup[2]}", f"Mai {sup[2]}" if sup[0] in ("mother", "aunt", "sister") else sup[1]]))
                cnote.t(". ")
            barriers = []
            pool = ["forgets doses when working night shift", "travelled and pills ran out",
                    "not disclosed to partner so hides pills and skips evening dose",
                    "side effects (nausea) in first weeks", "alcohol on weekends",
                    "no food at home some days", "pill burden / tired of taking meds",
                    "relies on church prayers, stopped pills for a month",
                    "stays with relatives who do not know status",
                    "school boarding - no privacy to take pills" if is_child or age < 20 else "works away from home",
                    "caregiver changed (moved from mother to gogo)" if is_child else "lost job, stressed"]
            barriers = R.sample(pool, R.randint(1, 3))
            if eac_count == 1:
                cnote.t("Adherence assessment done. Pill count: " + R.choice(["missed ~6 doses this month", "28/30",
                        "pill count not done - pt did not bring bottle", "missed 2 weeks"]) + ". ")
                cnote.t("Barriers identified: " + "; ".join(barriers) + ". ")
                cnote.t(R.choice([
                    "Pt understands meaning of high VL and risk of resistance. ",
                    "Explained what VL means. Pt surprised by result, thought she was doing fine. " if p["sex"] == "F"
                    else "Explained what VL means. Pt surprised by result, thought he was doing fine. ",
                    "Pt initially quiet then opened up about problems at home. "]))
                if p["depression"] or R.random() < 0.25:
                    cnote.t(f"PHQ-9 score {R.randint(8, 18)}. Referred to Friendship Bench. ")
                if p["alcohol"]:
                    cnote.t("AUDIT done - hazardous drinking. Discussed cutting down. ")
                cnote.t("Agreed plan: " + "; ".join(R.sample(
                    ["set alarm on phone at 8pm", "use pill box", "take pills with evening meal",
                     "disclose to partner with counsellor support", "treatment supporter to remind daily",
                     "join CARG", "keep spare pills at work"], R.randint(2, 3))) + ". ")
            elif eac_count == 2:
                cnote.t("Reviewed plan from session 1. ")
                cnote.t(R.choice(["Pt reports using phone alarm, missed 1 dose. ", "Adherence improving per pt. ",
                                  "Still missing doses on weekends. ", "Pill count 30/30. "]))
                if not p["disclosed"]:
                    cnote.t(R.choice(["Disclosure to husband discussed, pt not ready. ",
                                      "Pt disclosed to partner since last visit, partner supportive. ",
                                      "Planned couple session for disclosure. "]))
                cnote.t(R.choice(["Discussed stigma and coping. ", "Discussed nutrition and food support options. ",
                                  "Role-played how to take pills discreetly. ", ""]))
            else:
                cnote.t("Final EAC session. Pt " + R.choice(["reports good adherence", "says adherence better",
                                                             "still struggling some days"]) + ". ")
                cnote.t("Repeat VL bled today. " if k == ev.get("repeat_vl_drawn") else "")
                cnote.t(R.choice(["Pt motivated. ", "Counsellor concerned about home situation. ",
                                  "Follow up with home visit if VL still high. ", ""]))
            if R.random() < 0.15:
                cnote.t(R.choice(SHONA) + " ")
            if R.random() < 0.15:
                cnote.t("Contact no. ")
                cnote.i("PHONE", messy_phone(p["phone"]))
                cnote.t(". ")
            if R.random() < 0.55:
                sign(cnote, fac, "counsellor")
        elif k == 0 and stage == "initiation" and R.random() < 0.6:
            cnote = Note(0.12)
            cnote.t(R.choice(["Post-test counselling done. ", "Initiation counselling session 1 done. "]))
            cnote.t(R.choice(["Pt accepted results. ", "Pt shocked but accepted. ", "Pt in denial, needs follow-up. "]))
            cnote.t(R.choice(["Discussed disclosure, plans to tell ", "Disclosure plan: will tell "]))
            cnote.t(f"{R.choice(['partner', 'mother', 'sister', 'nobody for now'])}. ")
            if not is_child and p["sex"] == "F" and R.random() < 0.3:
                cnote.t("Partner notification / index testing offered. ")
            cnote.t("Adherence counselling given. ")
            if R.random() < 0.3:
                sign(cnote, fac, "counsellor")
        elif R.random() < 0.05 and not is_child:
            cnote = Note(0.12)
            cnote.t(R.choice(["Disclosure counselling. ", "Couples counselling session. ",
                              "Psychosocial support session. "]))
            cnote.t(R.choice(["Pt reports conflict at home. ", "Partner tested negative today, offered PrEP. ",
                              "Pt worried about stigma at work. "]))
        if cnote is not None and not cnote.empty():
            text, spans = cnote.build()
            nid += 1
            n_id = f"N{nid:06d}"
            notes.append(dict(note_id=n_id, visit_id=v_id, patient_id=p["pid"],
                              author_role="counsellor", note_text=text))
            for kind, val, s_, e_ in spans:
                key_rows.append(dict(note_id=n_id, identifier_type=kind, value=val, char_start=s_, char_end=e_))

# --------------------------------------------------------------------------
# Patients table
# --------------------------------------------------------------------------
patient_rows = []
for p in patients:
    fac_code = FACILITIES[p["fac"]][0]
    art_seq[p["fac"]] += R.randint(1, 4)
    art_no = f"{fac_code}-{p['art_start'].strftime('%y')}-{art_seq[p['fac']]:05d}"
    is_child = age_on(p["dob"], WIN_END) < 16
    nid_ = "" if (is_child and R.random() < 0.8) or R.random() < 0.06 else messy_id(national_id())
    dob = date(p["dob"].year, 1, 1) if p["dob_default"] else p["dob"]
    sex = p["sex"]
    if R.random() < 0.025:
        sex = R.choice({"F": ["Female", "female", "f"], "M": ["Male", "male", "m"]}[sex])
    sup = p["supporter"]
    patient_rows.append(dict(
        patient_id=p["pid"], art_number=art_no, national_id=nid_,
        first_name=p["first"], surname=p["surname"], sex=sex,
        date_of_birth=fmt_date(dob, 0.03), phone=("" if R.random() < 0.12 else messy_phone(p["phone"])),
        address=("" if R.random() < 0.05 else p["address"]), facility=p["fac"],
        art_start_date=fmt_date(p["art_start"], 0.02),
        treatment_supporter=("" if R.random() < 0.25 else f"{sup[1]} {sup[2]} ({sup[0]})"),
        supporter_phone=("" if R.random() < 0.35 else messy_phone(sup[3])),
        care_stage=p["stage"], outcome=p["outcome"]))
    p["_row"] = patient_rows[-1]

# --------------------------------------------------------------------------
# Write
# --------------------------------------------------------------------------
os.makedirs(OUT, exist_ok=True)

def write(name, rows):
    with open(os.path.join(OUT, name), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)

write("SYNTHETIC_patients.csv", patient_rows)
write("SYNTHETIC_visits.csv", visits)
write("SYNTHETIC_regimens.csv", regimens)
write("SYNTHETIC_labs.csv", labs)
write("SYNTHETIC_clinical.csv", clinical)
write("SYNTHETIC_notes.csv", notes)
write("SYNTHETIC_identifier_key.csv", key_rows)
print("patients", len(patient_rows), "visits", len(visits), "regimens", len(regimens), "labs", len(labs),
      "clinical", len(clinical), "notes", len(notes), "planted identifiers in notes", len(key_rows))
