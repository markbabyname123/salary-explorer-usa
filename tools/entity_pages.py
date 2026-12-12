#!/usr/bin/env python3
"""Programmatic, pre-rendered pages for Salary Explorer USA (Dec 12, 2026), run by tools/sitekit.py build.
Reads the same DATA block index.html uses (BLS OEWS + BEA RPP), so every scheduled data refresh rebuilds these pages
and the sitemap. Writes: salary/ (hub), salary/<job>/ (26), salary/<job>/<metro>/ (one per published cell), city/<metro>/ (20),
and pre-renders the home page's default answer (Registered Nurses in Miami) into static HTML."""
import json, os, re, shutil, html, datetime
E = lambda s: html.escape(str(s), quote=True)
SC = "<" + "/script>"
D0 = "$"

def slug(s):
    s = s.lower().replace("&", " and ").replace("'", "").replace("\u2019", "")
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")

def money(n): return "\u2014" if n is None else D0 + format(int(round(n)), ",")
def num(n): return "\u2014" if n is None else format(int(n), ",")
def pct(x): return ("+" if x >= 0 else "") + "%.1f%%" % x

CSS = """<style>:root{--bg:#f6f7f9;--card:#fff;--ink:#16202c;--mut:#5a6676;--line:#dde2ea;--acc:#1f4e8c}@media(prefers-color-scheme:dark){:root{--bg:#10151c;--card:#18202a;--ink:#e9eef4;--mut:#9eabba;--line:#2b3644;--acc:#8fb6ff}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.6 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}header.top,main{max-width:900px;margin:0 auto;padding:16px 18px 0}header.top a{color:var(--ink);font-weight:800;text-decoration:none;font-size:18px}
h1{font-size:clamp(26px,4.5vw,38px);line-height:1.15;margin:14px 0 8px}h2{font-size:20px;margin:26px 0 8px}a{color:var(--acc)}.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px 18px;margin:14px 0}
.big{font-size:clamp(30px,6vw,44px);font-weight:800;margin:4px 0}.mut{color:var(--mut)}.crumb{font-size:14px;color:var(--mut)}table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:7px 8px;border-bottom:1px solid var(--line);font-size:14px}.tw{overflow-x:auto}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:10px}.st{background:var(--bg);border-radius:12px;padding:10px 12px}.st b{display:block;font-size:20px}.links a{display:inline-block;margin:0 12px 6px 0}.btn{display:inline-block;background:var(--acc);color:#fff;text-decoration:none;font-weight:700;border-radius:10px;padding:10px 16px}@media(prefers-color-scheme:dark){.btn{color:#0b1220}}</style>"""

def page(title, body, ld):
    lds = "".join('<script type="application/ld+json">' + json.dumps(x, ensure_ascii=False).replace("</", "<\\/") + SC for x in ld)
    return ('<!doctype html>\n<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">\n<meta name="color-scheme" content="light dark">\n'
            "<title>" + E(title) + "</title>\n" + CSS + lds + '\n</head><body>\n<header class="top"><a href="/">Salary Explorer USA</a></header>\n<main>\n' + body + "\n</main>\n</body></html>\n")

def crumbs(base, items):
    return {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": base + u} for i, (n, u) in enumerate(items)]}
def faqld(faq):
    return {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}
def faqhtml(faq): return "<h2>Questions</h2>" + "".join("<h3>" + E(q) + "</h3><p>" + E(a) + "</p>" for q, a in faq)
def table(hdr, rows): return '<div class="tw"><table><tr>' + "".join("<th>" + h + "</th>" for h in hdr) + "</tr>" + "".join("<tr>" + "".join("<td>" + c + "</td>" for c in r) + "</tr>" for r in rows) + "</table></div>"

def load(root):
    h = open(os.path.join(root, "index.html"), encoding="utf-8").read()
    return json.loads(re.search(r"var DATA = (\{.*?\});", h, re.S).group(1))

def generate(root, cfg):
    D = load(root); metros, occs, meta = D["metros"], D["occs"], D["meta"]
    base = cfg["site_url"].rstrip("/"); yr, ry = meta["oews_year"], meta["rpp_year"]
    src = "Source: U.S. Bureau of Labor Statistics, Occupational Employment and Wage Statistics (OEWS), May %s; U.S. Bureau of Economic Analysis Regional Price Parities, %s. Metro areas are BLS metropolitan statistical areas, not city limits." % (yr, ry)
    for d in ("salary", "city"):
        p = os.path.join(root, d)
        if os.path.isdir(p): shutil.rmtree(p)
    out = []
    def write(rel, content, desc):
        path = os.path.join(root, rel); os.makedirs(os.path.dirname(path), exist_ok=True)
        open(path, "w", encoding="utf-8").write(content); out.append((rel, desc))
    ms = [slug(m["name"]) for m in metros]; os_ = [slug(o["name"]) for o in occs]
    adj = lambda pay, m: None if pay is None else pay / m["rpp"] * 100
    # combos + occupation pages
    for oi, o in enumerate(occs):
        rows = [(mi, m, o["med"][mi]) for mi, m in enumerate(metros) if o["med"][mi] is not None]
        by_pay = sorted(rows, key=lambda r: -r[2]); by_adj = sorted(rows, key=lambda r: -adj(r[2], r[1]))
        for mi, m, pay in rows:
            a = adj(pay, m); d = (pay / o["median"] - 1) * 100
            rank = [r[0] for r in by_pay].index(mi) + 1; arank = [r[0] for r in by_adj].index(mi) + 1
            emp = o["memp"][mi]; nm = o["name"]; city = m["name"] + ", " + m["st"]
            title = "%s Salary in %s (%s median, BLS %s)" % (nm, city, money(pay), yr)
            desc = "%s in the %s metro area earn a median of %s a year (%s/hr), %s vs. the U.S. median of %s. Cost-adjusted: %s. BLS OEWS May %s data." % (nm, m["full"], money(pay), money(pay / 2080), pct(d), money(o["median"]), money(a), yr)
            faq = [("How much do %s make in %s?" % (nm.lower(), m["name"]), "The median annual wage for %s in the %s metro area is %s (about %s an hour), according to BLS OEWS May %s. The U.S. median is %s." % (nm.lower(), m["full"], money(pay), money(pay / 2080), yr, money(o["median"]))),
                   ("What is a %s %s salary worth after cost of living?" % (m["name"], nm.lower().rstrip("s")), "%s's price level is %.1f (U.S. average = 100) per BEA %s, so %s buys about what %s buys at average U.S. prices." % (m["name"], m["rpp"], ry, money(pay), money(a))),
                   ("Where do %s earn the most?" % nm.lower(), "Among the %d metros tracked here, %s pays the highest median (%s); after cost of living, %s ranks first (%s at U.S. prices). %s ranks #%d on pay and #%d after cost of living." % (len(rows), by_pay[0][1]["name"], money(by_pay[0][2]), by_adj[0][1]["name"], money(adj(by_adj[0][2], by_adj[0][1])), m["name"], rank, arank))]
            others = table(["Metro", "Median pay", "At U.S. prices"], [['<a href="/salary/%s/%s/">%s</a>' % (os_[oi], ms[r[0]], E(r[1]["name"] + ", " + r[1]["st"])), money(r[2]), money(adj(r[2], r[1]))] for r in by_pay if r[0] != mi][:8])
            jobs_here = [(j, x) for j, x in enumerate(occs) if x["med"][mi] is not None and j != oi]
            jl = " ".join('<a href="/salary/%s/%s/">%s</a>' % (os_[j], ms[mi], E(x["name"])) for j, x in jobs_here)
            body = ('<p class="crumb"><a href="/salary/">Salaries</a> \u203a <a href="/salary/%s/">%s</a> \u203a %s</p>' % (os_[oi], E(nm), E(city)) +
                    "<h1>%s salary in %s</h1>" % (E(nm), E(city)) +
                    '<div class="card"><p class="mut" style="margin:0">Median annual pay, %s metro area (BLS OEWS May %s)</p><p class="big">%s <span class="mut" style="font-size:18px">/ year \u00b7 %s/hr</span></p><p style="margin:0"><b>%s</b> vs the U.S. median of %s for %s.</p></div>' % (E(m["full"]), yr, money(pay), money(pay / 2080), pct(d), money(o["median"]), E(nm.lower())) +
                    '<div class="grid"><div class="st">Feels like at U.S. prices<b>%s</b><span class="mut">price level %.1f (BEA %s)</span></div><div class="st">Cost of living<b>%.1f</b><span class="mut">housing %.1f \u00b7 U.S. = 100</span></div><div class="st">Jobs in this metro<b>%s</b><span class="mut">%s employed</span></div><div class="st">Rank among %d metros<b>#%d</b><span class="mut">#%d after cost of living</span></div></div>' % (money(a), m["rpp"], ry, m["rpp"], m["housing"], num(emp), E(nm.lower()), len(rows), rank, arank) +
                    "<h2>National pay range for %s</h2>" % E(nm.lower()) + table(["10th percentile", "25th", "Median", "75th", "90th", "Mean"], [[money(o["p10"]), money(o["p25"]), money(o["median"]), money(o["p75"]), money(o["p90"]), money(o["mean"])]]) +
                    '<p class="mut">%s nationwide employment: %s (SOC %s).</p>' % (E(nm), num(o["emp"]), E(o["soc"])) +
                    "<h2>%s pay in other metros</h2>" % E(nm) + others +
                    "<h2>Other jobs in %s</h2><p class=\"links\">%s</p>" % (E(m["name"]), jl) +
                    '<p><a class="btn" href="/">Compare any job and city in the explorer</a> <a href="/city/%s/">All %s salaries</a></p>' % (ms[mi], E(m["name"])) +
                    faqhtml(faq) + '<p class="mut" style="font-size:13px">%s</p>' % E(src))
            write("salary/%s/%s/index.html" % (os_[oi], ms[mi]), page(title, body, [faqld(faq), crumbs(base, [("Salaries", "/salary/"), (nm, "/salary/%s/" % os_[oi]), (city, "/salary/%s/%s/" % (os_[oi], ms[mi]))])]), desc)
        # occupation page
        title = "%s Salary by City: Median Pay in %d U.S. Metros (BLS %s)" % (o["name"], len(rows), yr)
        desc = "U.S. median pay for %s is %s (BLS OEWS May %s). Compare median salary and cost-adjusted pay across %d metro areas, from %s in %s to %s in %s." % (o["name"].lower(), money(o["median"]), yr, len(rows), money(by_pay[0][2]), by_pay[0][1]["name"], money(by_pay[-1][2]), by_pay[-1][1]["name"])
        faq = [("What is the median salary for %s?" % o["name"].lower(), "The U.S. median annual wage for %s is %s and the mean is %s (BLS OEWS May %s). The middle half earn %s to %s." % (o["name"].lower(), money(o["median"]), money(o["mean"]), yr, money(o["p25"]), money(o["p75"]))),
               ("Which city pays %s the most?" % o["name"].lower(), "Of the %d metros tracked, %s has the highest median (%s). After cost of living, %s comes out ahead at %s in U.S.-average dollars." % (len(rows), by_pay[0][1]["name"], money(by_pay[0][2]), by_adj[0][1]["name"], money(adj(by_adj[0][2], by_adj[0][1]))))]
        trs = [['<a href="/salary/%s/%s/">%s</a>' % (os_[oi], ms[mi], E(m["name"] + ", " + m["st"])), money(pay), pct((pay / o["median"] - 1) * 100), money(adj(pay, m)), num(o["memp"][mi])] for mi, m, pay in by_pay]
        body = ('<p class="crumb"><a href="/salary/">Salaries</a> \u203a %s</p><h1>%s salary by city</h1>' % (E(o["name"]), E(o["name"])) +
                '<div class="card"><p class="mut" style="margin:0">U.S. median annual pay (BLS OEWS May %s)</p><p class="big">%s</p><p style="margin:0">10th\u201390th percentile: %s \u2013 %s \u00b7 %s employed nationwide \u00b7 SOC %s</p></div>' % (yr, money(o["median"]), money(o["p10"]), money(o["p90"]), num(o["emp"]), E(o["soc"])) +
                "<h2>Median pay by metro</h2>" + table(["Metro", "Median pay", "vs U.S.", "At U.S. prices", "Jobs"], trs) +
                '<p><a class="btn" href="/">Open the interactive explorer</a></p>' + faqhtml(faq) + '<p class="mut" style="font-size:13px">%s</p>' % E(src))
        write("salary/%s/index.html" % os_[oi], page(title, body, [faqld(faq), crumbs(base, [("Salaries", "/salary/"), (o["name"], "/salary/%s/" % os_[oi])])]), desc)
    # metro pages
    for mi, m in enumerate(metros):
        rows = sorted([(oi, o, o["med"][mi]) for oi, o in enumerate(occs) if o["med"][mi] is not None], key=lambda r: -r[2])
        city = m["name"] + ", " + m["st"]
        title = "%s Salaries by Job: Median Pay for %d Occupations (BLS %s)" % (city, len(rows), yr)
        desc = "Median pay for %d jobs in the %s metro area (BLS OEWS May %s), with cost-of-living-adjusted pay (BEA price level %.1f)." % (len(rows), m["full"], yr, m["rpp"])
        trs = [['<a href="/salary/%s/%s/">%s</a>' % (os_[oi], ms[mi], E(o["name"])), money(pay), pct((pay / o["median"] - 1) * 100), money(adj(pay, m)), num(o["memp"][mi])] for oi, o, pay in rows]
        body = ('<p class="crumb"><a href="/salary/">Salaries</a> \u203a %s</p><h1>Salaries in %s</h1>' % (E(city), E(city)) +
                '<div class="card"><p style="margin:0">%s metro area \u00b7 price level <b>%.1f</b> (U.S. = 100, BEA %s) \u00b7 housing %.1f. A salary here buys about %s of the same salary at average U.S. prices.</p></div>' % (E(m["full"]), m["rpp"], ry, m["housing"], "%.0f%%" % (100 / m["rpp"] * 100)) +
                "<h2>Median pay by job</h2>" + table(["Job", "Median pay", "vs U.S. median", "At U.S. prices", "Jobs"], trs) +
                '<h2>Other metros</h2><p class="links">' + " ".join('<a href="/city/%s/">%s</a>' % (ms[j], E(x["name"])) for j, x in enumerate(metros) if j != mi) + "</p>" +
                '<p class="mut" style="font-size:13px">%s</p>' % E(src))
        write("city/%s/index.html" % ms[mi], page(title, body, [crumbs(base, [("Salaries", "/salary/"), (city, "/city/%s/" % ms[mi])])]), desc)
    # hub
    body = ("<h1>Salaries by job and city</h1><p>Median pay from BLS OEWS May %s for %d occupations across %d metro areas, with BEA cost-of-living adjustments.</p>" % (yr, len(occs), len(metros)) +
            "<h2>By job</h2>" + table(["Job", "U.S. median"], [['<a href="/salary/%s/">%s</a>' % (os_[i], E(o["name"])), money(o["median"])] for i, o in enumerate(occs)]) +
            '<h2>By metro</h2><p class="links">' + " ".join('<a href="/city/%s/">%s</a>' % (ms[i], E(m["name"] + ", " + m["st"])) for i, m in enumerate(metros)) + "</p>" + '<p class="mut" style="font-size:13px">%s</p>' % E(src))
    write("salary/index.html", page("Salaries by Job and City: %d Jobs in %d U.S. Metros | Salary Explorer USA" % (len(occs), len(metros)), body, [crumbs(base, [("Salaries", "/salary/")])]),
          "Browse BLS median pay for %d occupations in %d U.S. metro areas, with cost-of-living-adjusted salaries." % (len(occs), len(metros)))
    prerender_home(root, D, os_, ms)
    return out

def fill(h, id_, inner):
    pat = re.compile(r'(id="%s"[^>]*>)(?:<!--PR-->.*?<!--/PR-->)?' % id_, re.S)
    if not pat.search(h): raise SystemExit("prerender target missing: " + id_)
    return pat.sub(lambda m0: m0.group(1) + "<!--PR-->" + inner + "<!--/PR-->", h, count=1)

def prerender_home(root, D, os_, ms):
    p = os.path.join(root, "index.html"); h = open(p, encoding="utf-8").read()
    st = re.search(r"var state = \{ job: (\d+), city: (\d+)", h)
    oi, mi = (int(st.group(1)), int(st.group(2))) if st else (6, 8)
    o, m = D["occs"][oi], D["metros"][mi]; pay = o["med"][mi]; yr = D["meta"]["oews_year"]
    h = fill(h, "qLine", E(o["name"] + " in the " + m["full"] + " metro area earn a median of"))
    if pay is not None:
        d = (pay / o["median"] - 1) * 100; a = pay / m["rpp"] * 100
        h = fill(h, "bigPay", money(pay) + " <small>/ year \u00b7 " + money(pay / 2080) + "/hr</small>")
        h = fill(h, "deltaLine", "<span class='delta " + ("up" if d >= 0 else "down") + "'>" + pct(d) + "</span> vs the national median of <b>" + money(o["median"]) + "</b> for " + E(o["name"].lower()) + ".")
        stats = [("Feels like (U.S. prices)", money(a), "after " + m["name"] + "'s price level of " + str(m["rpp"])), ("Cost of living", "%.1f" % m["rpp"], "U.S. average = 100 \u00b7 housing %.1f" % m["housing"]),
                 ("Jobs in this metro", num(o["memp"][mi]), o["name"].lower() + " employed here"), ("National mean pay", money(o["mean"]), num(o["emp"]) + " employed in the U.S."),
                 ("Middle half nationally", money(o["p25"]) + " \u2013 " + money(o["p75"]), "25th to 75th percentile"), ("Occupation code", "SOC " + o["soc"], o["cat"])]
        h = fill(h, "statGrid", "".join("<div class='stat'><div class='k'>" + E(k) + "</div><div class='v'>" + E(v) + "</div><div class='s'>" + E(s) + "</div></div>" for k, v, s in stats))
        h = fill(h, "p10", "10th " + money(o["p10"])); h = fill(h, "p50", money(o["median"])); h = fill(h, "p90", "90th " + money(o["p90"]))
    links = ('<!--ENTITY:LINKS:START--><section class="card" aria-label="Salary pages"><h2>Salary pages by job and city</h2><p>' +
             " \u00b7 ".join('<a href="/salary/%s/">%s</a>' % (os_[i], E(x["name"])) for i, x in enumerate(D["occs"])) + "</p><p>" +
             " \u00b7 ".join('<a href="/city/%s/">%s</a>' % (ms[i], E(x["name"])) for i, x in enumerate(D["metros"])) + '</p><p><a href="/salary/">All salary pages</a></p></section><!--ENTITY:LINKS:END-->')
    if "<!--ENTITY:LINKS:START-->" in h:
        h = re.sub(r"<!--ENTITY:LINKS:START-->.*?<!--ENTITY:LINKS:END-->", lambda _m: links, h, flags=re.S)
    else:
        i = h.index("\n  <footer>"); h = h[:i] + "\n  " + links + h[i:]
    open(p, "w", encoding="utf-8").write(h)
