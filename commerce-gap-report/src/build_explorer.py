"""Build commerce-gap-report/explorer.html: the data-only audience explorer.

Reads the SurveyMonkey export, computes every chart for All respondents and for
each audience segment (company size, region, B2B vs other verticals), and writes
one self-contained page that reuses the report's CSS and chart renderers (taken
from src/report.html, so styling stays in step with the main report).

Run from anywhere:  python3 commerce-gap-report/src/build_explorer.py
"""
import csv, json, math, sys
from pathlib import Path

here = Path(__file__).resolve().parent
root = here.parent
rows = list(csv.reader(open(root / "Survey Monkey - Commerce Gap Report.csv", encoding="utf-8-sig")))[2:]
src = (here / "report.html").read_text(encoding="utf-8")

def col(r, i):
    return r[i].strip() if i < len(r) else ""

# ---------------------------------------------------------------- segments
SEGS = {
    "all": ("All respondents", None, lambda r: True),
}
DIMS = [
    ("size", "Company size", [
        ("small", "Small business", lambda r: col(r, 14).startswith("Small")),
        ("mid", "Mid-market", lambda r: col(r, 14).startswith("Mid")),
        ("large", "Enterprise", lambda r: col(r, 14).startswith("Large")),
    ]),
    ("region", "Region", [
        ("amer", "AMER", lambda r: "(AMER)" in col(r, 16)),
        ("emea", "EMEA", lambda r: "(EMEA)" in col(r, 16)),
        ("apac", "APAC", lambda r: "(APAC)" in col(r, 16)),
    ]),
    ("model", "B2B / B2C", [
        ("b2b", "B2B vertical", lambda r: col(r, 9).startswith("B2B")),
        ("other", "All other verticals", lambda r: not col(r, 9).startswith("B2B")),
    ]),
]

# ---------------------------------------------------------------- helpers
def pct(n, d):
    return round(100 * n / d, 1) if d else 0.0

def share(rs, pred):
    return pct(sum(1 for r in rs if pred(r)), len(rs))

def dist(rs, ci, groups):
    """groups: list of predicates/startswith-tuples -> list of shares summing to ~100."""
    out = []
    for g in groups:
        out.append(share(rs, lambda r, g=g: col(r, ci).startswith(g)))
    return out

def checked(rs, ci):
    return share(rs, lambda r: col(r, ci) != "")

def any_checked(rs, cis):
    return share(rs, lambda r: any(col(r, c) != "" for c in cis))

def ceil10(v, floor):
    return max(floor, int(math.ceil(v / 10.0) * 10))

def hrows(items, rs, floor, minv=0):
    """items: (label, column index, optional colour). Sorted descending."""
    rr = [{"label": l, "v": checked(rs, ci), **({"c": c} if c else {})} for l, ci, c in items]
    return rr, ceil10(max([x["v"] for x in rr] + [0]), floor)

# ---------------------------------------------------------------- charts
def ready(r): return col(r, 18) in ("Moderately ready", "Very ready", "Completely ready")
def auto_feeds(r): return col(r, 112).startswith(("Fully automated", "Mostly automated"))
def conf_ai(r): return col(r, 30).startswith(("Very confident", "Completely confident"))
def agentic_any(r): return col(r, 39).startswith(("Yes", "No — but it's on our roadmap"))
def agentic_done(r): return col(r, 39).startswith("Yes — we've already made changes")
def aeo_any(r): return col(r, 38).startswith("Yes")
def aeo_formal(r): return col(r, 38).startswith("Yes — we have a formal")
def lead_aligned(r): return col(r, 20).startswith(("Fully aligned", "Mostly aligned"))
def lead_full(r): return col(r, 20).startswith("Fully aligned")
def data_conf(r): return col(r, 110) in ("Very confident", "Completely confident")
def audit_sched(r): return col(r, 114).startswith("Yes — we conduct regular")
def uses_ai(r): return col(r, 21) == "" and any(col(r, c) for c in range(22, 30)) or any(col(r, c) for c in range(22, 30))

CHANNELS = [("Own website", 55), ("Amazon", 56), ("Google Shopping", 57), ("Meta", 58),
            ("TikTok Shop", 59), ("Retail media networks", 60), ("B2B / wholesale portal", 61),
            ("Regional marketplaces", 62)]
GROWN = ("Grown slightly", "Grown significantly")
# display order, as in the published report
CHANNEL_ORDER = [("Own website", 55), ("Meta", 58), ("Google Shopping", 57), ("B2B / wholesale portal", 61),
                 ("Regional marketplaces", 62), ("Retail media networks", 60), ("Amazon", 56), ("TikTok Shop", 59)]

def trust_row(rs, ci):
    hm = share(rs, lambda r: col(r, ci) in ("High trust", "Moderate trust"))
    lo = share(rs, lambda r: col(r, ci) == "Low trust")
    na = round(100 - hm - lo, 1)
    return [hm, lo, na]

def compute(rs):
    n = len(rs)
    F = {}
    F["gap"] = {"type": "dumbbell", "rows": [
        {"theme": "Growth readiness", "hi": [share(rs, ready), "feel ready to grow"], "lo": [share(rs, auto_feeds), "run mostly or fully automated feeds"]},
        {"theme": "AI and product data", "hi": [any_checked(rs, range(22, 30)), "use AI somewhere"], "lo": [share(rs, conf_ai), "are confident their data meets AI targeting needs"]},
        {"theme": "Agentic shopping", "hi": [share(rs, agentic_any), "are planning, researching or acting"], "lo": [share(rs, agentic_done), "have made real changes"]},
        {"theme": "AI search", "hi": [share(rs, aeo_any), "are optimizing for AI search in some way"], "lo": [share(rs, aeo_formal), "have a formal AEO/GEO strategy"]},
        {"theme": "Leadership", "hi": [share(rs, lead_aligned), "say leadership is aligned"], "lo": [share(rs, lead_full), "have dedicated budget and ownership"]},
        {"theme": "Product data quality", "hi": [share(rs, data_conf), "are very or completely confident in their data"], "lo": [share(rs, audit_sched), "audit their feeds on a schedule"]},
    ]}
    be = [("Product content generation", 26, None), ("Feed management and optimization", 27, None),
          ("Inventory and demand forecasting", 28, None), ("Dynamic pricing", 29, "gap")]
    cf = [("Recommendations and personalization", 22, None), ("Chatbot or AI customer service", 24, None),
          ("AI-assisted site search", 23, None), ("AI-assisted checkout or payments", 25, "gap")]
    def sec(items):
        return [{"label": l, "v": checked(rs, ci), **({"c": c} if c else {})} for l, ci, c in items]
    ai_rows = ([{"group": "Back-end", "note": f"{int(100 * sum(1 for r in rs if any(col(r, c) for c in range(26, 30))) / len(rs) + 0.5) if rs else 0}% use any"}] + sec(be)
               + [{"group": "Customer-facing", "note": f"{int(100 * sum(1 for r in rs if any(col(r, c) for c in range(22, 26))) / len(rs) + 0.5) if rs else 0}% use any"}] + sec(cf)
               + [{"group": "No AI"}, {"label": "Not using AI in ecommerce", "v": checked(rs, 21), "c": "na"}])
    mx = max(x.get("v", 0) for x in ai_rows)
    F["ai"] = {"type": "hbar", "max": ceil10(mx, 60), "keys": [{"label": "AI use", "c": "say"}, {"label": "Touches price or payment", "c": "gap"}, {"label": "Not using AI", "c": "na"}], "rows": ai_rows}
    F["trust"] = {"type": "stack", "keys": [{"label": "High or moderate trust", "c": "say"}, {"label": "Low trust", "c": "gap"}, {"label": "Don't use it or don't know", "c": "na"}], "rows": [
        {"label": "AI-powered search results", "v": trust_row(rs, 32)},
        {"label": "AI product recommendations", "v": trust_row(rs, 31)},
        {"label": "AI customer service and chatbots", "v": trust_row(rs, 33)},
        {"label": "AI-assisted or agentic payments", "v": trust_row(rs, 34)},
        {"label": "AI-driven personalized pricing", "v": trust_row(rs, 35)},
    ]}
    F["ladders"] = {"type": "ladders", "items": [
        {"label": "Optimizing for AI search (AEO/GEO)", "keys": [{"label": "Never heard of it", "c": "s1"}, {"label": "Not a priority", "c": "s1"}, {"label": "On our radar", "c": "s2"}, {"label": "Experimenting informally", "c": "s3"}, {"label": "Formal strategy with time or budget", "c": "s5"}],
         "v": dist(rs, 38, ["I've never heard", "No — and it's not", "No — but it's on", "Yes — we're optimizing informally", "Yes — we have a formal"])},
        {"label": "Preparing for agentic shopping", "keys": [{"label": "Not familiar with it", "c": "s1"}, {"label": "No action taken", "c": "s1"}, {"label": "On the roadmap", "c": "s2"}, {"label": "Researching or piloting", "c": "s3"}, {"label": "Already made changes", "c": "s5"}],
         "v": dist(rs, 39, ["I'm not familiar", "No — we haven't taken", "No — but it's on our roadmap", "Yes — we're actively", "Yes — we've already"])},
    ]}
    F["organic"] = {"type": "stack", "keys": [{"label": "Increased", "c": "say"}, {"label": "No change", "c": "na"}, {"label": "Decreased", "c": "gap"}, {"label": "Don't know", "c": "hatch"}],
                    "rows": [{"v": dist(rs, 37, ["Increased", "No change", "Decreased", "I don't know"])}]}
    conf = [r for r in rs if data_conf(r)]
    def audit_v(g):
        if not g: return [0, 0, 0, 0]
        return [share(g, audit_sched), share(g, lambda r: col(r, 114).startswith("Yes — we have done")),
                share(g, lambda r: col(r, 114).startswith("No")), share(g, lambda r: col(r, 114) == "I don't know")]
    arows = [{"label": "All in this audience", "n": n, "v": audit_v(rs)}]
    if len(conf) >= 5:
        arows.append({"label": "Very or completely confident in their product data", "n": len(conf), "v": audit_v(conf)})
    F["audit"] = {"type": "stack", "keys": [{"label": "Audit on a schedule", "c": "s4"}, {"label": "Audited, not regularly", "c": "s2"}, {"label": "Never audited", "c": "gap"}, {"label": "Don't know", "c": "na"}], "rows": arows}
    F["feeds"] = {"type": "stack", "keys": [{"label": "Entirely manual", "c": "d1"}, {"label": "Mostly manual", "c": "d2"}, {"label": "Partially automated", "c": "d3"}, {"label": "Mostly automated", "c": "d4"}, {"label": "Fully automated", "c": "d5"}],
                  "rows": [{"v": dist(rs, 112, ["Entirely manually", "Mostly manual", "Partially automated", "Mostly automated", "Fully automated"])}]}
    hv = dist(rs, 113, ["Less than 2", "2–5", "6–10", "11–20", "More than 20", "I don't know"])
    F["hours"] = {"type": "cols", "max": ceil10(max(hv), 30), "keys": [{"label": "Under a full day", "c": "say"}, {"label": "11+ hours a week", "c": "gap"}, {"label": "Don't know", "c": "na"}],
                  "rows": [{"label": l, "v": v, **({"c": c} if c else {})} for (l, c), v in zip([("Under 2", None), ("2–5", None), ("6–10", None), ("11–20", "gap"), ("20+", "gap"), ("Don't know", "na")], hv)]}
    cc = [sum(1 for _, ci in CHANNELS if col(r, ci) not in ("", "Not active on this channel")) for r in rs]
    cdist = [pct(sum(1 for c in cc if c == k), n) for k in range(9)]
    four = round(sum(cdist[4:]))
    F["chancount"] = {"type": "cols", "max": ceil10(max(cdist), 25), "keys": [{"label": f"Four or more channels ({four}%)", "c": "say"}, {"label": "Three or fewer", "c": "na"}],
                      "rows": [{"label": str(k), "v": cdist[k], **({"c": "na"} if k < 4 else {})} for k in range(9)]}
    chrows = []
    for label, ci in CHANNEL_ORDER:
        act = [r for r in rs if col(r, ci) not in ("", "Not active on this channel")]
        chrows.append({"label": label, "a": pct(len(act), n), "b": share(act, lambda r, ci=ci: col(r, ci) in GROWN) if act else 0.0})
    F["channels"] = {"type": "sm2", "cols": ["Active on the channel", "Grew revenue there"], "rows": chrows}
    av = dist(rs, 63, ["Below 50", "50–60", "61–70", "71–80", "Above 80", "I don't know"])
    F["abandon"] = {"type": "hbar", "max": ceil10(max(av), 50), "keys": [{"label": "Abandonment rate", "c": "say"}, {"label": "Not tracked", "c": "gap"}],
                    "rows": [{"label": l, "v": v, **({"c": "gap"} if l.startswith("Don't") else {})} for l, v in zip(["Below 50%", "50–60%", "61–70%", "71–80%", "Above 80%", "Don't know or don't track"], av)]}
    r_, m_ = hrows([("Poor mobile checkout", 70, None), ("Complex or lengthy checkout flow", 67, None), ("No buy now, pay later option", 71, None),
                    ("Limited B2B payment options", 68, None), ("Missing local payment methods", 66, None), ("B2B approval chain friction", 69, None),
                    ("Cross-border payment and currency limits", 72, None), ("None, checkout performs well", 65, "na")], rs, 40)
    F["checkout"] = {"type": "hbar", "max": m_, "rows": r_}
    iv = dist(rs, 100, ["No / Not sure", "Yes — slightly", "Yes — moderately", "Yes — very", "Yes — extremely"])
    F["integ"] = {"type": "stack", "keys": [{"label": "No or not sure", "c": "v0"}, {"label": "Yes, slightly", "c": "v1"}, {"label": "Yes, moderately", "c": "v2"}, {"label": "Yes, very", "c": "v3"}, {"label": "Yes, extremely", "c": "v4"}],
                  "rows": [{"v": iv}]}
    r_, m_ = hrows([("Data migration", 101, None), ("Integrations and compatibility", 103, None), ("Budget and hidden costs", 107, None), ("SEO and organic traffic", 102, None),
                    ("Timeline and project management", 106, None), ("Team training and adoption", 105, None), ("Design or theme rebuild", 104, None), ("Vendor or agency management", 108, None)], rs, 80)
    F["migration"] = {"type": "hbar", "max": m_, "rows": r_}
    lv = dist(rs, 20, ["Fully aligned", "Mostly aligned", "Somewhat aligned", "Not aligned"])
    F["lead"] = {"type": "stack", "keys": [{"label": "Fully aligned, with budget and ownership", "c": "say"}, {"label": "Mostly aligned, investment lags", "c": "gap"}, {"label": "Somewhat aligned", "c": "s2"}, {"label": "Not aligned", "c": "na"}],
                 "rows": [{"v": lv}]}
    r_, m_ = hrows([("Paid social", 42, None), ("AI personalization and recommendations", 45, None), ("Google Shopping / Performance Max", 43, None),
                    ("Product data and feed management", 48, "gap"), ("Retail media", 41, None), ("Checkout and payment optimization", 46, None), ("Marketplace expansion", 44, None),
                    ("International expansion", 50, None), ("Returns and logistics", 47, None), ("Headless or composable architecture", 49, None)], rs, 60)
    F["invest"] = {"type": "hbar", "max": m_, "keys": [{"label": "Planned increase", "c": "say"}, {"label": "Product data and feeds", "c": "gap"}], "rows": r_}
    return F

CARDS = [
    ("gap", "Ready vs. really ready", "Stated readiness against what teams have in place. Each row pairs a confidence measure with a foundation measure.", "Readiness, AI, agentic, AEO, leadership and data-quality questions", True),
    ("ai", "Where AI is deployed today", "Share of brands using AI in each area of ecommerce.", "“Where is AI currently deployed in your ecommerce operations?” Multiple answers allowed.", False),
    ("trust", "How much customers trust AI-driven experiences", "As rated by respondents, by AI application.", "“How much do you think your customers trust AI-driven experiences in the following areas?”", False),
    ("ladders", "AI search and agentic shopping", "How far along teams are.", "AEO/GEO and agentic shopping questions.", False),
    ("organic", "Organic search traffic since AI Overviews", "Change reported since AI Overviews and AI Mode rolled out.", "“Have you seen your organic search traffic change since AI Overviews/AI Mode rolled out?”", False),
    ("audit", "Product feed audits", "Has the team ever audited feed quality across channels?", "“Has your organization ever conducted a formal audit of your product feed quality?”", False),
    ("feeds", "How product feeds are managed", "From manual spreadsheets to AI-driven feed management.", "“How are you currently managing product feed updates and channel distribution?”", False),
    ("hours", "Hours a week on manual product data tasks", "Per team, per week.", "“Approximately how many hours per week does your team spend on manual product data tasks?”", False),
    ("chancount", "Number of active sales channels", "Count of channels (of eight) where the brand is active.", "“How has your revenue changed across each channel over the past 12 months?” A channel counts as active unless marked “Not active.”", False),
    ("channels", "Channel presence and revenue growth", "Share active on each channel, and of those, the share that grew revenue.", "Channel revenue change question. Growth is “grown slightly” or “grown significantly,” among brands active on the channel.", False),
    ("abandon", "Checkout abandonment rate", "Reported rate, and the share who don't track it.", "“What is your current checkout abandonment rate?”", False),
    ("checkout", "What limits checkout performance", "Factors most limiting checkout and payments.", "“Which of the following checkout and payment factors are most limiting …?” Multiple answers allowed.", False),
    ("integ", "Integration failures that hit sales or operations", "In the past 12 months.", "“In the past 12 months, has an integration failure affected your sales or operations?”", False),
    ("migration", "Biggest worries when migrating platforms", "What leaders expect to be hardest.", "“When considering migrating to a new ecommerce platform, what would you expect to be the biggest challenges?” Multiple answers allowed.", False),
    ("lead", "Leadership alignment on ecommerce infrastructure", "How aligned leadership is on the commercial impact.", "“How aligned is your leadership on the commercial impact of ecommerce infrastructure?”", False),
    ("invest", "Where brands plan to invest more", "Planned increases over the next 12 months.", "“Where are you planning to increase investment over the next 12 months?” Multiple answers allowed.", False),
]
# ---------------------------------------------------------------- respondent-level data for the page
# Only answer choices needed for the charts and the three audience fields are embedded.
# No names, emails, IP addresses or free-text answers leave the CSV.
NEEDED = sorted(set([18, 20, 37, 38, 39, 63, 100, 110, 112, 113, 114]
                    + list(range(21, 36)) + list(range(41, 51)) + list(range(55, 63))
                    + list(range(65, 73)) + list(range(101, 109))))
opts, pos, mat = {}, {}, []
for p, ci in enumerate(NEEDED):
    vals = sorted({col(r, ci) for r in rows if col(r, ci)})
    opts[str(ci)] = vals
    pos[str(ci)] = p
for r in rows:
    row = []
    for ci in NEEDED:
        v = col(r, ci)
        row.append(opts[str(ci)].index(v) if v else -1)
    mat.append(row)
seg_codes = [[next(k for k, s in enumerate(segs) if s[2](r)) for _, _, segs in DIMS] for r in rows]
D = {"opts": opts, "pos": pos, "rows": mat, "seg": seg_codes,
     "dims": [{"key": k, "label": l, "segs": [{"key": s[0], "label": s[1]} for s in segs]} for k, l, segs in DIMS]}

# ---------------------------------------------------------------- tests
# 1) All-respondent numbers must equal the published report.
f = compute(rows)
pubgap = [75.2, 13.5, 90.1, 11.3, 73.8, 9.2, 63.8, 17.7, 72.3, 31.9, 27.7, 12.8]
got = [x for r in f["gap"]["rows"] for x in (r["hi"][0], r["lo"][0])]
checks = {
    "gap": (got, pubgap),
    "trust search": (f["trust"]["rows"][0]["v"][0], 80.9), "trust payments hi": (f["trust"]["rows"][3]["v"][0], 36.9),
    "feeds": (f["feeds"]["rows"][0]["v"], [17.7, 21.3, 47.5, 11.3, 2.1]), "lead": (f["lead"]["rows"][0]["v"], [31.9, 40.4, 27.0, 0.7]),
    "organic": (f["organic"]["rows"][0]["v"], [27.7, 27.7, 24.8, 19.9]), "integ": (f["integ"]["rows"][0]["v"], [46.1, 22.0, 19.9, 9.9, 2.1]),
    "audit": (f["audit"]["rows"][0]["v"], [12.8, 37.6, 41.1, 8.5]), "abandon": (f["abandon"]["rows"][0]["v"], 43.3),
    "hours": ([r["v"] for r in f["hours"]["rows"]], [17.0, 27.7, 26.2, 13.5, 9.2, 6.4]),
    "own site": (f["channels"]["rows"][0]["a"], 97.2), "tiktok b": ([r for r in f["channels"]["rows"] if r["label"] == "TikTok Shop"][0]["b"], 67.2),
    "ai content": ([r for r in f["ai"]["rows"] if r.get("label") == "Product content generation"][0]["v"], 52.5),
}
def close(a, b):
    if isinstance(a, list): return len(a) == len(b) and all(abs(x - y) <= 0.15 for x, y in zip(a, b))
    return abs(a - b) <= 0.15
import re as _re
for _k in ["ai", "checkout", "invest", "migration", "abandon", "hours"]:
    _m = _re.search(r"\n  " + _k + r":\{type.*?\]\}", src, _re.S).group(0)
    _pub = [(l, float(v)) for l, v in _re.findall(r'label:"([^"]+)",v:([\d.]+)', _m)]
    _mine = [(r["label"], r["v"]) for r in f[_k]["rows"] if "label" in r]
    checks["rows " + _k] = ([v for _, v in _mine], [v for _, v in _pub])
    if [l for l, _ in _mine] != [l for l, _ in _pub]:
        print("Label/order differs from the report in", _k, [l for l, _ in _mine], [l for l, _ in _pub]); sys.exit(1)
_m = _re.search(r"\n  channels:\{type.*?\]\}", src, _re.S).group(0)
_pub = _re.findall(r'label:"([^"]+)",a:([\d.]+),b:([\d.]+)', _m)
if [l for l, _, _ in _pub] != [r["label"] for r in f["channels"]["rows"]]:
    print("Channel order differs from the report"); sys.exit(1)
checks["rows channels"] = ([x for r in f["channels"]["rows"] for x in (r["a"], r["b"])], [float(x) for _, a, b in _pub for x in (a, b)])
fails = [k for k, (a, b) in checks.items() if not close(a, b)]
if fails:
    print("MISMATCH vs published report:", fails); sys.exit(1)
print("All-respondent numbers match the published report on", len(checks), "checks.")

# 2) The browser-side code (explorer_compute.js) must agree with the Python oracle on many audiences.
import itertools, subprocess, tempfile
COMBOS = [{}] + [{d[0]: {s[0]}} for d in DIMS for s in d[2]] + [
    {"size": {"small", "mid"}, "region": {"amer"}}, {"size": {"large"}, "region": {"emea", "apac"}, "model": {"b2b"}},
    {"region": {"emea", "apac"}}, {"size": {"mid", "large"}, "model": {"other"}}, {"size": {"small"}, "region": {"apac"}, "model": {"b2b"}}]
def members(sel):
    return [i for i, c in enumerate(seg_codes) if all((not sel.get(d[0])) or d[2][c[k]][0] in sel[d[0]] for k, d in enumerate(DIMS))]
oracle = [{"idx": members(sel)} for sel in COMBOS]
for o in oracle:
    o["out"] = compute([rows[i] for i in o["idx"]]) if len(o["idx"]) else None
tmp = Path(tempfile.mkdtemp())
(tmp / "d.json").write_text(json.dumps({"D": D, "oracle": oracle}, ensure_ascii=False))
(tmp / "t.js").write_text(r"""
const mk=require(process.argv[2]);const {D,oracle}=JSON.parse(require('fs').readFileSync(process.argv[3],'utf8'));
const compute=mk(D);let bad=0;
function eq(a,b,p){if(typeof a==='number'&&typeof b==='number'){if(Math.abs(a-b)>0.11){bad++;if(bad<8)console.log('num',p,a,b);}return;}
 if(Array.isArray(a)&&Array.isArray(b)){if(a.length!==b.length){bad++;console.log('len',p);return;}a.forEach((x,i)=>eq(x,b[i],p+'['+i+']'));return;}
 if(a&&b&&typeof a==='object'){const ka=Object.keys(a).sort(),kb=Object.keys(b).sort();if(ka.join()!==kb.join()){bad++;console.log('keys',p,ka,kb);return;}ka.forEach(k=>eq(a[k],b[k],p+'.'+k));return;}
 if(a!==b){bad++;if(bad<8)console.log('val',p,a,b);}}
oracle.forEach((o,k)=>{if(!o.out)return;const rs=o.idx.map(i=>D.rows[i]);eq(compute(rs),o.out,'combo'+k);});
console.log(bad?('JS vs Python: '+bad+' differences'):('JS matches Python on '+oracle.length+' audience combinations'));process.exit(bad?1:0);
""")
res = subprocess.run(["node", str(tmp / "t.js"), str(here / "explorer_compute.js"), str(tmp / "d.json")], capture_output=True, text=True)
print(res.stdout.strip() or res.stderr.strip())
if res.returncode != 0: sys.exit(1)

# ---------------------------------------------------------------- page
style = src.split("<style>", 1)[1].split("</style>", 1)[0]
helpers = "const $=" + src.split('const $=', 1)[1].split("/* ---------------- settings", 1)[0]
renderers = "/* ---------------- renderers" + src.split("/* ---------------- renderers", 1)[1].split("const R={hbar,stack,cols,dumbbell,sm2,ladders,units,waffle};", 1)[0] \
    + "const R={hbar,stack,cols,dumbbell,sm2,ladders,units,waffle};"
_z = 'if(x<=0)return"";const k=keys[i];const show=x>=7;return `<span class="seg c-${k.c}${x<16?" sm":""}"'
assert _z in renderers, "stackRow changed in report.html: update the explorer's zero-segment patch"
renderers = renderers.replace(_z, 'const k=keys[i];const show=x>=7;return `<span class="seg c-${k.c}${x<16?" sm":""}${x<=0?" z":""}"')
header = "<header class=\"top\">" + src.split('<header class="top">', 1)[1].split("<nav", 1)[0] + "\n" \
    + "<nav class=\"nav\" aria-label=\"Page\"><a href=\"index.html\">Full report</a></nav>\n" \
    + "<button" + src.split("</nav>", 1)[1].split("<button", 1)[1].split("</header>", 1)[0] + "</header>"
early = src.split("<meta charset=\"utf-8\">\n", 1)[1].split("<meta name=\"viewport\"", 1)[0]
compute_js = (here / "explorer_compute.js").read_text(encoding="utf-8").replace('if(typeof module!=="undefined")module.exports=makeCompute;\n', "")

cards = "\n".join(
    f'''    <figure class="fig xcard{' xwide' if wide else ''}" id="c-{k}"><figcaption>{t}<span class="xsub">{sub}</span></figcaption>
      <div class="chart" data-fig="{k}" data-plain></div>
      <p class="src">{q} <span class="xbase"></span></p></figure>'''
    for k, t, sub, q, wide in CARDS)

CSS_X = """
.xhero{padding:clamp(28px,5vw,56px) 0 8px}
.xhero h1{font-family:var(--f-display);font-weight:500;font-size:clamp(30px,4.4vw,52px);line-height:1.08;letter-spacing:-0.02em;margin:10px 0 14px;max-width:18ch}
.xhero p{margin:0;max-width:62ch;color:var(--ink-2);font-size:17px}
.xlayout{display:grid;grid-template-columns:minmax(0,1fr);gap:20px;padding:24px 0 260px;align-items:start}
@media (min-width:1040px){.xlayout{grid-template-columns:minmax(0,1fr) 280px;gap:28px}}
.xgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,480px),1fr));gap:20px;min-width:0}
.xwide{grid-column:1/-1}
.xcard{align-content:start}
.xsub{display:block;margin-top:4px;font-family:var(--f-body);font-weight:400;font-size:15px;color:var(--ink-3);line-height:1.45}
.xcard .src{margin:0;font-size:13px;line-height:1.5;color:var(--ink-3)}
.xbase{display:inline-block;font-weight:600;color:var(--ink-2);margin-left:2px}
.xempty{padding:36px 8px;text-align:center;color:var(--ink-3);font-size:15px}
.xlow{display:inline-block;background:var(--hl);color:var(--hl-ink);padding:1px 8px;border-radius:999px;font-size:12px;font-weight:600;line-height:1.5}
/* population panel */
.xpop{background:var(--surface);border:1px solid var(--line);border-radius:var(--r-md);padding:20px;display:grid;gap:14px;min-width:0}
@media (min-width:1040px){.xpop{position:sticky;top:calc(88px + env(safe-area-inset-top,0px));max-height:calc(100vh - 250px);overflow:auto}}
@media (max-width:1039px){.xpop{order:-1;position:sticky;top:calc(68px + env(safe-area-inset-top,0px));z-index:15;padding:10px 14px;grid-template-columns:auto 1fr;align-items:center;gap:4px 14px;border-radius:0 0 var(--r-md) var(--r-md);margin:0 calc(-1*max(16px,env(safe-area-inset-left,0px)))}.xpop .pb,.xpop .pr,.xpop .pk{display:none}}
.xpop .pk{font-family:var(--f-display);font-weight:500;font-size:13px;letter-spacing:.06em;text-transform:uppercase;color:var(--accent)}
.xpop .pbig{font-family:var(--f-display);font-weight:500;font-size:56px;line-height:1;letter-spacing:-0.03em;color:var(--ink)}
.xpop .pof{font-size:14px;color:var(--ink-3);margin-top:4px}
.xpop .pdesc{font-size:14px;line-height:1.45;color:var(--ink-2)}
.xpop .pb{display:grid;gap:12px}
.xpop .pb h4{margin:0 0 6px;font-family:var(--f-display);font-weight:500;font-size:12px;letter-spacing:.06em;text-transform:uppercase;color:var(--ink-3)}
.xpop .pbr{display:grid;grid-template-columns:minmax(0,1fr) 38px;gap:2px 8px;align-items:center;font-size:13.5px;color:var(--ink-2)}
.xpop .pbr + .pbr{margin-top:6px}
.xpop .pbr .t{grid-column:1/-1;height:6px;border-radius:4px;background:var(--tint);overflow:hidden}
.xpop .pbr .t i{display:block;height:100%;background:var(--accent);border-radius:4px;transition:width .25s}
.xpop .pbr b{font-weight:600;color:var(--ink);text-align:right;font-variant-numeric:tabular-nums}
.xreset{font:inherit;font-size:13px;font-weight:500;border:1px solid var(--line-2);background:transparent;color:var(--ink-2);border-radius:999px;padding:7px 14px;cursor:pointer;justify-self:start}
.xreset:hover{border-color:var(--ink);color:var(--ink)}
.xreset[disabled]{opacity:.4;cursor:default;border-color:var(--line-2)}
/* fixed audience selector */
.xsel{position:fixed;left:50%;bottom:max(14px,env(safe-area-inset-bottom,0px));transform:translateX(-50%);z-index:30;width:max-content;max-width:calc(100vw - 20px);
  background:var(--surface);border:1px solid var(--line-2);border-radius:20px;box-shadow:0 10px 34px rgba(23,2,69,.18);padding:8px 10px;display:grid;gap:2px}
.xsel-row{display:flex;align-items:center;gap:4px;overflow-x:auto;scrollbar-width:none}
.xsel-row::-webkit-scrollbar{display:none}
.xsel-lab{flex:0 0 58px;font-family:var(--f-display);font-weight:500;font-size:11.5px;letter-spacing:.06em;text-transform:uppercase;color:var(--ink-3)}
.xsel button.chip{font:inherit;font-family:var(--f-display);font-weight:500;font-size:14px;line-height:1;white-space:nowrap;border:1px solid transparent;background:transparent;color:var(--ink-2);padding:9px 13px;border-radius:999px;cursor:pointer;display:inline-flex;align-items:center;gap:7px}
.xsel button.chip:hover{background:var(--tint);color:var(--ink)}
.xsel button.chip[aria-pressed="true"]{background:var(--accent);color:var(--on-accent)}
.xsel button.chip:focus-visible{outline:2px solid var(--focus);outline-offset:2px}
.xsel button.chip .n{font-weight:400;opacity:.75;font-size:12.5px;font-variant-numeric:tabular-nums}
.xsel button.chip.zero{opacity:.45}
@media (max-width:520px){.xsel{padding:6px 8px}.xsel-lab{flex-basis:46px;font-size:10.5px}.xsel button.chip{padding:8px 9px;font-size:13px;gap:5px}}
@media (max-width:1039px){.xpop .pb,.xpop .pr,.xpop .pk{display:none}.xpop .pbig{font-size:34px}.xpop .pof{margin:0;font-size:13px}.xpop .pdesc{font-size:13px;grid-column:1/-1}}
/* audience changes: bars, segments and dots move to their new values */
.xcard{--xe:cubic-bezier(.22,.8,.26,1);--xd:.6s}
.xcard .hb-bar{transition:width var(--xd) var(--xe)}
.xcard .st-bar{border-radius:4px;overflow:hidden}
.xcard .seg{border-radius:0!important;transition:flex-grow var(--xd) var(--xe)}
.xcard .seg.z{min-width:0;margin-left:-2px}
.xcard .col-bar{transition:height var(--xd) var(--xe)}
.xcard .db-line{transition:left var(--xd) var(--xe),width var(--xd) var(--xe)}
.xcard .db-dot,.xcard .db-val{transition:left var(--xd) var(--xe)}
.xpop .pbr .t i{transition:width var(--xd,.6s) cubic-bezier(.22,.8,.26,1)}
.xcard .chart.swap{opacity:0;transition:opacity .15s}
.xcard .chart.swap-in{transition:opacity .25s}
@media (prefers-reduced-motion:reduce){.xcard *,.xpop *{transition:none!important}}
"""

JS_X = r"""
const CHIP={small:"Small",b2b:"B2B vertical",other:"Other verticals"};
const LOW=30,MIN=5,TOTAL=DATA.rows.length;
const compute=makeCompute(DATA);
const SEL=$("#xsel"),POP=$("#xpop");
const state={};DATA.dims.forEach(d=>state[d.key]=[]);
try{const s=JSON.parse(localStorage.getItem("gap-explorer2")||"null");if(s)DATA.dims.forEach(d=>{if(Array.isArray(s[d.key]))state[d.key]=s[d.key].filter(k=>d.segs.some(x=>x.key===k));});}catch(e){}
const inSel=(codes,except)=>DATA.dims.every((d,k)=>d.key===except||!state[d.key].length||state[d.key].includes(d.segs[codes[k]].key));
const members=except=>{const out=[];DATA.seg.forEach((c,i)=>{if(inSel(c,except))out.push(i);});return out;};
const isActive=()=>DATA.dims.some(d=>state[d.key].length);
function paintSel(){
  patch(SEL,DATA.dims.map(d=>{
    const base=members(d.key);
    return `<div class="xsel-row" role="group" aria-label="${esc(d.label)}"><span class="xsel-lab">${esc(d.short)}</span>${d.segs.map((s,j)=>{
      const n=base.filter(i=>DATA.seg[i][DATA.dims.indexOf(d)]===j).length;
      return `<button type="button" class="chip${n===0?" zero":""}" data-d="${d.key}" data-s="${s.key}" aria-pressed="${state[d.key].includes(s.key)}">${esc(CHIP[s.key]||s.label)} <span class="n">${n}</span></button>`;}).join("")}</div>`;
  }).join(""));
}
function describe(){
  const bits=DATA.dims.map(d=>{const ks=state[d.key];if(!ks.length)return null;return ks.map(k=>d.segs.find(s=>s.key===k).label).join(" or ");}).filter(Boolean);
  return bits.length?bits.join(" · "):"Everyone surveyed";
}
function paintPop(idx){
  const n=idx.length,low=n<LOW&&n>=MIN,none=n<MIN;
  const flag=none?`<span class="xlow">Too few to chart</span>`:low?`<span class="xlow">Small base: read with care</span>`:"";
  const breakdown=DATA.dims.map((d,k)=>`<div><h4>${esc(d.label)}</h4>${d.segs.map((s,j)=>{const c=idx.filter(i=>DATA.seg[i][k]===j).length;return `<div class="pbr"><span>${esc(s.label)}</span><b>${c}</b><span class="t"><i style="width:${n?c/n*100:0}%"></i></span></div>`;}).join("")}</div>`).join("");
  patch(POP,`<div class="pk">Audience</div><div><div class="pbig" aria-live="polite">${n}</div><div class="pof">of ${TOTAL} respondents (${Math.round(n/TOTAL*100)}%)</div></div>
    <div class="pdesc">${esc(describe())}${flag?`<div style="margin-top:8px">${flag}</div>`:""}</div>
    <div class="pb">${breakdown}</div><button type="button" class="xreset pr" ${isActive()?"":"disabled"}>Reset to everyone</button>`);
}
const MOTION=!(window.matchMedia&&matchMedia("(prefers-reduced-motion: reduce)").matches);
const DUR=600,ease=t=>1-Math.pow(1-t,3);
const NUM=/^([^0-9]*?)(\d+(?:\.\d+)?)(.*)$/s;
function tween(node,from,to){
  const a=NUM.exec(from),b=NUM.exec(to);
  if(!MOTION||document.hidden||!a||!b||a[1]!==b[1]||a[3]!==b[3]||a[2]===b[2]){node._tw=(node._tw||0)+1;node.data=to;return;}
  const x0=+a[2],x1=+b[2],dp=(b[2].split(".")[1]||"").length,t0=performance.now(),id=(node._tw||0)+1;node._tw=id;
  const step=now=>{if(node._tw!==id)return;const t=Math.min(1,(now-t0)/DUR);node.data=b[1]+(x0+(x1-x0)*ease(t)).toFixed(dp)+b[3];if(t<1)requestAnimationFrame(step);};
  requestAnimationFrame(step);
  setTimeout(()=>{if(node._tw===id){node._tw++;node.data=to;}},DUR+80); /* lands on the final value even if frames are throttled */
}
const sameNode=(x,y)=>x.nodeType===y.nodeType&&(x.nodeType!==1||(x.tagName===y.tagName&&x.classList[0]===y.classList[0]));
function morph(a,b,root){
  if(a.nodeType===1&&!root){
    for(const at of Array.from(a.attributes))if(!b.hasAttribute(at.name))a.removeAttribute(at.name);
    for(const at of Array.from(b.attributes))if(a.getAttribute(at.name)!==at.value)a.setAttribute(at.name,at.value);
  }
  const ac=Array.from(a.childNodes),bc=Array.from(b.childNodes);
  if(ac.length!==bc.length||ac.some((n,i)=>!sameNode(n,bc[i]))){a.replaceChildren(...bc);return;}
  ac.forEach((n,i)=>{const m=bc[i];if(n.nodeType===3){if(n.data!==m.data)tween(n,n.data,m.data);}else if(n.nodeType===1)morph(n,m);});
}
function patch(el,html){const t=document.createElement(el.tagName);t.innerHTML=html;morph(el,t,true);} /* children only: the container keeps its own attributes */
function renderAll(animate){
  const idx=members(null),n=idx.length;
  paintPop(idx);
  const fig=n>=MIN?compute(idx.map(i=>DATA.rows[i])):null;
  const low=n<LOW;
  $$("[data-fig]").forEach(el=>{
    const html=fig?R[fig[el.dataset.fig].type](fig[el.dataset.fig]):`<div class="xempty">Only ${n} respondent${n===1?"":"s"} match this audience, too few to chart. Widen the audience to see this figure.</div>`;
    const wasEmpty=!!el.querySelector(".xempty"),isEmpty=!fig;
    if(!animate)el.innerHTML=html;
    else if(wasEmpty!==isEmpty){el.classList.add("swap");setTimeout(()=>{el.innerHTML=html;el.classList.remove("swap");el.classList.add("swap-in");setTimeout(()=>el.classList.remove("swap-in"),260);},150);}
    else patch(el,html);
    const b=$(".xbase",el.closest("figure"));
    if(b)patch(b,`Base: ${esc(isActive()?describe():"all respondents")} (n=${n}).${fig&&low?' <span class="xlow">Small base</span>':""}`);
  });
}
function update(animate){paintSel();renderAll(animate);try{localStorage.setItem("gap-explorer2",JSON.stringify(state));}catch(e){}}
SEL.addEventListener("click",e=>{
  const b=e.target.closest("button.chip");if(!b)return;
  const d=DATA.dims.find(x=>x.key===b.dataset.d),cur=state[d.key],k=b.dataset.s;
  state[d.key]=cur.includes(k)?cur.filter(x=>x!==k):cur.concat(k);
  if(state[d.key].length===d.segs.length)state[d.key]=[]; /* every option picked = no filter */
  update(true);
});
POP.addEventListener("click",e=>{if(e.target.closest(".xreset")){DATA.dims.forEach(d=>state[d.key]=[]);update(true);}});
update(false);
"""

page = f"""<!doctype html>
<!-- GENERATED by src/build_explorer.py from the survey CSV, src/explorer_compute.js and src/report.html. Edit those, not this file. -->
<html lang="en">
<head>
<meta charset="utf-8">
{early}<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>Commerce Gap Report 2026 · Audience explorer</title>
<meta name="robots" content="noindex">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=DM+Sans:ital,opsz,wght@0,9..40,400;0,9..40,500;0,9..40,600;1,9..40,400&display=swap">
<style>{style}{CSS_X}</style>
</head>
<body>
{header}
<main id="top">
  <section class="xhero"><div class="wrap">
    <div class="eyebrow">The Commerce Gap Report 2026 · Audience explorer</div>
    <h1>The data, by audience.</h1>
    <p>Every chart from the report, without the commentary. Combine any company sizes, regions and business types at the bottom of the screen. The audience panel shows how many respondents you're looking at. Survey of 141 senior ecommerce decision-makers, fielded Sept 15–Oct 29, 2026.</p>
  </div></section>
  <div class="wrap xlayout">
    <div class="xgrid">
{cards}
    </div>
    <aside class="xpop" id="xpop" aria-label="Respondents in this audience"></aside>
  </div>
</main>
<div class="xsel" id="xsel" role="group" aria-label="Choose an audience. Pick several options to combine them."></div>
<div id="tip" role="tooltip"></div>
<script>
(function(){{
"use strict";
{helpers}
{renderers}
{compute_js}
const DATA={json.dumps(D, ensure_ascii=False, separators=(",", ":"))};
DATA.dims.forEach(d=>d.short={{size:"Size",region:"Region",model:"Type"}}[d.key]);
{JS_X}
const tip=$("#tip");
document.addEventListener("pointermove",e=>{{
  if(e.pointerType==="touch")return;
  const t=e.target.closest&&e.target.closest("[data-tip]");
  if(!t){{tip.classList.remove("on");return;}}
  tip.textContent=t.dataset.tip;
  const w=tip.offsetWidth,h=tip.offsetHeight;
  let x=e.clientX+14,y=e.clientY-h-12;
  if(x+w>innerWidth-8)x=e.clientX-w-14;
  if(y<8)y=e.clientY+18;
  tip.style.left=x+"px";tip.style.top=y+"px";tip.classList.add("on");
}});
const themeBtn=$("#themeBtn");
const curTheme=()=>document.documentElement.dataset.theme||"light";
function paintTheme(){{const d=curTheme()==="dark";themeBtn.classList.toggle("is-dark",d);themeBtn.setAttribute("aria-checked",String(d));}}
themeBtn.addEventListener("click",()=>{{const n=curTheme()==="dark"?"light":"dark";document.documentElement.dataset.theme=n;try{{localStorage.setItem("gap-theme",n);}}catch(e){{}}try{{document.cookie="gap-theme="+n+"; max-age=31536000; path=/; SameSite=Lax";}}catch(e){{}}paintTheme();}});
paintTheme();
}})();
</script>
</body>
</html>
"""
(root / "explorer.html").write_text(page, encoding="utf-8")
print("wrote", root / "explorer.html", f"({len(page)//1024} KB)")
