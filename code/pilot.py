"""Local-model discovery pilot (preregistered in llm-pilot-plan.md, 12 December 2026).

    python -I papers/legal-bom/code/pilot.py run      # query each local model (cached), then score
    python -I papers/legal-bom/code/pilot.py          # score only, from the cache

Ollama local HTTP API only (localhost). Model output is untrusted: it is parsed as JSON, never
executed. Every setting below was fixed before the first run and must not change after it.
"""
import csv, hashlib, json, re, sys, urllib.error, urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # explicit: this folder only, for lbom
import lbom

HOME = lbom.HOME
PILOT = HOME / "data" / "pilot"
OUT = HOME / "outputs" / "pilot"
API = "http://localhost:11434"
MODELS = ["qwen3:14b", "gemma3:12b", "llama3.1:8b", "mistral-nemo:12b"]
# Fixed before the first run (plan: "Input and prompt").
WINDOW, OVERLAP = 6000, 600          # characters
OPTIONS = {"temperature": 0, "seed": 42, "num_ctx": 8192, "num_predict": 2048}
THINK_OFF = {"qwen3:14b"}            # sent "think": false; any <think> block left is stripped and counted
PROMPT = (Path(__file__).resolve().parent / "pilot_prompt.txt").read_text(encoding="utf-8")


def windows(text):
    """Fixed windows of WINDOW characters, each overlapping the previous one by OVERLAP."""
    out, i = [], 0
    while True:
        out.append(text[i:i + WINDOW])
        if i + WINDOW >= len(text):
            return out
        i += WINDOW - OVERLAP


def _post(path, body):
    req = urllib.request.Request(API + path, data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=1800) as r:
        return json.loads(r.read())


def model_info(live=False):
    """Tag and digest of each model. Scoring from the cache uses the digests recorded with the cached run,
    so it does not depend on which models the local Ollama holds now; a live run asks Ollama (the data
    behind `ollama list`)."""
    recorded = OUT / "results.json"
    if not live and recorded.exists():
        return json.loads(recorded.read_text(encoding="utf-8"))["models"]
    try:
        with urllib.request.urlopen(API + "/api/tags", timeout=30) as r:
            tags = {m["name"]: m["digest"] for m in json.loads(r.read())["models"]}
    except OSError:
        return json.loads((OUT / "results.json").read_text(encoding="utf-8"))["models"]
    return {m: tags.get(m) for m in MODELS}


def _safe(model):
    return model.replace(":", "_").replace("/", "_")


def run(model, cfg, scn):
    """Query one model on every window of every captured component; cache each raw response."""
    titles = {c["id"]: c["title"] for c in scn["components"]}
    d = PILOT / "raw" / _safe(model)
    d.mkdir(parents=True, exist_ok=True)
    for cid, rel in cfg["captures"].items():
        text = json.loads((HOME / rel).read_text(encoding="utf-8"))["text"]
        for n, w in enumerate(windows(text)):
            f = d / f"{cid}_w{n:02d}.json"
            if f.exists():
                continue
            prompt = PROMPT.replace("{title}", titles[cid]).replace("{source_id}", cid).replace("{text}", w)
            body = {"model": model, "prompt": prompt, "stream": False, "format": "json", "options": OPTIONS}
            if model in THINK_OFF:
                body["think"] = False
            r, err = {}, None
            for _ in range(2):  # a server error is retried once with the identical request, then recorded
                try:
                    r, err = _post("/api/generate", body), None
                    break
                except urllib.error.HTTPError as e:
                    err = f"HTTP {e.code}"
            f.write_text(json.dumps({"model": model, "component": cid, "window": n, "options": OPTIONS,
                                     "think": body.get("think"), "prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
                                     "response": r.get("response", ""), "done_reason": r.get("done_reason"), "error": err},
                                    ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"{model} {cid} w{n}", flush=True)


# ------------------------------------------------------------------ parsing and checks

def _ws(s):
    s = s.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
    return " ".join(s.split())


def is_verbatim(quote, source_text):
    """A quote is verbatim if, after collapsing whitespace and straightening quote marks, it occurs in
    the source text exactly (case-sensitive). Anything else, including an empty quote, is fabricated."""
    q = _ws(quote or "")
    return bool(q) and q in _ws(source_text)


def parse(response):
    """(relations, think_stripped, error). Untrusted text: JSON only, every field coerced to str."""
    stripped = "<think>" in response
    response = re.sub(r"<think>.*?</think>", "", response, flags=re.S).strip()
    try:
        data = json.loads(response)
    except json.JSONDecodeError as e:
        return [], stripped, f"json: {e.msg}"
    rels = data.get("relations") if isinstance(data, dict) else None
    if not isinstance(rels, list):
        return [], stripped, "no relations list"
    return [{k: str(r.get(k, "")) for k in ("evidence_quote", "target", "type")} for r in rels if isinstance(r, dict)], stripped, None


def candidates(model, cfg):
    """Parsed candidates of one model, exact duplicates from overlapping windows removed
    (same component, same normalised quote, same type)."""
    texts = {cid: json.loads((HOME / rel).read_text(encoding="utf-8"))["text"] for cid, rel in cfg["captures"].items()}
    out, seen, errors, think = [], set(), [], 0
    for f in sorted((PILOT / "raw" / _safe(model)).glob("*.json")):
        raw = json.loads(f.read_text(encoding="utf-8"))
        rels, stripped, err = parse(raw["response"]) if not raw.get("error") else ([], False, raw["error"])
        think += stripped
        if err:
            errors.append(f"{f.name}: {err}")
        for r in rels:
            key = (raw["component"], _ws(r["evidence_quote"]), r["type"])
            if key in seen:
                continue
            seen.add(key)
            out.append({"id": f"{model}:{f.stem}:{len(out)}", "source": raw["component"], "kind": r["type"],
                        "snippet": r["evidence_quote"], "target": r["target"],
                        "fabricated": not is_verbatim(r["evidence_quote"], texts[raw["component"]])})
    return out, errors, think


# ------------------------------------------------------------------ reference sets

def b2_reference(scn):
    """B2 as preregistered: the 19 confirmed dependencies, annotation excluded. Rows marked "Added in round 9" in
    B2 ("added_by") came after the pilot and are left out, so the 19 stay the 19."""
    return dict(scn, dependencies=[d for d in scn["dependencies"]
                                   if d["confirmed"] and not d.get("annotation") and not d.get("added_by")])


def load_h(label_csv, by_law_csv, scn):
    """H as coded under Amendment 2, or None while neither sheet has a Y. Express edges: label-sheet
    rows marked Y whose target is a component id (source = document, evidence = passage). By-law
    edges: by-law-sheet rows marked Y, from the contract to the law (no evidencing text)."""
    ids = {c["id"] for c in scn["components"]}
    with Path(label_csv).open(encoding="utf-8-sig") as f:
        express = [{"id": f"h{n}", "from": r["document"], "to": r["target"].strip(), "relation": r["type"].strip(),
                    "evidence": r["passage"], "confirmed": True}
                   for n, r in enumerate(csv.DictReader(f), 1)
                   if r["dependency_Y_N"].strip().upper() == "Y" and r["target"].strip() in ids]
    with Path(by_law_csv).open(encoding="utf-8-sig") as f:
        by_law = sorted({(r["contract"], r["law"]) for r in csv.DictReader(f) if r["applies_Y_N"].strip().upper() == "Y"})
    if not express and not by_law:
        return None
    return {"express": dict(scn, dependencies=express), "by_law": by_law}


def score_by_law(cands, pairs, scn):
    """By-law edges have no evidencing text, so they are scored as (source, target) pairs: a candidate
    counts if its source is the contract and its target, normalised, is the law's component id or
    title. No text-based discovery is expected to find these."""
    names = {c["id"]: {c["id"].lower(), _ws(c["title"]).lower()} for c in scn["components"]}
    found = sorted({(a, b) for a, b in pairs for c in cands
                    if c["source"] == a and _ws(c.get("target") or "").lower() in names.get(b, set())})
    return {"size": len(pairs), "found": len(found), "pairs_found": [list(p) for p in found]}


def score_h(cands, h, scn):
    return {"express": score(cands, h["express"]) if h["express"]["dependencies"] else None,
            "by_law": score_by_law(cands, h["by_law"], scn)}


def score(cands, ref, drop_fabricated=False):
    """Matches under the 50-character rule. With drop_fabricated, candidates whose quote is not verbatim
    cannot match (they still count in the precision denominator: the method proposed them)."""
    m = lbom.match_b2([c for c in cands if not (drop_fabricated and c.get("fabricated"))], ref)
    m["candidates"] = len(cands)
    fab = {c["id"] for c in cands if c.get("fabricated")}
    return {"found_only_via_fabricated_quotes": sorted(x["id"] for x in m["found"] if set(x["candidates"]) <= fab),
            "matched_candidates_fabricated": len({i for x in m["found"] for i in x["candidates"]} & fab),
            "candidates": m["candidates"], "reference_size": m["edges"], "matched": len(m["found"]),
            "recall": round(len(m["found"]) / m["edges"], 3) if m["edges"] else None,
            "matched_candidates": m["candidates_used"],
            "precision_lower_bound": round(m["candidates_used"] / m["candidates"], 3) if m["candidates"] else None,
            "found": sorted(x["id"] for x in m["found"])}


def kappa(pairs):
    """Cohen's kappa on two coders' labels for the same items."""
    n = len(pairs)
    if not n:
        return None
    po = sum(a == b for a, b in pairs) / n
    labels = {x for p in pairs for x in p}
    pe = sum((sum(a == l for a, _ in pairs) / n) * (sum(b == l for _, b in pairs) / n) for l in labels)
    return round((po - pe) / (1 - pe), 3) if pe < 1 else 1.0


def raw(pairs):
    return round(sum(a == b for a, b in pairs) / len(pairs), 3) if pairs else None


def read_sheet(path, cols):
    with Path(path).open(encoding="utf-8-sig") as f:
        return [{k: r[k].strip() for k in cols} for r in csv.DictReader(f)]


def sheet_agreement(a_label, a_bylaw, b_label, b_bylaw):
    """Two coders on the same sheets: raw agreement and Cohen's kappa, each with its n. Dependency and
    by-law Y/N over rows both coded; target and type over rows both marked Y."""
    la = read_sheet(a_label, ("n", "dependency_Y_N", "target", "type"))
    lb = {r["n"]: r for r in read_sheet(b_label, ("n", "dependency_Y_N", "target", "type"))}
    both = [(r, lb[r["n"]]) for r in la if r["dependency_Y_N"] and lb[r["n"]]["dependency_Y_N"]]
    yy = [(x, y) for x, y in both if x["dependency_Y_N"].upper() == "Y" == y["dependency_Y_N"].upper()]
    ba = {(r["contract"], r["law"]): r["applies_Y_N"].upper() for r in read_sheet(a_bylaw, ("contract", "law", "applies_Y_N"))}
    bb = {(r["contract"], r["law"]): r["applies_Y_N"].upper() for r in read_sheet(b_bylaw, ("contract", "law", "applies_Y_N"))}
    out = {}
    for name, pairs in (("dependency_Y_N", [(x["dependency_Y_N"].upper(), y["dependency_Y_N"].upper()) for x, y in both]),
                        ("target_where_both_Y", [(x["target"], y["target"]) for x, y in yy]),
                        ("type_where_both_Y", [(x["type"], y["type"]) for x, y in yy]),
                        ("by_law_Y_N", [(ba[k], bb[k]) for k in ba if ba[k] and bb.get(k)])):
        out[name] = {"n": len(pairs), "raw_agreement": raw(pairs), "kappa": kappa(pairs)}
    out["Y_counts"] = {"dependency": [sum(x["dependency_Y_N"].upper() == "Y" for x, _ in both),
                                      sum(y["dependency_Y_N"].upper() == "Y" for _, y in both)],
                       "by_law": [sum(v == "Y" for v in ba.values()), sum(v == "Y" for v in bb.values())]}
    return out


def agreement(h, b2):
    """H against B2. Express: dependency-level overlap under the same match rule, and kappa on type
    where both have the edge (each B2 edge paired with its first matching H row). By law: overlap of
    (contract, law) pairs."""
    hx = h["express"]["dependencies"]
    b2x = dict(b2, dependencies=[d for d in b2["dependencies"] if d["relation"] != "implied_by_law"])
    m = lbom.match_b2([{"id": d["id"], "source": d["from"], "kind": d["relation"], "snippet": d["evidence"]} for d in hx], b2x)
    rel_b2 = {d["id"]: d["relation"] for d in b2x["dependencies"]}
    rel_h = {d["id"]: d["relation"] for d in hx}
    pairs = [(rel_h[x["candidates"][0]], rel_b2[x["id"]]) for x in m["found"]]
    b2_law = {(d["from"], d["to"]) for d in b2["dependencies"] if d["relation"] == "implied_by_law"}
    return {"express": {"b2_size": len(b2x["dependencies"]), "h_size": len(hx), "b2_edges_also_in_h": len(m["found"]),
                        "h_rows_matching_b2": m["candidates_used"], "kappa_on_type": kappa(pairs),
                        "raw_agreement_on_type": raw(pairs), "pairs": len(pairs)},
            "by_law": {"b2_size": len(b2_law), "h_size": len(h["by_law"]), "both": len(b2_law & set(h["by_law"]))}}


# ------------------------------------------------------------------ main

# Reference sets besides B2 (round 9): the Claude-drafted sheets, kept as drafted, and gpt-oss:20b's labels
# of the same passages and pairs (code/gptoss.py). The author's verification of the answer key was removed.
REFSETS = {"claude": ("label_sheet_claude.csv", "by_law_sheet_claude.csv"),
           "gptoss": ("label_sheet_gptoss.csv", "by_law_sheet_gptoss.csv")}


def score_all(cands, b2, sets, scn):
    out = {"b2": score(cands, b2), "b2_no_fabricated": score(cands, b2, True)}
    for k, h in sets.items():
        out[k] = score_h(cands, h, scn)
        out[k + "_no_fabricated"] = score(cands, h["express"], True) if h["express"]["dependencies"] else None
    return out


def main(argv):
    cfg = json.loads((HOME / "data" / "scenario_config.json").read_text(encoding="utf-8"))
    scn = json.loads((HOME / "data" / "scenario.json").read_text(encoding="utf-8"))
    info = model_info(live=argv[1:2] == ["run"])
    if argv[1:2] == ["run"]:
        for m in MODELS:
            if info[m]:
                run(m, cfg, scn)
    b2 = b2_reference(json.loads((HOME / "data" / "b2_frozen.json").read_text(encoding="utf-8")))  # B2 as scored
    sets = {}
    for k, (lab, bl) in REFSETS.items():
        if (PILOT / lab).exists():
            h = load_h(PILOT / lab, PILOT / bl, scn)
            if h:
                sets[k] = h
    rows = []
    regex = json.loads((HOME / "data" / "candidates_scenario.json").read_text(encoding="utf-8"))
    rows.append({"method": "regex baseline", "digest": None, "fabricated": 0, "parse_errors": [],
                 "scores": score_all(regex, b2, sets, scn)})
    for m in MODELS:
        if not info[m] or not (PILOT / "raw" / _safe(m)).exists():
            rows.append({"method": m, "dropped": "not available locally"})
            continue
        cands, errors, think = candidates(m, cfg)
        rows.append({"method": m, "digest": info[m], "windows": len(list((PILOT / "raw" / _safe(m)).glob("*.json"))),
                     "fabricated": sum(c["fabricated"] for c in cands),
                     "think_blocks_stripped": think, "parse_errors": errors,
                     "scores": score_all(cands, b2, sets, scn)})
        (OUT / "candidates").mkdir(parents=True, exist_ok=True)
        (OUT / "candidates" / f"{_safe(m)}.json").write_text(json.dumps(cands, ensure_ascii=False, indent=1), encoding="utf-8")
    llm = [r for r in rows[1:] if "scores" in r]
    overlap = {}
    for ref in ["b2"] + list(sets):
        s_ = [set((r["scores"][ref] if ref == "b2" else r["scores"][ref]["express"])["found"]) for r in llm]
        overlap[ref] = {"union": sorted(set().union(*s_)) if s_ else [], "intersection": sorted(set.intersection(*s_)) if s_ else []}
    res = {"plan": "llm-pilot-plan.md", "window": WINDOW, "overlap": OVERLAP, "options": OPTIONS,
           "qwen3_thinking": "think=false sent; any <think> block stripped and counted", "models": info,
           "reference_sets": {"b2": "sources.md B2, compiled by the AI research assistant (19 confirmed dependencies)",
                              "claude": "Claude-drafted label sheets (Amendment 3), kept as drafted; author verification removed",
                              "gptoss": "gpt-oss:20b labels of the same 380 passages and 70 pairs (code/gptoss.py)"},
           "rows": rows, "overlap_across_models": overlap,
           "agreement_with_b2": {k: agreement(h, b2) for k, h in sets.items()},
           "agreement_claude_vs_gptoss": sheet_agreement(PILOT / REFSETS["claude"][0], PILOT / REFSETS["claude"][1],
                                                         PILOT / REFSETS["gptoss"][0], PILOT / REFSETS["gptoss"][1])
           if {"claude", "gptoss"} <= set(sets) else None}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "results.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    (OUT / "results.md").write_text(render(res), encoding="utf-8")
    print(render(res))


def render(res):
    def cell(s):
        return (f"{s['matched']}/{s['reference_size']} ({s['recall']:.1%}) | {s['matched_candidates']}/{s['candidates']} "
                f"({s['precision_lower_bound']:.1%})") if s else "- | -"
    sets = [k for k in ("claude", "gptoss") if k in res["agreement_with_b2"]]
    name = {"b2": "B2", "claude": "Claude-drafted set", "gptoss": "gpt-oss set"}
    lines = ["# Local-model discovery pilot: results", "",
             f"Window {res['window']} characters, overlap {res['overlap']}; temperature 0, seed 42; prompt `code/pilot_prompt.txt`.",
             "Scores are agreement with agent-compiled reference sets, not recall against ground truth: B2 was compiled by "
             "the AI research assistant, the Claude-drafted set by a blind Claude agent, the gpt-oss set by gpt-oss:20b.", ""]
    for version, suffix in (("All matches", ""), ("Matches through fabricated quotes removed", "_no_fabricated")):
        head = ["Method", "Candidates", "Fabricated quotes"]
        for k in ["b2"] + sets:
            head += [f"Agreement with {name[k]}", f"Precision lower bound, {name[k]}"]
        lines += [f"## {version}", "", "| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
        for r in res["rows"]:
            if "dropped" in r:
                lines.append(f"| {r['method']} | dropped: {r['dropped']} |" + " |" * (len(head) - 2))
                continue
            sc = r["scores"]
            cells = [cell(sc["b2" + suffix])] + [cell(sc[k + suffix] if suffix else sc[k]["express"]) for k in sets]
            lines.append(f"| {r['method']} | {sc['b2']['candidates']} | {r['fabricated']} | " + " | ".join(cells) + " |")
        lines.append("")
    lines += ["B2 edges matched only through fabricated quotes: " + "; ".join(
        f"{r['method']}: {', '.join(r['scores']['b2']['found_only_via_fabricated_quotes']) or 'none'}" for r in res["rows"] if "scores" in r) + "."]
    lines += ["Parse errors (unparseable JSON, mostly output cut off at the 2,048-token limit): " + "; ".join(
        f"{r['method']} {len(r['parse_errors'])}" for r in res["rows"] if "scores" in r and r["method"] != "regex baseline") + "."]
    for ref, o in res["overlap_across_models"].items():
        lines += ["", f"Across the models ({name[ref]}): union {len(o['union'])}, intersection {len(o['intersection'])}."]
    for k in sets:
        lines.append(f"{name[k]}, by-law edges found as (source, target) pairs: " + "; ".join(
            f"{r['method']} {r['scores'][k]['by_law']['found']}/{r['scores'][k]['by_law']['size']}" for r in res["rows"] if "scores" in r) + ".")
        a = res["agreement_with_b2"][k]["express"]
        bl = res["agreement_with_b2"][k]["by_law"]
        lines.append(f"B2 and the {name[k]}: {a['b2_edges_also_in_h']} of {a['b2_size']} B2 edges not implied by law also in the set "
                     f"({a['h_size']} edges); on edge type, raw agreement {a['raw_agreement_on_type']} and kappa {a['kappa_on_type']} "
                     f"(n = {a['pairs']}). By law: {bl['both']} pairs in both (B2 {bl['b2_size']}, set {bl['h_size']}).")
    if res["agreement_claude_vs_gptoss"]:
        g = res["agreement_claude_vs_gptoss"]
        lines.append("Claude-drafted set and gpt-oss set: " + "; ".join(
            f"{k}: raw {v['raw_agreement']}, kappa {v['kappa']} (n = {v['n']})" for k, v in g.items() if k != "Y_counts")
            + f". Y counts (Claude, gpt-oss): dependency {g['Y_counts']['dependency']}, by law {g['Y_counts']['by_law']}.")
    lines += ["", "Models: " + "; ".join(f"{m} {d or 'not available'}" for m, d in res["models"].items())]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main(sys.argv)
