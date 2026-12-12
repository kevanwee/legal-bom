"""Build the author's blind label sheet for the pilot (plan, Amendment 2).

No language model. Selects sentences naming another legal source by a fixed,
broad regex. Writes data/pilot/label_sheet.csv and data/pilot/by_law_sheet.csv.
Run: python -I code/pilot_labelsheet.py (from papers/legal-bom).
"""
import csv
import os
import sys
import json
import re

SHEET = "data/pilot/coding_sheet.csv"
NAME = re.compile(
    r"\b(?<!this )(?<!these )(?<!This )(?<!These )(?:[A-Z][\w&'’-]*\s+){0,6}"
    r"(Terms(?: of (?:Service|Use))?|Polic(?:y|ies)|Agreement|Act|Guidelines|Procedures"
    r"|Rules|Regulations|Convention|Code|Notice|Addendum)\b"
    r"|\blaws? of\b|https?://\S+|\bJAMS\b|\bstatut\w+"
)
LAW = ["sg_eta_2010", "sg_ucta_1977", "sg_cpfta_2003", "sg_soga_1979",
       "mas_eupg", "abs_credit_card_code", "california_law"]


def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.;:])\s+|\n+", text) if len(s.strip()) > 20]


def main():
    comps = list(csv.DictReader(open(SHEET, encoding="utf-8")))
    ids = [c["id"] for c in comps]
    out = []
    for c in comps:
        if not c["capture_file"].endswith(".json"):
            continue
        text = json.load(open(c["capture_file"], encoding="utf-8"))["text"]
        for s in sentences(text):
            if NAME.search(s):
                out.append([len(out) + 1, c["id"], s, "", "", "", ""])
    assert len(out) == 380, len(out)  # count fixed in the plan
    if os.path.exists("data/pilot/label_sheet.csv"):
        sys.exit("label_sheet.csv exists; refusing to overwrite the coded sheets")
    with open("data/pilot/label_sheet.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["n", "document", "passage", "dependency_Y_N", "target", "type", "note"])
        w.writerows(out)
    contracts = [i for i in ids if i not in LAW and i != "jams_rules"]
    with open("data/pilot/by_law_sheet.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["contract", "law"] + ["applies_Y_N", "note"])
        for c in contracts:
            for law in LAW:
                w.writerow([c, law, "", ""])
    with open("data/pilot/targets.txt", "w", encoding="utf-8") as f:
        f.write("\n".join(ids + ["other"]) + "\n")
    print(len(out), "passages;", len(contracts) * len(LAW), "by-law pairs")


if __name__ == "__main__":
    main()
