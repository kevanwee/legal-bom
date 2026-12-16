"""gpt-oss:20b, a model family outside the pilot, run locally (round 9, 13 December 2026).

    python -I papers/legal-bom/code/gptoss.py run     # query (cached), then write the sheets and the adversary file
    python -I papers/legal-bom/code/gptoss.py         # from the cache only

Two jobs, each with one prompt written before any run and never tuned:
1. A second reference set: the same 380 passages and 70 contract-law pairs as the Claude-drafted sheets,
   labelled blind to B2 and to every candidate (the prompt sees a passage, its neighbours on the sheet,
   the component ids and titles, and the "Default scenario" paragraph of scenario.md for the by-law pairs).
2. An adversarial verifier: the model argues against each confirmed dependency of both bills. Its
   verdicts are recorded as data; they change nothing in the bills.
Ollama local HTTP API only. Output is untrusted: parsed as JSON, never executed.
"""
import csv, hashlib, json, re, sys, urllib.error, urllib.request
from pathlib import Path

CODE = Path(__file__).resolve().parent
sys.path.insert(0, str(CODE))  # explicit: this folder only
import lbom

HOME = lbom.HOME
PILOT = HOME / "data" / "pilot"
MODEL = "gpt-oss:20b"
API = "http://localhost:11434"
# Fixed before the first labelled run. No "format": "json" (with it, a one-line test did not return in 280 s).
# num_gpu 0 (CPU only): another program held the GPU at 99%, and a test ran at 0.15 tokens/s on the GPU
# against 9.4 on the CPU. THINK "low" is gpt-oss's lowest reasoning level, chosen for run time.
OPTIONS = {"temperature": 0, "seed": 42, "num_ctx": 8192, "num_predict": 4096, "num_gpu": 0}
THINK = "low"
TYPES = ("incorporates", "subject_to", "governed_by", "implied_by_law", "overrides")
RAW = {"label": PILOT / "raw" / "gpt-oss_20b" / "label", "bylaw": PILOT / "raw" / "gpt-oss_20b" / "bylaw",
       "adversary": HOME / "data" / "verify" / "raw" / "gpt-oss_20b"}
PROMPTS = {k: (CODE / f).read_text(encoding="utf-8") for k, f in
           (("label", "refset_prompt_passage.txt"), ("bylaw", "refset_prompt_bylaw.txt"), ("adversary", "verifier_prompt.txt"))}


def fill(template, **kw):
    for k, v in kw.items():
        template = template.replace("{" + k + "}", str(v))
    return template


def ask(kind, key, prompt, live):
    """The cached response for (kind, key); with live=True a missing one is fetched and cached first."""
    f = RAW[kind] / f"{key}.json"
    sha = hashlib.sha256(prompt.encode()).hexdigest()
    rec = json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
    if rec and rec["prompt_sha256"] != sha:  # the item changed since it was asked: the cached answer is stale
        if not live:
            return dict(rec, stale=True)
        f = RAW[kind] / f"{key}__{sha[:12]}.json"  # a live run asks again and keeps the old answer
        rec = json.loads(f.read_text(encoding="utf-8")) if f.exists() else None
    if rec or not live:
        return rec
    body = {"model": MODEL, "prompt": prompt, "stream": False, "options": OPTIONS, "think": THINK}
    r, err = {}, None
    for _ in range(2):  # a server error is retried once with the identical request, then recorded
        try:
            req = urllib.request.Request(API + "/api/generate", data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=1800) as resp:
                r, err = json.loads(resp.read()), None
            break
        except urllib.error.HTTPError as e:
            err = f"HTTP {e.code}"
    rec = {"model": MODEL, "kind": kind, "key": key, "options": OPTIONS, "think": THINK,
           "prompt_sha256": sha, "response": r.get("response", ""),
           "thinking_chars": len(r.get("thinking") or ""), "done_reason": r.get("done_reason"), "error": err}
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(rec, ensure_ascii=False, indent=1), encoding="utf-8")
    print(kind, key, flush=True)
    return rec


def parse_obj(response):
    """The last JSON object in an untrusted response, every value coerced to a stripped str; None if none parses."""
    for m in reversed(list(re.finditer(r"\{[^{}]*\}", response or ""))):
        try:
            d = json.loads(m.group(0))
        except json.JSONDecodeError:
            continue
        if isinstance(d, dict):
            return {str(k): str(v).strip() for k, v in d.items()}
    return None


def label_row(obj, ids):
    """Sheet columns (dependency_Y_N, target, type) from a parsed answer; unparseable or invalid -> blank."""
    if not obj or obj.get("dependency", "").upper() not in ("Y", "N"):
        return "", "", ""
    if obj["dependency"].upper() == "N":
        return "N", "", ""
    target = obj.get("target", "") if obj.get("target", "") in ids | {"other"} else "other"
    return "Y", target, obj.get("type", "") if obj.get("type", "") in TYPES else ""


def transaction():
    """The "Default scenario" paragraph of scenario.md, as sent; a copy is kept in data/pilot for the release."""
    copy = PILOT / "gptoss_transaction.txt"
    if not (HOME / "scenario.md").exists():
        return copy.read_text(encoding="utf-8")
    md = (HOME / "scenario.md").read_text(encoding="utf-8")
    text = md.split("## Default scenario", 1)[1].strip().split("\n\n", 1)[0].strip()
    copy.write_text(text, encoding="utf-8")
    return text


def model_digest():
    try:
        with urllib.request.urlopen(API + "/api/tags", timeout=30) as r:
            return next((m["digest"] for m in json.loads(r.read())["models"] if m["name"] == MODEL), None)
    except OSError:
        return None


def refset(scn, live):
    """Label the 380 passages and 70 pairs; write label_sheet_gptoss.csv and by_law_sheet_gptoss.csv."""
    titles = {c["id"]: c["title"] for c in scn["components"]}
    targets = "\n".join(f"- {i}: {t}" for i, t in titles.items())
    with (PILOT / "label_sheet_claude.csv").open(encoding="utf-8-sig") as f:
        rows = [{k: r[k] for k in ("n", "document", "passage")} for r in csv.DictReader(f)]  # label columns not read
    out, unparsed = [], []
    for i, r in enumerate(rows):
        same = lambda j: rows[j]["passage"] if 0 <= j < len(rows) and rows[j]["document"] == r["document"] else ""
        p = fill(PROMPTS["label"], title=titles[r["document"]], document=r["document"], targets=targets,
                 before=same(i - 1), passage=r["passage"], after=same(i + 1))
        rec = ask("label", f"n{int(r['n']):03d}", p, live)
        dep, target, typ = label_row(parse_obj(rec["response"]) if rec else None, set(titles))
        if rec and not dep:
            unparsed.append(r["n"])
        out.append([r["n"], r["document"], r["passage"], dep, target, typ, ""])
    with (PILOT / "by_law_sheet_claude.csv").open(encoding="utf-8-sig") as f:
        pairs = [(r["contract"], r["law"]) for r in csv.DictReader(f)]   # label columns not read
    tx, bl = transaction(), []
    for c, law in pairs:
        p = fill(PROMPTS["bylaw"], transaction=tx, contract=c, contract_title=titles[c], law=law, law_title=titles[law])
        rec = ask("bylaw", f"{c}__{law}", p, live)
        obj = parse_obj(rec["response"]) if rec else None
        yn = obj.get("applies", "").upper() if obj else ""
        if rec and yn not in ("Y", "N"):
            unparsed.append(f"{c}__{law}")
        bl.append([c, law, yn if yn in ("Y", "N") else "", (obj or {}).get("reason", "")])
    for name, header, data in (("label_sheet_gptoss.csv", ["n", "document", "passage", "dependency_Y_N", "target", "type", "note"], out),
                               ("by_law_sheet_gptoss.csv", ["contract", "law", "applies_Y_N", "note"], bl)):
        with (PILOT / name).open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(data)
    return {"passages": len(out), "pairs": len(bl), "unparsed": unparsed,
            "passages_missing": sum(1 for r in out if not r[3]), "pairs_missing": sum(1 for r in bl if not r[2])}


def adversary(bills, live):
    """The adversarial verifier over every confirmed dependency of the given bills (each id once)."""
    seen, out = set(), []
    for scn in bills:
        titles = {c["id"]: c["title"] for c in scn["components"]}
        for d in scn["dependencies"]:
            if not d.get("confirmed") or d.get("annotation") or d["id"] in seen:
                continue
            seen.add(d["id"])
            p = fill(PROMPTS["adversary"], from_title=titles[d["from"]], to_title=titles[d["to"]],
                     relation=d["relation"], evidence=d["evidence"], pinpoint=d.get("pinpoint", ""), **{"from": d["from"], "to": d["to"]})
            rec = ask("adversary", d.get("b2_id", d["id"]), p, live)  # the cache is keyed by the B2 id
            obj = parse_obj(rec["response"]) if rec else None
            out.append({"id": d["id"], "dispute": (obj or {}).get("dispute", "").upper() or None,
                        "argument": (obj or {}).get("argument"), "cached": rec is not None,
                        "stale": bool(rec and rec.get("stale"))})
    return {"model": MODEL, "role": "adversarial verifier: argues against each edge; recorded as data, decides nothing",
            "edges": len(out), "disputed": sum(r["dispute"] == "Y" for r in out),
            "not_disputed": sum(r["dispute"] == "N" for r in out),
            "unparsed_or_missing": sum(r["dispute"] not in ("Y", "N") for r in out),
            "stale": sum(r["stale"] for r in out), "rows": out}


def main(argv):
    live = argv[1:2] == ["run"]
    scn = json.loads((HOME / "data" / "scenario.json").read_text(encoding="utf-8"))
    later = json.loads((HOME / "data" / "scenario_2027-01-01.json").read_text(encoding="utf-8"))
    info = {"model": MODEL, "digest": model_digest(), "options": OPTIONS, "think": THINK}
    # the sheets were labelled with the components as they stood then (B2 as scored), so their prompts do not move
    rs = refset(json.loads((HOME / "data" / "b2_frozen.json").read_text(encoding="utf-8")), live)
    adv = adversary([scn, later], live)
    out = HOME / "outputs" / "verify"
    out.mkdir(parents=True, exist_ok=True)
    prev = out / "adversary.json"
    if not info["digest"] and prev.exists():  # scoring from the cache without Ollama keeps the recorded digest
        info["digest"] = json.loads(prev.read_text(encoding="utf-8"))["digest"]
    (out / "adversary.json").write_text(json.dumps(info | adv, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(info | {"refset": rs} | {k: adv[k] for k in ("edges", "disputed", "not_disputed", "unparsed_or_missing")}, indent=1))


if __name__ == "__main__":
    main(sys.argv)
