#!/usr/bin/env python3
"""Refresh salary data baked into index.html.
- Cost of living: BEA Regional Price Parities by metro (MARPP.zip, keyless). All items = line 1, housing = line 3.
- Pay: BLS OEWS via the BLS Public Data API v2. A new OEWS year comes out each spring. The job checks (1 keyless call)
  whether BLS has a newer year than the page; pulling the full set (1,222 series) needs the free BLS_API_KEY secret
  (https://data.bls.gov/registrationEngine/). Without it, pay stays as-is and a warning is printed."""
import csv, io, json, os, zipfile, datetime
from datautil import fetch, read, write, region, set_data_date, status, warn

API = "https://api.bls.gov/publicAPI/v2/timeseries/data/"
KEY = os.environ.get("BLS_API_KEY", "").strip()

def load():
    h = read(); s = region(h, "DATA")
    return h, json.loads(s.split("=", 1)[1].strip().rstrip(";"))

def bea(D):
    z = zipfile.ZipFile(io.BytesIO(fetch("https://apps.bea.gov/regional/zip/MARPP.zip", raw=True, timeout=90)))
    name = [n for n in z.namelist() if n.startswith("MARPP_MSA") and n.endswith(".csv")][0]
    rows = list(csv.reader(io.StringIO(z.read(name).decode("latin-1"))))
    hdr = [c.strip() for c in rows[0]]
    years = [c for c in hdr if c.isdigit()]; yr = years[-1]; yi = hdr.index(yr)
    got = {}
    for r in rows[1:]:
        if len(r) <= yi: continue
        code, line = r[0].strip().strip('"'), r[4].strip()
        try: v = float(r[yi])
        except ValueError: continue
        got.setdefault(code, {})[line] = v
        got[code]["name"] = r[1].replace(" (Metropolitan Statistical Area)", "").strip()
    n = 0
    for m in D["metros"]:
        g = got.get(m["code"])
        if g and "1" in g and "3" in g:
            m["rpp"], m["housing"], m["full"] = round(g["1"], 1), round(g["3"], 1), g["name"]; n += 1
    if n < len(D["metros"]) * 0.8: raise RuntimeError(f"only {n} metros matched in BEA file")
    D["meta"]["rpp_year"] = int(yr)
    return n, yr

def bls_call(ids, start, end):
    body = {"seriesid": ids, "startyear": str(start), "endyear": str(end)}
    if KEY: body["registrationkey"] = KEY
    j = json.loads(fetch(API, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"}, timeout=90))
    if j.get("status") != "REQUEST_SUCCEEDED": raise RuntimeError("BLS: " + "; ".join(j.get("message", []))[:200])
    out = {}
    for s in j["Results"]["series"]:
        for d in s["data"]:
            if d.get("period") == "A01":
                try: out.setdefault(s["seriesID"], {})[int(d["year"])] = float(d["value"].replace(",", ""))
                except ValueError: out.setdefault(s["seriesID"], {})[int(d["year"])] = None
    return out

def sid(area_type, area, occ, dt):
    return f"OEU{area_type}{area}000000{occ}{dt}"

def bls(D):
    cur = D["meta"]["oews_year"]
    probe = sid("N", "0000000", D["occs"][0]["code"], "13")
    latest = max((bls_call([probe], cur, cur + 2).get(probe) or {cur: 0}).keys())
    if latest <= cur and not os.environ.get("FORCE_BLS"):
        return f"OEWS May {cur} is still the latest"
    if not KEY:
        warn(f"BLS has OEWS May {latest} (page has May {cur}); add the free BLS_API_KEY repo secret to pull it automatically")
        return "new year available, key missing"
    want = {}
    for o in D["occs"]:
        for k, dt in (("emp", "01"), ("mean", "04"), ("p10", "11"), ("p25", "12"), ("median", "13"), ("p75", "14"), ("p90", "15")):
            want[sid("N", "0000000", o["code"], dt)] = (o, k, None)
        for i, m in enumerate(D["metros"]):
            want[sid("M", "00" + m["code"], o["code"], "13")] = (o, "med", i)
            want[sid("M", "00" + m["code"], o["code"], "01")] = (o, "memp", i)
    ids = list(want); res = {}
    for i in range(0, len(ids), 50):
        res.update(bls_call(ids[i:i + 50], latest, latest))
    have = sum(1 for s in ids if res.get(s, {}).get(latest) is not None)
    if have < len(ids) * 0.6: raise RuntimeError(f"BLS returned only {have}/{len(ids)} values for {latest}")
    for s, (o, k, i) in want.items():
        v = res.get(s, {}).get(latest)
        v = None if v is None else int(round(v))
        if i is None: o[k] = v
        else: o[k][i] = v
    D["meta"]["oews_year"] = latest
    return f"pulled OEWS May {latest} ({have}/{len(ids)} values)"

def main():
    h, D = load(); notes = []
    try: n, yr = bea(D); notes.append(f"BEA RPP {yr}: {n} metros")
    except Exception as e: warn(f"BEA unavailable, keeping cost-of-living data: {e}")
    try: notes.append(bls(D))
    except Exception as e: warn(f"BLS unavailable, keeping pay data: {e}")
    D["meta"]["checked"] = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    write(region(h, "DATA", "var DATA = " + json.dumps(D, ensure_ascii=False, separators=(",", ":")) + ";"))
    set_data_date(D["meta"]["checked"])
    status(result="updated", notes=notes, bls_key=bool(KEY))

if __name__ == "__main__":
    main()
