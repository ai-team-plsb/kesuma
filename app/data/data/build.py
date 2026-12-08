"""Build tidy files in app/data/data from the raw OpenDOSM CSVs in data/raw/data.

    .venv\\Scripts\\python app\\data\\data\\build.py [--download]

--download refreshes the raw CSVs from storage.dosm.gov.my and the metadata from the OpenDOSM catalogue meta.
Tidy period format: year "2022", quarter "2022-Q1", month "2022-01".
"""
import csv
import json
import os
import sys

import requests

HERE = os.path.dirname(os.path.abspath(__file__))
RAW = os.path.normpath(os.path.join(HERE, "..", "..", "..", "data", "raw", "data"))
META_URL = "https://raw.githubusercontent.com/data-gov-my/datagovmy-meta/main/data-catalogue/{}.json"
CSV_URL = "https://storage.dosm.gov.my/labour/{}.csv"
IDS = {  # id -> storage folder
    "lfs_month": "labour", "lfs_qtr": "labour", "lfs_qtr_age": "labour", "lfs_month_youth": "labour",
    "lfs_qtr_state": "labour", "lfs_state_sex": "labour", "lfs_year_sex": "labour", "formal_wages_state": "labour",
}
NUM = ["lf", "lf_employed", "lf_unemployed", "lf_outside", "p_rate", "ep_ratio", "u_rate"]


def period(date, freq):
    y, m = date[:4], int(date[5:7])
    return y if freq == "Y" else f"{y}-Q{(m - 1) // 3 + 1}" if freq == "Q" else f"{y}-{m:02d}"


def rows(name):
    with open(os.path.join(RAW, name + ".csv"), encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write(name, cols, data):
    with open(os.path.join(HERE, name), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in data:
            w.writerow([r.get(c, "") for c in cols])
    print(name, len(data))


def download():
    for i in IDS:
        r = requests.get(CSV_URL.format(i), timeout=60)
        r.raise_for_status()
        with open(os.path.join(RAW, i + ".csv"), "wb") as f:
            f.write(r.content)
    meta = []
    for i in IDS:
        cat = "lfs_qtr" if i == "lfs_qtr_age" else i  # lfs_qtr_age has no catalogue entry; same LFS quarterly release
        j = requests.get(META_URL.format(cat), timeout=30).json()
        meta.append({
            "id": i, "title_en": j["title_en"], "title_ms": j["title_ms"], "agency": "Jabatan Perangkaan Malaysia (DOSM)",
            "url": f"https://open.dosm.gov.my/data-catalogue/{cat}", "csv": CSV_URL.format(i),
            "frequency": j["frequency"], "coverage_from": j["dataset_begin"], "data_as_of": j["data_as_of"],
            "updated": j["last_updated"][:10],
        })
    with open(os.path.join(HERE, "datasets.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=1)


def main():
    if "--download" in sys.argv:
        download()
    state = lambda r: r["state"]  # noqa: E731
    write("state_annual.csv", ["state", "sex", "period", *NUM],
          [{**r, "period": period(r["date"], "Y")} for r in rows("lfs_state_sex")])
    write("state_quarter.csv", ["state", "period", *NUM],
          [{**r, "period": period(r["date"], "Q")} for r in rows("lfs_qtr_state")])
    write("malaysia_annual.csv", ["sex", "period", *NUM],
          [{**r, "period": period(r["date"], "Y")} for r in rows("lfs_year_sex")])
    q = {("both", "overall", period(r["date"], "Q")): {**r, "sex": "both", "age": "overall"} for r in rows("lfs_qtr")}
    for r in rows("lfs_qtr_age"):
        q.setdefault((r["sex"], r["age"], period(r["date"], "Q")), r)
    write("malaysia_quarter.csv", ["sex", "age", "period", *NUM],
          [{**r, "period": k[2]} for k, r in sorted(q.items(), key=lambda kv: (kv[0][2], kv[0][0], kv[0][1]))])
    write("malaysia_month.csv", ["period", *NUM], [{**r, "period": period(r["date"], "M")} for r in rows("lfs_month")])
    write("malaysia_youth_month.csv", ["period", "unemployed_15_24", "unemployed_15_30", "u_rate_15_24", "u_rate_15_30"],
          [{**r, "period": period(r["date"], "M")} for r in rows("lfs_month_youth")])
    write("wages_state.csv", ["state", "period", "employees", "wages_median"],
          [{**r, "period": period(r["date"], "M")} for r in rows("formal_wages_state")])


if __name__ == "__main__":
    main()


