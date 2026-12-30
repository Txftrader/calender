#!/usr/bin/env python3
"""Sync Taiwan government office-calendar holidays from DGPA open data.

Source: data.gov.tw dataset 14718 (中華民國政府行政機關辦公日曆表,
行政院人事行政總處). Writes holidays.json next to index.html:
  {"source": ..., "updated": "YYYY-MM-DD",
   "years": {"2027": {"holidays": [["01-01","開國紀念日","h"], ...],
                      "workdays": ["02-20", ...]}}}
kind: "h" = 放假, "m" = 補假. workdays = 補行上班日 (weekend but working).
Run by GitHub Actions monthly; safe to run manually.
"""
import csv, io, json, re, sys, urllib.parse, urllib.request
from datetime import date
from pathlib import Path

META_URL = "https://data.gov.tw/api/v2/rest/dataset/14718"
OUT = Path(__file__).resolve().parent.parent / "holidays.json"
NAME_MAP = {"農曆除夕": "除夕", "孔子誕辰紀念日/教師節": "教師節",
            "臺灣光復暨金門古寧頭大捷紀念日": "光復節"}
UA = {"User-Agent": "Mozilla/5.0 (calender holiday sync)"}

def fetch(url):
    req = urllib.request.Request(urllib.parse.quote(url, safe=":/?&=#%"), headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()

def parse_csv(raw):
    for enc in ("utf-8-sig", "big5", "cp950"):
        try:
            text = raw.decode(enc)
            if "是否放假" in text:
                break
        except UnicodeDecodeError:
            continue
    else:
        raise ValueError("unknown CSV encoding")
    holidays, workdays = [], []
    for row in csv.DictReader(io.StringIO(text)):
        d = (row.get("西元日期") or "").strip()
        off = (row.get("是否放假") or "").strip()
        note = (row.get("備註") or "").strip()
        m = re.fullmatch(r"(\d{4})[/-]?(\d{1,2})[/-]?(\d{1,2})", d)
        if not m:
            continue
        md = f"{int(m.group(2)):02d}-{int(m.group(3)):02d}"
        if off == "2" and note:
            holidays.append([md, NAME_MAP.get(note, note), "m" if "補假" in note else "h"])
        elif off == "0" and "補行上班" in note:
            workdays.append(md)
    return holidays, workdays

def main():
    meta = json.loads(fetch(META_URL))
    years, best_rank = {}, {}
    for res in meta["result"]["distribution"]:
        desc = res.get("resourceDescription", "")
        if res.get("resourceFormat") != "CSV" or "Google" in desc:
            continue
        m = re.match(r"(\d+)年", desc)
        if not m:
            continue
        year = int(m.group(1)) + 1911
        if year < date.today().year - 1:
            continue
        holidays, workdays = parse_csv(fetch(res["resourceDownloadUrl"]))
        if not holidays:
            continue
        # A year can have both the original CSV and an updated one
        # (e.g. "114年...(1141020更新)"); prefer the updated file
        # regardless of the order data.gov.tw lists them in.
        rank = (1 if ("更新" in desc or "修正" in desc) else 0, len(holidays))
        if rank >= best_rank.get(year, (-1, -1)):
            best_rank[year] = rank
            years[str(year)] = {"holidays": holidays, "workdays": workdays}
            print(year, len(holidays), "holidays,", len(workdays), "workdays", desc)
    if not years:
        sys.exit("no holiday data parsed; keeping existing holidays.json")
    out = {"source": "行政院人事行政總處辦公日曆表 (data.gov.tw dataset 14718)",
           "updated": date.today().isoformat(), "years": years}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("wrote", OUT)

if __name__ == "__main__":
    main()
