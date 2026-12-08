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
    rr.sort(key=lambda x: -x["v"])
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
        return sorted([{"label": l, "v": checked(rs, ci), **({"c": c} if c else {})} for l, ci, c in items], key=lambda x: -x["v"])
    ai_rows = ([{"group": "Back-end", "note": f"{round(any_checked(rs, range(26, 30)))}% use any"}] + sec(be)
               + [{"group": "Customer-facing", "note": f"{round(any_checked(rs, range(22, 26)))}% use any"}] + sec(cf)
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
    for label, ci in CHANNELS:
        act = [r for r in rs if col(r, ci) not in ("", "Not active on this channel")]
        chrows.append({"label": label, "a": pct(len(act), n), "b": share(act, lambda r, ci=ci: col(r, ci) in GROWN) if act else 0.0})
    chrows.sort(key=lambda x: -x["a"])
    F["channels"] = {"type": "sm2", "cols": ["Active on the channel", "Grew revenue there"], "rows": chrows}
    av = dist(rs, 63, ["Below 50", "50–60", "61–70", "71–80", "Above 80", "I don't know"])
    F["abandon"] = {"type": "hbar", "max": ceil10(max(av), 50), "keys": [{"label": "Abandonment rate", "c": "say"}, {"label": "Not tracked", "c": "gap"}],
                    "rows": [{"label": l, "v": v, **({"c": "gap"} if l.startswith("Don't") else {})} for l, v in zip(["Below 50%", "50–60%", "61–70%", "71–80%", "Above 80%", "Don't know or don't track"], av)]}
    r_, m_ = hrows([("Poor mobile checkout", 70, None), ("Complex or lengthy checkout flow", 67, None), ("No buy now, pay later option", 71, None),
                    ("Limited B2B payment options", 68, None), ("Missing local payment methods", 66, None), ("B2B approval chain friction", 69, None),
                    ("Cross-border payment limits", 72, None), ("None, checkout is performing well", 65, "na")], rs, 40)
    F["checkout"] = {"type": "hbar", "max": m_, "rows": r_}
    iv = dist(rs, 100, ["No / Not sure", "Yes — slightly", "Yes — moderately", "Yes — very", "Yes — extremely"])
    F["integ"] = {"type": "stack", "keys": [{"label": "No or not sure", "c": "v0"}, {"label": "Yes, slightly", "c": "v1"}, {"label": "Yes, moderately", "c": "v2"}, {"label": "Yes, very", "c": "v3"}, {"label": "Yes, extremely", "c": "v4"}],
                  "rows": [{"v": iv}]}
    r_, m_ = hrows([("Data migration", 101, None), ("SEO and organic traffic", 102, None), ("Integrations and compatibility", 103, None), ("Design or theme rebuild", 104, None),
                    ("Team training and adoption", 105, None), ("Timeline and project management", 106, None), ("Budget and hidden costs", 107, None), ("Vendor or agency management", 108, None)], rs, 80)
    F["migration"] = {"type": "hbar", "max": m_, "rows": r_}
    lv = dist(rs, 20, ["Fully aligned", "Mostly aligned", "Somewhat aligned", "Not aligned"])
    F["lead"] = {"type": "stack", "keys": [{"label": "Fully aligned, with budget and ownership", "c": "say"}, {"label": "Mostly aligned, investment lags", "c": "gap"}, {"label": "Somewhat aligned", "c": "s2"}, {"label": "Not aligned", "c": "na"}],
                 "rows": [{"v": lv}]}
    r_, m_ = hrows([("Retail media", 41, None), ("Paid social", 42, None), ("Google Shopping / Performance Max", 43, None), ("Marketplace expansion", 44, None),
                    ("AI personalization and recommendations", 45, None), ("Checkout and payment optimization", 46, None), ("Returns and logistics", 47, None),
                    ("Product data and feed management", 48, "gap"), ("Headless / composable architecture", 49, None), ("International expansion", 50, None)], rs, 60)
    F["invest"] = {"type": "hbar", "max": m_, "keys": [{"label": "Planned increase", "c": "say"}, {"label": "Product data and feeds", "c": "gap"}], "rows": r_}
    return F

# ---------------------------------------------------------------- data
DATA = {"dims": [], "seg": {}}
DATA["seg"]["all"] = {"label": "All respondents", "n": len(rows), "fig": compute(rows)}
for dkey, dlabel, segs in DIMS:
    DATA["dims"].append({"key": dkey, "label": dlabel, "segs": [s[0] for s in segs]})
    for skey, slabel, pred in segs:
        rs = [r for r in rows if pred(r)]
        DATA["seg"][skey] = {"label": slabel, "n": len(rs), "fig": compute(rs)}

# ---------------------------------------------------------------- check against the published report (All)
pub = {
    "gap": [75.2, 13.5, 90.1, 11.3, 73.8, 9.2, 63.8, 17.7, 72.3, 31.9, 27.7, 12.8],
}
g = DATA["seg"]["all"]["fig"]["gap"]["rows"]
got = [x for r in g for x in (r["hi"][0], r["lo"][0])]
bad = [(a, b) for a, b in zip(got, pub["gap"]) if abs(a - b) > 0.15]
f = DATA["seg"]["all"]["fig"]
checks = {
    "trust search": (f["trust"]["rows"][0]["v"][0], 80.9), "trust payments hi": (f["trust"]["rows"][3]["v"][0], 36.9),
    "feeds": (f["feeds"]["rows"][0]["v"], [17.7, 21.3, 47.5, 11.3, 2.1]), "lead": (f["lead"]["rows"][0]["v"], [31.9, 40.4, 27.0, 0.7]),
    "organic": (f["organic"]["rows"][0]["v"], [27.7, 27.7, 24.8, 19.9]), "integ": (f["integ"]["rows"][0]["v"], [46.1, 22.0, 19.9, 9.9, 2.1]),
    "audit": (f["audit"]["rows"][0]["v"], [12.8, 37.6, 41.1, 8.5]), "abandon": (f["abandon"]["rows"][0 if False else 0]["v"], 43.3),
    "hours": ([r["v"] for r in f["hours"]["rows"]], [17.0, 27.7, 26.2, 13.5, 9.2, 6.4]),
    "own site": (f["channels"]["rows"][0]["a"], 97.2), "tiktok b": ([r for r in f["channels"]["rows"] if r["label"] == "TikTok Shop"][0]["b"], 67.2),
    "ai content": ([r for r in f["ai"]["rows"] if r.get("label") == "Product content generation"][0]["v"], 52.5),
}
def close(a, b):
    if isinstance(a, list): return all(abs(x - y) <= 0.15 for x, y in zip(a, b)) and len(a) == len(b)
    return abs(a - b) <= 0.15
fails = [k for k, (a, b) in checks.items() if not close(a, b)]
if bad or fails:
    print("MISMATCH vs published report:", bad, fails)
    for k in fails: print(" ", k, checks[k])
    sys.exit(1)
print("All-respondent numbers match the published report on", len(checks) + 1, "checks.")

# ---------------------------------------------------------------- page
style = src.split("<style>", 1)[1].split("</style>", 1)[0]
helpers = src.split('const $=', 1)[1].split("/* ---------------- settings", 1)[0]
helpers = "const $=" + helpers
renderers = "/* ---------------- renderers" + src.split("/* ---------------- renderers", 1)[1].split("const R={hbar,stack,cols,dumbbell,sm2,ladders,units,waffle};", 1)[0] \
    + "const R={hbar,stack,cols,dumbbell,sm2,ladders,units,waffle};"
header = "<header class=\"top\">" + src.split('<header class="top">', 1)[1].split("<nav", 1)[0] + "\n" \
    + "<nav class=\"nav\" aria-label=\"Page\"><a href=\"index.html\">Full report</a></nav>\n" \
    + "<button" + src.split("</nav>", 1)[1].split("<button", 1)[1].split("</header>", 1)[0] + "</header>"
early = src.split("<meta charset=\"utf-8\">\n", 1)[1].split("<meta name=\"viewport\"", 1)[0]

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
cards = "\n".join(
    f'''    <figure class="fig xcard{' xwide' if wide else ''}" id="c-{k}"><figcaption>{t}<span class="xsub">{sub}</span></figcaption>
      <div class="chart" data-fig="{k}" data-plain></div>
      <p class="src">{q} <span class="xbase"></span></p></figure>'''
    for k, t, sub, q, wide in CARDS)

CSS_X = """
.xhero{padding:clamp(28px,5vw,56px) 0 8px}
.xhero h1{font-family:var(--f-display);font-weight:500;font-size:clamp(30px,4.4vw,52px);line-height:1.08;letter-spacing:-0.02em;margin:10px 0 14px;max-width:18ch}
.xhero p{margin:0;max-width:62ch;color:var(--ink-2);font-size:17px}
.xgrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,520px),1fr));gap:20px;padding:28px 0 150px}
.xwide{grid-column:1/-1}
.xcard{align-content:start}
.xsub{display:block;margin-top:4px;font-family:var(--f-body);font-weight:400;font-size:15px;color:var(--ink-3);line-height:1.45}
.xcard .src{margin:0;font-size:13px;line-height:1.5;color:var(--ink-3)}
.xbase{display:inline-block;font-weight:600;color:var(--ink-2);margin-left:2px}
.xnow{display:inline-flex;align-items:center;gap:8px;margin-top:18px;padding:7px 14px;border-radius:999px;background:var(--surface);border:1px solid var(--line-2);font-size:14px;color:var(--ink-2)}
.xnow b{color:var(--ink);font-weight:600}
.xlow{display:none;color:var(--ink);background:var(--hl);color:var(--hl-ink);padding:1px 8px;border-radius:999px;font-size:12px;font-weight:600}
.xlow.on{display:inline}
/* fixed audience selector */
.xsel{position:fixed;left:50%;bottom:max(16px,env(safe-area-inset-bottom,0px));transform:translateX(-50%);z-index:30;width:max-content;max-width:calc(100vw - 24px);
  background:var(--surface);border:1px solid var(--line-2);border-radius:20px;box-shadow:0 10px 34px rgba(23,2,69,.18);padding:8px;display:grid;gap:6px;justify-items:center}
.xsel-row{display:flex;gap:4px;flex-wrap:nowrap;max-width:100%;overflow-x:auto;scrollbar-width:none}
.xsel-row::-webkit-scrollbar{display:none}
.xsel button{font:inherit;font-family:var(--f-display);font-weight:500;font-size:14px;line-height:1;white-space:nowrap;border:0;background:transparent;color:var(--ink-2);padding:10px 14px;border-radius:999px;cursor:pointer;display:inline-flex;align-items:center;gap:7px}
.xsel button:hover{background:var(--tint);color:var(--ink)}
.xsel button[aria-pressed="true"]{background:var(--accent);color:var(--on-accent)}
.xsel button:focus-visible{outline:2px solid var(--focus);outline-offset:2px}
.xsel .n{font-weight:400;opacity:.75;font-size:12.5px}
.xsel .dims button{font-size:13px;padding:7px 12px;color:var(--ink-3)}
.xsel .dims button[aria-pressed="true"]{background:var(--tint);color:var(--ink)}
.xsel .low::after{content:"";width:6px;height:6px;border-radius:50%;background:var(--gap);display:inline-block}
.xsel-row.segs[hidden]{display:none}
@media (max-width:520px){.xsel button{padding:9px 10px;font-size:13px}.xsel .dims button{padding:7px 9px;font-size:12.5px}}
.xcard .chart{transition:opacity .18s}
.xcard .chart.swap{opacity:0}
@media (prefers-reduced-motion:reduce){.xcard .chart{transition:none}}
"""

JS_X = r"""
const SEL=$("#xsel"),dimsEl=$(".dims",SEL),segsEl=$(".segs",SEL);
const state={dim:"all",seg:"all"};
try{const s=JSON.parse(localStorage.getItem("gap-explorer")||"null");if(s&&DATA.seg[s.seg]&&(s.dim==="all"||DATA.dims.some(d=>d.key===s.dim)))Object.assign(state,s);}catch(e){}
const LOW=30;
function paintSel(){
  dimsEl.innerHTML=[{key:"all",label:"All respondents"},...DATA.dims].map(d=>`<button type="button" data-dim="${d.key}" aria-pressed="${d.key===state.dim}">${esc(d.label)}</button>`).join("");
  const d=DATA.dims.find(x=>x.key===state.dim);
  segsEl.hidden=!d;
  segsEl.innerHTML=d?d.segs.map(k=>{const s=DATA.seg[k];return `<button type="button" data-seg="${k}" aria-pressed="${k===state.seg}"${s.n<LOW?` title="Small base: read with care"`:""}><span class="${s.n<LOW?"low":""}">${esc(s.label)}</span> <span class="n">n=${s.n}</span></button>`;}).join(""):"";
}
function renderAll(animate){
  const seg=DATA.seg[state.seg],low=seg.n<LOW;
  $$("[data-fig]").forEach(el=>{
    const s=seg.fig[el.dataset.fig];if(!s)return;
    const html=R[s.type](s);
    if(animate){el.classList.add("swap");setTimeout(()=>{el.innerHTML=html;el.classList.remove("swap");},140);}else el.innerHTML=html;
    const b=$(".xbase",el.closest("figure"));
    if(b)b.innerHTML=`Base: ${esc(state.seg==="all"?"all respondents":seg.label)} (n=${seg.n}).${low?' <span class="xlow on">Small base</span>':""}`;
  });
  $("#xnow").innerHTML=`Showing <b>${esc(seg.label)}</b> · n=${seg.n}${low?' · <span class="xlow on">Small base: read with care</span>':""}`;
  document.title=`Commerce Gap Report 2026 · ${seg.label}`;
}
SEL.addEventListener("click",e=>{
  const b=e.target.closest("button");if(!b)return;
  if(b.dataset.dim){const k=b.dataset.dim;if(k===state.dim)return;state.dim=k;state.seg=k==="all"?"all":DATA.dims.find(d=>d.key===k).segs[0];}
  else if(b.dataset.seg){if(b.dataset.seg===state.seg)return;state.seg=b.dataset.seg;}
  else return;
  try{localStorage.setItem("gap-explorer",JSON.stringify(state));}catch(e){}
  paintSel();renderAll(true);
});
paintSel();renderAll(false);
"""

page = f"""<!doctype html>
<!-- GENERATED by src/build_explorer.py from the survey CSV and src/report.html. Edit the scripts, not this file. -->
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
    <p>Every chart from the report, without the commentary. Pick an audience at the bottom of the screen and all figures update. Survey of 141 senior ecommerce decision-makers, fielded Sept 15–Oct 29, 2026.</p>
    <div class="xnow" id="xnow" role="status" aria-live="polite"></div>
  </div></section>
  <div class="wrap"><div class="xgrid">
{cards}
  </div></div>
</main>
<div class="xsel" id="xsel" role="group" aria-label="Choose an audience"><div class="xsel-row dims"></div><div class="xsel-row segs"></div></div>
<div id="tip" role="tooltip"></div>
<script>
(function(){{
"use strict";
{helpers}
{renderers}
const DATA={json.dumps(DATA, ensure_ascii=False, separators=(",", ":"))};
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
