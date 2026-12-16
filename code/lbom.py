"""lbom: a legal bill of materials builder (standard library only).

Commands (data paths are relative to the folder that holds code/, wherever you run from;
in this workspace that is papers/legal-bom/):
    python -I code/lbom.py fetch URL REL_PATH_UNDER_data/raw
    python -I code/lbom.py capture ID URL [--wayback TIMESTAMP]
    python -I code/lbom.py discover CAPTURE.json... --out data/candidates.json
    python -I code/lbom.py build SCENARIO.json --out BOM.cdx.json [--mmd F] [--md F]
    python -I code/lbom.py diff OLD.cdx.json NEW.cdx.json
    python -I code/lbom.py textdiff OLD_CAPTURE.json NEW_CAPTURE.json
    python -I code/lbom.py validate BOM.cdx.json
    python -I code/lbom.py manifest data/scenario_config.json --out captures/MANIFEST.csv
    python -E -P code/lbom.py refetch captures/MANIFEST.csv   (PDFs need PyMuPDF)

Downloaded pages are untrusted data: they are parsed, never executed.
"""
import argparse, csv, difflib, gzip, hashlib, json, re, sys, time, uuid
import urllib.error, urllib.parse, urllib.request, urllib.robotparser
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

HOME = Path(__file__).resolve().parent.parent          # the folder that holds code/ (papers/legal-bom)
RAW = HOME / "data" / "raw"
UA = "Mozilla/5.0 (compatible; academic-research-lbom/0.1)"
PAUSE = 1.5  # seconds between network requests (rule: at least 1 s)
SPEC = "1.6"

# --------------------------------------------------------------------- capture

_last_request = [0.0]
_robots = {}


def _get(url):
    wait = PAUSE - (time.monotonic() - _last_request[0])
    if wait > 0:
        time.sleep(wait)
    _last_request[0] = time.monotonic()
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, b""


def robots_allows(url):
    p = urllib.parse.urlsplit(url)
    base = f"{p.scheme}://{p.netloc}"
    if base not in _robots:
        status, body = _get(base + "/robots.txt")
        rp = None
        if status == 200:
            rp = urllib.robotparser.RobotFileParser()
            rp.parse(body.decode("utf-8", "replace").splitlines())
        _robots[base] = rp  # no robots.txt (e.g. 404): allowed by convention
    rp = _robots[base]
    return rp.can_fetch(UA, url) if rp else True


def fetch(url, rel):
    """Return the bytes of url, cached at data/raw/<rel>; log new fetches in manifest.csv."""
    path = RAW / rel
    if path.exists():
        return path.read_bytes()
    if not robots_allows(url):
        raise PermissionError(f"robots.txt disallows {url}")
    status, body = _get(url)
    if status != 200:  # never retry or work around a refusal
        raise RuntimeError(f"HTTP {status} for {url}")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(body)
    manifest = RAW / "manifest.csv"
    new = not manifest.exists()
    with manifest.open("a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["url", "retrieved_at", "sha256", "path"])
        w.writerow([url, datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    hashlib.sha256(body).hexdigest(), path.relative_to(HOME).as_posix()])
    return body


class _Text(HTMLParser):
    SKIP = {"script", "style", "noscript", "template", "svg", "head", "nav", "footer"}  # drop site chrome
    BLOCK = {"p", "div", "br", "li", "ul", "ol", "h1", "h2", "h3", "h4", "h5", "h6",
             "tr", "td", "th", "section", "article", "header", "footer", "table", "blockquote"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.links, self._skip, self._href, self._anchor = [], [], 0, None, []

    def handle_starttag(self, tag, attrs):
        if tag in self.SKIP:
            self._skip += 1
        elif tag in self.BLOCK:
            self.parts.append("\n")
        if tag == "a" and not self._skip:
            self._href, self._anchor = dict(attrs).get("href"), []

    def handle_endtag(self, tag):
        if tag in self.SKIP:
            self._skip = max(0, self._skip - 1)
        elif tag in self.BLOCK:
            self.parts.append("\n")
        if tag == "a" and self._href:
            self.links.append({"href": self._href, "text": normalise("".join(self._anchor))})
            self._href = None

    def handle_data(self, data):
        data = re.sub(r"\s+", " ", data)  # source line breaks are not paragraph breaks; block tags are
        if not self._skip:
            self.parts.append(data)
            if self._href:
                self._anchor.append(data)


def normalise(text):
    """Collapse whitespace within lines and drop empty lines."""
    lines = (re.sub(r"\s+", " ", ln).strip() for ln in text.splitlines())
    return "\n".join(ln for ln in lines if ln)


def extract(html):
    p = _Text()
    p.feed(html)
    p.close()
    return normalise("".join(p.parts)), p.links


def text_hash(text):
    """SHA-256 of the text with all whitespace (line breaks included) collapsed to single spaces,
    so that re-flowed paragraphs hash the same."""
    return hashlib.sha256(" ".join(text.split()).encode("utf-8")).hexdigest()


_MONTH = r"(?:January|February|March|April|May|June|July|August|September|October|November|December)"
DATE_RE = re.compile(
    rf"(?:effective|last updated|last modified|updated|revised)(?: date| on| as of)?\s*[:\-]?\s*"
    rf"({_MONTH}\s+\d{{1,2}}(?:st|nd|rd|th)?,?\s+\d{{4}}|\d{{1,2}}\s+{_MONTH}\s+\d{{4}}|\d{{4}}-\d{{2}}-\d{{2}})", re.I)


def effective_date(text):
    m = DATE_RE.search(text)
    return (m.group(1), m.group(0)) if m else (None, None)


def _wayback_url(url, ts):
    return f"https://web.archive.org/web/{ts}id_/{url}"


def _resolve(href, url):
    # Wayback id_ pages can still carry archive-prefixed links; recover the original target.
    full = urllib.parse.urljoin(url, href)
    m = re.match(r"https?://web\.archive\.org/web/\d+[a-z_]*/(.+)", full)
    return m.group(1) if m else full


def _to_text(body):
    """Text and links of one raw file: gzip is undone, PDFs go through PyMuPDF, HTML through the
    parser, anything else is plain text."""
    if body[:2] == b"\x1f\x8b":  # Wayback sometimes stores the original gzip-encoded body
        body = gzip.decompress(body)
    if body[:5] == b"%PDF-":
        import fitz  # PyMuPDF, already installed (user site-packages): run with -E -P
        with fitz.open(stream=body, filetype="pdf") as doc:
            return normalise("\n".join(page.get_text() for page in doc)), []
    s = body.decode("utf-8", "replace")
    if re.search(r"<(?:html|body|div|p)\b", s[:5000], re.I):
        return extract(s)
    return normalise(s), []


MANIFESTS = [RAW / "manifest.csv", HOME / "refs" / "raw" / "manifest.csv", HOME.parent.parent / "data" / "raw" / "manifest.csv"]


def _provenance(body):
    """Find the manifest row of a cached file by its SHA-256 (our manifest, the Researcher's, the root one)."""
    digest = hashlib.sha256(body).hexdigest()
    for m in MANIFESTS:
        if m.exists():
            for r in csv.DictReader(m.open(encoding="utf-8")):
                if r.get("sha256") == digest:
                    return r["url"], r.get("retrieved_at") or r.get("retrieved_at_utc")
    return None, None


def capture(doc_id, url, wayback=None, files=None):
    """Capture a document from the network (live or Wayback id_) or from cached files (read-only).
    Several files (e.g. two provisions of one Act) are joined into one text."""
    if files:
        raws = []
        for f in files:
            path = (HOME / f).resolve()
            body = path.read_bytes()
            src, when = _provenance(body)
            if not src:
                raise ValueError(f"{f}: no manifest row with this SHA-256; provenance unknown")
            raws.append((body, path, src, when))
    else:
        src = _wayback_url(url, wayback) if wayback else url
        rel = f"wayback/{doc_id}_{wayback}.html" if wayback else f"live/{doc_id}.html"
        body = fetch(src, rel)
        raws = [(body, RAW / rel, src, _provenance(body)[1])]
    texts, links = [], []
    for body, *_ in raws:
        t, l = _to_text(body)
        texts.append(t)
        links += l
    text = "\n".join(texts)
    date, date_snippet = effective_date(text)
    stamp = re.search(r"/web/(\d{14})", raws[0][2] or "")
    raw_files = [{"path": p.relative_to(HOME).as_posix() if p.is_relative_to(HOME) else str(p),
                  "sha256": hashlib.sha256(b).hexdigest(), "source_url": s_, "retrieved_at": w}
                 for b, p, s_, w in raws]
    cap = {
        "id": doc_id, "url": url, "source_url": raws[0][2],
        "wayback_timestamp": stamp.group(1) if stamp else None,
        "retrieved_at": raws[0][3], "raw_path": raw_files[0]["path"], "raw_sha256": raw_files[0]["sha256"],
        "raw_files": raw_files, "text_sha256": text_hash(text),
        "effective_date": date, "effective_date_snippet": date_snippet,
        "links": [{"href": _resolve(l["href"], url), "text": l["text"]} for l in links if l["href"]],
        "text": text,
    }
    out = HOME / "data" / "captures" / f"{doc_id}_{cap['wayback_timestamp'] or ('file' if files else 'live')}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(cap, indent=1, ensure_ascii=False), encoding="utf-8")
    return cap, out


# ------------------------------------------- public manifest and re-download

MANIFEST_FIELDS = ["id", "part", "document_url", "source_url", "wayback_timestamp", "retrieved_at",
                   "raw_sha256", "text_sha256", "capture_file"]


def manifest_rows(cfg):
    """One row per raw file of each captured document. text_sha256 is the hash of the normalised
    text of the whole capture (all its parts joined), so it repeats on every part of a document."""
    rows = []
    for doc_id, rel in cfg["captures"].items():
        cap = json.loads((HOME / rel).read_text(encoding="utf-8"))
        for n, f in enumerate(cap["raw_files"], 1):
            rows.append({"id": doc_id, "part": n, "document_url": cap["url"], "source_url": f["source_url"],
                         "wayback_timestamp": (re.search(r"/web/(\d{14})", f["source_url"]) or [None, ""])[1],
                         "retrieved_at": f["retrieved_at"], "raw_sha256": f["sha256"],
                         "text_sha256": cap["text_sha256"], "capture_file": rel})
    return rows


def refetch(manifest_csv):
    """Re-download every capture listed in the manifest from its public URL (robots.txt obeyed, at
    least PAUSE seconds between requests, cached under data/raw/refetch/), rebuild the capture file
    and compare hashes. A refusal (e.g. HTTP 403) is reported, never worked around."""
    docs = {}
    for r in csv.DictReader(Path(manifest_csv).open(encoding="utf-8")):
        docs.setdefault(r["id"], []).append(r)
    results = []
    for doc_id, parts in docs.items():
        res = {"id": doc_id, "raw_match": [], "text_match": None, "error": None}
        try:
            paths = []
            for r in parts:
                rel = f"refetch/{doc_id}_{r['part']}"
                body = fetch(r["source_url"], rel)
                res["raw_match"].append(hashlib.sha256(body).hexdigest() == r["raw_sha256"])
                paths.append((RAW / rel).relative_to(HOME).as_posix())
            cap, out = capture(doc_id, parts[0]["document_url"], files=paths)
            # keep the original retrieval times (the hashes are checked against them); note the re-download
            cap["retrieved_at"] = parts[0]["retrieved_at"]
            for f, r in zip(cap["raw_files"], parts):
                f["retrieved_at"] = r["retrieved_at"]
            cap["refetched_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
            target = HOME / parts[0]["capture_file"]
            target.write_text(json.dumps(cap, indent=1, ensure_ascii=False), encoding="utf-8")
            if out.resolve() != target.resolve():
                out.unlink()
            res["text_match"] = cap["text_sha256"] == parts[0]["text_sha256"]
        except (PermissionError, RuntimeError, OSError, ValueError) as e:
            res["error"] = str(e)
        results.append(res)
    return results


# --------------------------------------------------------- dependency discovery

LEGAL_LINK = re.compile(r"terms|polic|privacy|legal|agreement|conditions|acceptable|guideline|notice", re.I)
PATTERNS = {
    "incorporation": re.compile(
        r"incorporat(?:ed|es?) (?:[\w“”\"]+ ){0,5}by reference|form(?:s)? (?:a )?part of|subject to|in addition to|"
        r"together with|supplement(?:s|al)? (?:to )?|governed by the(?! laws?)|apply to your use", re.I),
    "governing_law": re.compile(
        r"governed by (?:and construed in accordance with )?the laws? of[^.;]{0,80}|governing law|"
        r"exclusive jurisdiction|(?:state|federal) courts? (?:located )?in[^.;]{0,60}|venue|"
        r"binding arbitration|arbitration (?:rules|agreement)|class action waiver", re.I),
    # Named instruments; case-sensitive so that "to act" is not an Act.
    "statutory_ref": re.compile(
        r"\b\d+\s+U\.?S\.?C\.?\s*§*\s*\d+|\b(?:[A-Z][a-zA-Z]+ ){1,6}Act(?: of)?(?: \d{4})?\b|"
        r"\b(?:Regulation|Directive) \(EU\) \d{4}/\d+"),
    # "section 13", "s 13(2)", "Schedule 2": may be a statute or the document's own clause; a human decides.
    "section_ref": re.compile(r"\b(?:[Ss]ections?|SECTIONS?|ss?\.?)\s+\d+[A-Z]?(?:\.\d+)*(?:\(\w+\))*|"
                              r"\bSchedule\s+\d+\b"),
}


def _sentences(text):
    """Yield (offset, sentence) pairs; sentences split on line breaks and full stops."""
    for m in re.finditer(r"[^\n]+", text):
        line, base = m.group(0), m.start()
        start = 0
        for s in re.finditer(r"(?<=[.;?!])\s+(?=[A-Z(\"'])", line):
            yield base + start, line[start:s.start()]
            start = s.end()
        yield base + start, line[start:]


def _clip(sentence, a, b, width=300):
    if len(sentence) <= width:
        return sentence
    lo = max(0, (a + b) // 2 - width // 2)
    return ("..." if lo else "") + sentence[lo:lo + width] + ("..." if lo + width < len(sentence) else "")


def discover(cap):
    """Return candidate dependencies of one capture, each with its exact evidence snippet."""
    out, seen = [], set()

    def add(kind, match, snippet, offset, target=None):
        key = (kind, match.lower(), snippet)
        if key in seen:
            return
        seen.add(key)
        out.append({"source": cap["id"], "source_text_sha256": cap["text_sha256"], "kind": kind,
                    "match": match, "target": target, "snippet": snippet, "offset": offset,
                    "confirmed": False})

    text = cap["text"]
    for link in cap["links"]:
        href, anchor = link["href"], link["text"]
        if not href.startswith("http") or not (LEGAL_LINK.search(href) or LEGAL_LINK.search(anchor)):
            continue
        if href.split("#")[0].rstrip("/") == cap["url"].rstrip("/"):
            continue  # link to itself
        i = text.find(anchor) if anchor else -1
        snippet = next((s for o, s in _sentences(text) if o <= i < o + len(s) + 1), anchor) if i >= 0 else anchor
        add("link", anchor or href, snippet, i, href)
    for off, sent in _sentences(text):
        for kind, rx in PATTERNS.items():
            for m in rx.finditer(sent):
                add(kind, m.group(0).strip(), _clip(sent, m.start(), m.end()), off + m.start())
    out.sort(key=lambda c: (c["source"], c["offset"]))
    for n, c in enumerate(out, 1):
        c["id"] = f"{c['source']}:c{n:03d}"
    return out


# ------------------------------------------------------------- CycloneDX 1.6

# Scenario advisory states -> CycloneDX 1.6 vulnerability.analysis.state (impactAnalysisState).
STATE = {"affected": "exploitable", "not_affected": "not_affected",
         "under_investigation": "in_triage"}
ROOT_REF = "scenario"


JUSTIFICATIONS = {"code_not_present", "code_not_reachable", "requires_configuration", "requires_dependency",
                  "requires_environment", "protected_by_compiler", "protected_at_runtime",
                  "protected_at_perimeter", "protected_by_mitigating_control"}


def _prop(name, value):
    return {"name": name, "value": value}


def build(scn, base=HOME):
    """Build a CycloneDX 1.6 BOM dict from a scenario dict. Only confirmed dependencies are used.
    CycloneDX dependencies have no edge type, so each edge's relation and evidence ride along as a
    JSON-valued lbom:dependency property on the depending component."""
    comps, props_by = [], {}
    deps = {c["id"]: [] for c in scn["components"]}
    kinds = {c["id"]: c["kind"] for c in scn["components"]}
    no_text = {c["id"] for c in scn["components"] if not c.get("capture") and not c.get("sha256")}
    for d in scn.get("dependencies", []):
        if d.get("confirmed") is True and d.get("annotation"):  # recorded, but not a dependency
            props_by.setdefault(d["from"], []).append(_prop("lbom:annotation", json.dumps(
                {k: d.get(k) for k in ("id", "relation", "to", "evidence", "pinpoint")}, ensure_ascii=False)))
        elif d.get("confirmed") is True:
            if d["to"] not in deps[d["from"]]:  # dependsOn items must be unique
                deps[d["from"]].append(d["to"])
            props_by.setdefault(d["from"], []).append(_prop("lbom:dependency", json.dumps(
                {k: d.get(k) for k in ("id", "relation", "edge_class", "edge_class_review", "conditional",
                                                    "unconditional_basis", "b2_id", "to", "evidence", "pinpoint", "added_by")
                 if d.get(k)},
                ensure_ascii=False)))
            if d.get("edge_class") and d["from"] in kinds and d["to"] in kinds and kinds[evidenced_in(d, no_text)] in BASIS_OF_KIND:
                props_by[d["from"]].append(_prop("lbom:basis", json.dumps(basis_record(d, kinds, no_text), ensure_ascii=False)))
    for c in scn["components"]:
        cap = json.loads((base / c["capture"]).read_text(encoding="utf-8")) if c.get("capture") else {}
        digest = c.get("sha256") or cap.get("text_sha256")
        comp = {"type": "data", "bom-ref": c["id"], "name": c["title"]}
        version = c.get("version") or cap.get("effective_date") or cap.get("wayback_timestamp")
        if version:
            comp["version"] = version
        if c.get("issuer"):
            comp["publisher"] = c["issuer"]
        if c.get("why"):
            comp["description"] = c["why"]
        if digest:
            comp["hashes"] = [{"alg": "SHA-256", "content": digest}]
        url = c.get("url") or cap.get("url")
        refs = [{"type": "website", "url": url}] if url else []
        for f in cap.get("raw_files") or ([{"source_url": cap["source_url"]}] if cap.get("source_url") else []):
            if f.get("source_url") and f["source_url"] != url:
                refs.append({"type": "evidence", "url": f["source_url"], "comment": "captured copy"})
        if refs:
            comp["externalReferences"] = refs
        props = [_prop("lbom:kind", c["kind"])] + ([] if digest else [_prop("lbom:capture", "not captured: no text, no hash")])
        for k in ("layer", "status", "version_note"):
            if c.get(k):
                props.append(_prop(f"lbom:{k}", c[k]))
        for k in ("retrieved_at", "wayback_timestamp", "raw_sha256"):
            if cap.get(k):
                props.append(_prop(f"lbom:{k}", cap[k]))
        comp["properties"] = props + props_by.get(c["id"], [])
        comps.append(comp)
    depended = {t for ts in deps.values() for t in ts}
    # The transaction's own agreements, if the scenario names them; otherwise every top-level component.
    top = scn.get("entry") or [c["id"] for c in scn["components"] if c["id"] not in depended]
    dependencies = [{"ref": ROOT_REF, "dependsOn": top}] + [
        {"ref": k, "dependsOn": v} for k, v in deps.items()]
    vulns = []
    for a in scn.get("advisories", []):
        analysis = {"state": STATE[a["state"]], "detail": a["justification"]}
        if a.get("cdx_justification") in JUSTIFICATIONS:
            analysis["justification"] = a["cdx_justification"]
        v = {"bom-ref": a["id"], "id": a["id"], "source": {"name": a["source_id"]},
             "description": a["issue"], "analysis": analysis,
             "affects": [{"ref": r} for r in a["affects"]]}
        if a.get("proposed_state"):
            v["properties"] = [_prop("lbom:proposed_state", a["proposed_state"])]
        if a.get("state_as_at"):
            v.setdefault("properties", []).append(_prop("lbom:state_as_at", a["state_as_at"]))
        if a.get("effective_from"):
            v.setdefault("properties", []).append(_prop("lbom:effective_from", a["effective_from"]))
        vulns.append(v)
    seed = json.dumps(scn, sort_keys=True)
    bom = {
        "bomFormat": "CycloneDX", "specVersion": SPEC,
        "serialNumber": f"urn:uuid:{uuid.uuid5(uuid.NAMESPACE_URL, seed)}", "version": 1,
        "metadata": {
            "timestamp": scn.get("as_of") or datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "tools": {"components": [{"type": "application", "name": "lbom", "version": "0.2"}]},
            "component": {"type": "application", "bom-ref": ROOT_REF, "name": scn["name"]},
        },
        "components": comps,
        "dependencies": dependencies,
    }
    if vulns:
        bom["vulnerabilities"] = vulns
    return bom


def edges(bom):
    """(from, to, relation) for every confirmed edge, read back from the lbom:dependency properties."""
    out = []
    for c in bom["components"]:
        for p in c.get("properties", []):
            if p["name"] == "lbom:dependency":
                d = json.loads(p["value"])
                out.append((c["bom-ref"], d["to"], d["relation"]))
    return out


def annotations(bom):
    """(from, to, relation) for every lbom:annotation (recorded relations that are not dependencies)."""
    return [(c["bom-ref"], json.loads(p["value"])["to"], json.loads(p["value"])["relation"])
            for c in bom["components"] for p in c.get("properties", []) if p["name"] == "lbom:annotation"]


def conditional_edges(bom):
    """(from, to, relation) for every dependency marked conditional (its source is a stand-in, or B2 states
    a condition)."""
    out = []
    for c in bom["components"]:
        for p in c.get("properties", []):
            if p["name"] == "lbom:dependency" and json.loads(p["value"]).get("conditional"):
                d = json.loads(p["value"])
                out.append((c["bom-ref"], d["to"], d["relation"]))
    return out


def edge_classes(bom):
    """{(from, to, relation): edge_class} for every confirmed edge that carries a class."""
    out = {}
    for c in bom["components"]:
        for p in c.get("properties", []):
            if p["name"] == "lbom:dependency":
                d = json.loads(p["value"])
                if d.get("edge_class"):
                    out[(c["bom-ref"], d["to"], d["relation"])] = d["edge_class"]
    return out


def prop(comp, name):
    return next((p["value"] for p in comp.get("properties", []) if p["name"] == name), None)


# ------------------------------------------------- scenario from sources.md (Part B)

# regulated_by (round 10): a statute or regulator governs the contract or its performance without writing
# terms into it. It runs contract -> law, like implied_by_law.
# Every edge runs from the dependent source to the source it depends on (round 13), so dependsOn reads
# "the contract depends on the statute". overridden_by replaced overrides, which ran the other way.
RELATIONS = ("incorporates", "subject_to", "governed_by", "implied_by_law", "overridden_by", "regulated_by")
# Edge class per relation (TASKS.md Revision 3 B). A B2 row touching a B1 "CONTEXT ONLY" component, or whose
# relation text says "context", is not a dependency: it is recorded as an annotation (review-v3 A5).
EDGE_CLASS = {"incorporates": "express", "subject_to": "express", "governed_by": "express",
              "implied_by_law": "by_law", "overridden_by": "by_law", "regulated_by": "by_law"}
STATES = ("not_affected", "under_investigation", "affected")  # longest first: "affected" is a suffix
# Second attribute (round 9): the evidential basis of an edge is the kind of the document whose words
# evidence it. The edge class above stays derived from the relation, so earlier counts stay comparable.
BASIS_OF_KIND = {"contract_terms": "contract", "policy": "contract", "notice": "contract", "arbitral_rules": "contract",
                 "statute": "legislation", "foreign_law": "legislation", "regulatory_guidance": "regulatory",
                 "industry_code": "other"}
CLASS_BASES = {"express": {"contract"}, "by_law": {"legislation", "regulatory"}}  # bases each class presumes


def evidenced_in(d, no_text=()):
    """The component whose words evidence an edge: the target for implied_by_law, regulated_by and
    overridden_by (the law, or the overriding clause, acts on the source); the target when the source has no text of its own (a stand-in or an uncaptured document,
    in no_text); the source otherwise (the clause or provision that creates the relation)."""
    return d["to"] if d["relation"] in ("implied_by_law", "regulated_by", "overridden_by") or d["from"] in no_text else d["from"]


def basis_record(d, kinds, no_text=()):
    basis = BASIS_OF_KIND[kinds[evidenced_in(d, no_text)]]
    return {"id": d["id"], "evidential_basis": basis, "relation_type": d["relation"], "evidenced_in": evidenced_in(d, no_text),
            "class_agrees": basis in CLASS_BASES[d["edge_class"]], **({"note": d["basis_note"]} if d.get("basis_note") else {})}


def md_table(md, heading):
    """Rows of the first markdown table under `heading`, as dicts keyed by the header cells."""
    sec = md.split(heading, 1)[1]
    sec = re.split(r"\n#{1,2} ", sec, maxsplit=1)[0]
    lines = [ln.strip() for ln in sec.splitlines() if ln.strip().startswith("|")]
    head = [h.strip() for h in lines[0].strip("|").split("|")]
    rows = []
    for ln in lines[2:]:
        cells = [c.strip() for c in ln.strip("|").split("|")]
        if len(cells) != len(head):  # trust boundary: a malformed row must not be half-read
            raise ValueError(f"{heading}: row has {len(cells)} cells, header has {len(head)}: {ln[:80]}")
        rows.append(dict(zip(head, cells)))
    return rows


def _ids_in(cell, known):
    found = sorted((m.start(), k) for k in known for m in re.finditer(rf"\b{re.escape(k)}\b", cell))
    out = []
    for _, k in found:
        if k not in out:
            out.append(k)
    return out


def scenario_from_sources(md, cfg):
    """Build the scenario dict from sources.md Part B (B1 components, B2 dependencies, B3 advisories).
    Text is copied verbatim. A B2 row becomes confirmed only if it has a relation type and quoted
    evidencing words, and cfg does not hold it back; cfg carries only engineering data (captures,
    layers, short version labels) and the hold-backs, each with a reason."""
    comps, ids = [], []
    for r in md_table(md, "## B1. Components"):
        cid = r["id"]
        ids.append(cid)
        status = re.match(r"\s*(captured|referenced|stand_in)", r["status"]).group(1)
        url = next((u for u in re.findall(r"https?://[^\s)`;,]+", r["official URL"]) if "<" not in u), None)
        c = {"id": cid, "title": r["title"], "kind": r["kind"], "issuer": r["issuer"], "url": url,
             "status": status, "version_note": r["version / effective date"], "why": r["why in the stack"],
             "layer": cfg["layers"][cid], "version": cfg["versions"].get(cid)}
        if status == "captured":
            c["capture"] = cfg["captures"][cid]
        comps.append({k: v for k, v in c.items() if v is not None})
    context = {c["id"] for c in comps if "CONTEXT ONLY" in c.get("why", "")}
    stand_ins = {c["id"] for c in comps if c["status"] == "stand_in"}
    deps, prev_evidence = [], None
    for r in md_table(md, "## B2. Dependencies"):
        ends = _ids_in(r["from → to"], ids)
        rel = re.match(r"[\s*]*(" + "|".join(RELATIONS) + r")\b", r["relation"])  # B2 may bold a revised type
        evidence = r["exact evidencing words"]
        if evidence.lower().startswith("same words as above") and prev_evidence:
            evidence = prev_evidence
        prev_evidence = evidence
        held = cfg.get("hold_back", {}).get(r["id"]) or (
            "B2: dropped in round 10" if "DROPPED" in r["pinpoint"] else None)
        d = {"id": r["id"], "from": ends[0], "to": ends[1], "relation": rel.group(1) if rel else None,
             "relation_text": r["relation"], "evidence": evidence, "pinpoint": r["pinpoint"],
             "confirmed": bool(rel) and '"' in evidence and not held}
        if rel:
            if context & set(ends[:2]) or "context" in r["relation"]:
                d["annotation"] = True
            else:
                d["edge_class"] = EDGE_CLASS[d["relation"]]
            if r["id"] in cfg.get("basis_notes", {}):
                d["basis_note"] = cfg["basis_notes"][r["id"]]
            if r["id"] in cfg.get("edge_class_review", {}):
                d["edge_class_review"] = cfg["edge_class_review"][r["id"]]
            if r["id"] in cfg.get("conditional", {}):  # a condition stated in words (B2 or an author decision; cfg)
                d["conditional"] = cfg["conditional"][r["id"]]
            elif ends[0] in stand_ins and r["id"] in cfg.get("unconditional", {}):
                d["unconditional_basis"] = cfg["unconditional"][r["id"]]
            elif ends[0] in stand_ins:
                d["conditional"] = "source is a stand-in: no text, so no evidencing words of its own"
            added = re.search(r"Added in round \d+", r["pinpoint"])
            if added:  # not part of B2 as scored (data/b2_frozen.json)
                d["added_by"] = f"B2 row marked \"{added.group(0)}\""
            revised = re.search(r"Revised in round \d+", r["pinpoint"])
            if revised:
                d["revised_in"] = revised.group(0)
            cp = re.search(r"2027 counterpart(?: of (\w+))?", r["relation"])
            if cp:  # round-13 rows say only "2027 counterpart"; their id is the 2026 id plus _2027
                d["counterpart_of"] = cp.group(1) or r["id"].removesuffix("_2027")
        if not rel:
            d["not_confirmed_because"] = "no relation type in B2 (not an edge)"
        elif held:
            d["not_confirmed_because"] = held
        deps.append(d)
    by_id = {d["id"]: d for d in deps}
    for rid, src in cfg.get("evidence_as_row", {}).items():  # a row whose B2 evidence says "as in" another row
        d = by_id[rid]
        d.update(b2_evidence=d["evidence"], b2_pinpoint=d["pinpoint"], evidence=by_id[src]["evidence"],
                 pinpoint=by_id[src]["pinpoint"], evidence_as_row=src)
    renames = cfg.get("id_renames", {})  # B2 keeps the old ids; the bill uses ids that read in edge direction
    for d in deps:  # done last, so every cfg key above stays a B2 id
        if d["id"] in renames:
            d["b2_id"], d["id"] = d["id"], renames[d["id"]]
        for k in ("counterpart_of", "evidence_as_row"):
            if d.get(k) in renames:
                d[k] = renames[d[k]]
    advs = []
    for r in md_table(md, "## B3. Advisories"):
        state = next(s for s in STATES if r["proposed state"].strip().startswith(s))
        just = re.search(r"`(" + "|".join(JUSTIFICATIONS) + r")`", r["justification"])
        advs.append({"id": r["id"], "affects": _ids_in(r["affected component(s)"], ids),
                     "source_id": r["authority (source ID)"], "issue": r["issue (one sentence)"],
                     "state": state, "proposed_state": r["proposed state"], "justification": r["justification"],
                     **({"cdx_justification": just.group(1)} if just else {})})
    for a in advs:  # states are assessed at the bill's date; an advisory may take effect later (cfg)
        a["state_as_at"] = cfg["as_of"][:10]
        a["effective_from"] = cfg.get("advisory_effective_from", {}).get(a["id"])
    for a in advs:  # an author decision recorded in cfg replaces a B3 state and justification; B3's state is kept
        o = cfg.get("advisory_overrides", {}).get(a["id"])
        if o:
            a.update(b3_state=a["state"], state=o["state"], proposed_state=o["state"], source_id=o["authority"],
                     justification=o["justification"], override_basis=o["basis"])
    # The base bill (cfg as_of) leaves out the rows that are later-version counterparts; see counterpart_bill.
    return {"name": cfg["name"], "as_of": cfg["as_of"], "entry": cfg.get("entry"), "components": comps,
            "dependencies": [d for d in deps if not d.get("counterpart_of")],
            "counterparts": [d for d in deps if d.get("counterpart_of")], "advisories": advs}


def counterpart_bill(scn, cfg_bill):
    """The same scenario as at a later date, by one rule and no hand edits: every B2 row that names
    itself the "2027 counterpart of" another row takes that row's place. Components are unchanged."""
    v = json.loads(json.dumps(scn))
    v["name"], v["as_of"] = cfg_bill["name"], cfg_bill["as_of"]
    cps = v.pop("counterparts")
    replaced = {d["counterpart_of"] for d in cps}
    assert replaced <= {d["id"] for d in v["dependencies"]}, "counterpart of an unknown row"
    v["dependencies"] = [d for d in v["dependencies"] if d["id"] not in replaced] + cps
    return v


# ------------------------------------------------ discovery measured against B2

def _norm(s):
    s = s.replace("\u201c", '"').replace("\u201d", '"').replace("\u2019", "'").replace("\u2018", "'")
    return " ".join(s.lower().replace("...", " ").split())


def match_b2(cands, scn, window=50):
    """Which confirmed B2 edges the deterministic discovery found, and which candidates no B2 edge
    uses. A candidate matches an edge when a 50-character stretch of one evidence text occurs in the
    other (snippets are clipped sentences, B2 evidence may span several sentences)."""
    def quoted(ev):
        parts = re.findall(r'"([^"]{15,})"', ev.replace("\u201c", '"').replace("\u201d", '"'))
        return [_norm(p) for p in parts] or [_norm(ev)]

    def hit(snippet, segs):
        sn = _norm(snippet)
        return any(sn[:window] in g or g[:window] in sn for g in segs)

    captured = {c["id"] for c in scn["components"] if c.get("capture")}
    edges_ = [d for d in scn["dependencies"] if d["confirmed"] and not d.get("added_by")]  # B2 rows only
    found, missed, used = [], [], set()
    for d in edges_:
        segs = quoted(d["evidence"])
        ms = [c["id"] for c in cands if c["source"] in (d["from"], d["to"]) and hit(c["snippet"], segs)]
        searchable = d["from"] in captured or d["to"] in captured
        (found if ms else missed).append({"id": d["id"], "candidates": ms, "searchable": searchable})
        used.update(ms)
    unused = [c["id"] for c in cands if c["id"] not in used and c["kind"] != "section_ref"]
    rel_of = {d["id"]: d["relation"] for d in edges_}
    by_relation = {}
    for x in found + missed:
        f, t = by_relation.get(rel_of[x["id"]], (0, 0))
        by_relation[rel_of[x["id"]]] = (f + bool(x["candidates"]), t + 1)
    by_kind = {}
    for c in cands:
        u, t = by_kind.get(c["kind"], (0, 0))
        by_kind[c["kind"]] = (u + (c["id"] in used), t + 1)
    return {"edges": len(edges_), "by_relation_found_total": by_relation,
            "candidates_by_kind_used_total": by_kind, "found": found, "missed": missed,
            "candidates": len(cands), "candidates_used": len(used),
            "candidates_unused_excluding_section_ref": unused}


# ------------------------------------------------------------- verifier (deterministic)

def quoted_segments(evidence, min_len=15):
    """The quoted words of an evidence cell: text between straight double quotes (pieces either side of a
    nested quotation count separately), split at ellipses; pieces under min_len characters are dropped."""
    pieces = evidence.split('"')[1::2]
    return [p.strip() for q in pieces for p in re.split(r"\.\.\.|…", q) if len(p.strip()) >= min_len]


def cited_numbers(pinpoint):
    """Section, paragraph and footnote numbers cited in a pinpoint ("s 14(2)", "ss 3, 11, 12", "para 1.2",
    "fn 3"), as their base numbers. Years and other bare numbers are ignored."""
    out = []
    for m in re.finditer(r"\b(?:ss?|para|paras|fn|section)\.? ((?:\d+(?:\.\d+)*)(?:\([^)]*\))*(?:\s*(?:,|and|–|-)\s*\d+(?:\.\d+)*(?:\([^)]*\))*)*)", pinpoint):
        out += re.findall(r"(?<![\d(.])\d+(?:\.\d+)*", re.sub(r"\([^)]*\)", "", m.group(1)))
    return list(dict.fromkeys(out))


def _number_in(num, text):
    """A cited number counts as present when a line of the capture starts with it (a heading or a
    numbered provision), not followed by another digit."""
    return re.search(rf"(?m)^[ \t]*{re.escape(num)}(?![\d])", text) is not None


def verify_edges(scn, bom, base=HOME):
    """For every confirmed dependency: (a) each quoted segment of its evidence occurs verbatim, whitespace
    normalised only, in a hashed capture of one of the edge's two documents (the evidencing document first;
    a 2027 counterpart row quotes both ends); (b) each capture so used has the text hash the bill records;
    (c) every number cited in the pinpoint opens a line of one of those captures. Each check is pass, fail,
    or not_checkable (no capture of either end, no quoted words, no number cited)."""
    comps = {c["id"]: c for c in scn["components"]}
    bill_hash = {c["bom-ref"]: (c.get("hashes") or [{}])[0].get("content") for c in bom["components"]}
    rows = []
    for d in scn["dependencies"]:
        if not d.get("confirmed") or d.get("annotation"):
            continue
        doc = evidenced_in(d, {i for i, c in comps.items() if not c.get("capture")})
        r = {"id": d["id"], "evidenced_in": doc}
        texts = {i: json.loads((base / comps[i]["capture"]).read_text(encoding="utf-8"))["text"]
                 for i in dict.fromkeys([doc, d["to"] if doc == d["from"] else d["from"]]) if comps[i].get("capture")}
        if not texts:
            r.update(a="not_checkable", b="not_checkable", c="not_checkable", note="no capture of either end")
            rows.append(r)
            continue
        # U+2011 (non-breaking hyphen) is read as "-"; nothing else is loosened
        flat = {i: " ".join(t.replace("\u2011", "-").split()) for i, t in texts.items()}
        segs = quoted_segments(d["evidence"])
        where = {s_: next((i for i in flat if " ".join(s_.replace("\u2011", "-").split()) in flat[i]), None) for s_ in segs}
        missing = [s_ for s_, i in where.items() if i is None]
        r["a"] = "not_checkable" if not segs else "fail" if missing else "pass"
        r["found_in"] = sorted({i for i in where.values() if i})
        if missing:
            typo = {i: f.translate(str.maketrans("\u201c\u201d\u2018\u2019\u2010", "\"\"''-")) for i, f in flat.items()}
            r["a_missing"] = [{"segment": s_, "found_after_normalising_quote_marks_and_other_hyphens":
                               any(" ".join(s_.split()) in t for t in typo.values())} for s_ in missing]
        used = r["found_in"] or [next(iter(texts))]
        r["b"] = "pass" if all(text_hash(texts[i]) == bill_hash.get(i) for i in used) else "fail"
        nums = cited_numbers(d.get("pinpoint") or "")
        absent = [n for n in nums if not any(_number_in(n, t) for t in texts.values())]
        r["c"] = "not_checkable" if not nums else "fail" if absent else "pass"
        if absent:
            r["c_absent"] = absent
        rows.append(r)
    counts = {k: {s_: sum(x[k] == s_ for x in rows) for s_ in ("pass", "fail", "not_checkable")} for k in "abc"}
    return {"edges": len(rows), "counts": counts, "rows": rows}


def check_structure(bom):
    """Structural checks used when the JSON schema cannot be loaded. Returns a list of problems."""
    errs = []
    if bom.get("bomFormat") != "CycloneDX" or bom.get("specVersion") != SPEC:
        errs.append("bomFormat/specVersion")
    refs = {c["bom-ref"] for c in bom.get("components", [])} | {bom["metadata"]["component"]["bom-ref"]}
    for d in bom.get("dependencies", []):
        for r in [d["ref"], *d.get("dependsOn", [])]:
            if r not in refs:
                errs.append(f"dangling dependency ref {r}")
    for v in bom.get("vulnerabilities", []):
        if v["analysis"]["state"] not in STATE.values():
            errs.append(f"bad state {v['analysis']['state']}")
        errs += [f"dangling affects ref {a['ref']}" for a in v["affects"] if a["ref"] not in refs]
    return errs


def validate(bom):
    """Validate against the cached official CycloneDX 1.6 JSON schema if the already-installed
    jsonschema package is present; always run the structural checks."""
    errs = check_structure(bom)
    sdir = RAW / "cyclonedx"
    try:
        import jsonschema, referencing, referencing.jsonschema
    except ImportError:
        return errs, "structural only (jsonschema not installed)"
    if not (sdir / "bom-1.6.schema.json").exists():
        return errs, "structural only (schema not cached)"
    res = [json.loads((sdir / f).read_text(encoding="utf-8")) for f in
           ("bom-1.6.schema.json", "spdx.schema.json", "jsf-0.82.schema.json")]
    reg = referencing.Registry().with_resources(  # local copies, keyed by their $id; no network
        [(s["$id"], referencing.Resource.from_contents(s, default_specification=referencing.jsonschema.DRAFT7))
         for s in res])
    v = jsonschema.Draft7Validator(res[0], registry=reg)
    errs += [f"schema: {e.json_path}: {e.message}" for e in v.iter_errors(bom)]
    return errs, "schema (bom-1.6.schema.json) + structural"


# ------------------------------------------------------------------------ diff

def diff(old, new):
    """Components whose hash changed, were added or removed, or whose own dependencies were re-pointed
    ("rewired"), and everything that depends on them, transitively (over the union of both BOMs'
    dependency graphs)."""
    def hashes(b):
        return {c["bom-ref"]: (c.get("hashes") or [{}])[0].get("content") for c in b["components"]}

    def outs(b):
        return {d["ref"]: set(d.get("dependsOn", [])) for d in b.get("dependencies", []) if d["ref"] != ROOT_REF}
    ho, hn = hashes(old), hashes(new)
    changed = sorted(r for r in ho.keys() & hn.keys() if ho[r] != hn[r])
    added, removed = sorted(hn.keys() - ho.keys()), sorted(ho.keys() - hn.keys())
    oo, on = outs(old), outs(new)
    rewired = {r: {"added": sorted(on[r] - oo[r]), "removed": sorted(oo[r] - on[r])}
               for r in sorted(oo.keys() & on.keys()) if oo[r] != on[r]}
    parents = {}
    for b in (old, new):
        for d in b.get("dependencies", []):
            for t in d.get("dependsOn", []):
                parents.setdefault(t, set()).add(d["ref"])
    impacted, queue = {}, [(r, [r]) for r in changed + added + removed + list(rewired)]
    while queue:
        node, path = queue.pop(0)
        for p in sorted(parents.get(node, ())):
            if p not in impacted and p not in path:
                impacted[p] = path + [p]
                queue.append((p, path + [p]))
    def reach(b):
        out_ = {d["ref"]: d.get("dependsOn", []) for d in b.get("dependencies", [])}
        seen, stack = set(), [ROOT_REF]
        while stack:
            for t in out_.get(stack.pop(), []):
                if t not in seen:
                    seen.add(t)
                    stack.append(t)
        return seen
    ro, rn = reach(old), reach(new)
    return {"changed": changed, "added": added, "removed": removed, "rewired": rewired,
            "now_reachable": sorted(rn - ro), "no_longer_reachable": sorted(ro - rn),
            "impacted": {k: " <- ".join(v) for k, v in sorted(impacted.items())}}


def candidate_diff(old, new):
    """Candidates proposed for one version and not the other, keyed on (kind, normalised snippet): the
    same patterns run over two captures, compared without any judgement about which matter."""
    def key(c):
        return (c["kind"], _norm(c["snippet"]))
    ko, kn = {key(c) for c in old}, {key(c) for c in new}
    pick = lambda cs, ks: [{k: c[k] for k in ("id", "kind", "match", "target", "snippet")} for c in cs if key(c) in ks]
    return {"old_total": len(old), "new_total": len(new), "in_both": len(ko & kn),
            "only_in_old": pick(old, ko - kn), "only_in_new": pick(new, kn - ko)}


def textdiff(old_cap, new_cap, context=1):
    """Sentence-level unified diff, so that a sentence moving between paragraphs is not a change."""
    def sents(cap):
        return [s for _, s in _sentences(cap["text"])]
    return list(difflib.unified_diff(
        sents(old_cap), sents(new_cap),
        f"{old_cap['id']}@{old_cap['wayback_timestamp']}", f"{new_cap['id']}@{new_cap['wayback_timestamp']}",
        n=context, lineterm=""))


# ---------------------------------------------------------------------- render

def _q(s):
    return s.replace('"', "'")


def render_mermaid(bom):
    lines = ["graph LR", f'  {ROOT_REF}["{_q(bom["metadata"]["component"]["name"])}"]']
    layers = {}
    for c in bom["components"]:
        layers.setdefault(prop(c, "lbom:layer") or "other", []).append(c)
    for layer, cs in layers.items():
        lines.append(f'  subgraph {layer}_layer["{layer} layer"]')
        for c in cs:
            status = prop(c, "lbom:status")
            tag = f" [{status}]" if status and status != "captured" else ""
            lines.append(f'    {c["bom-ref"]}["{_q(c["name"])}{_q(tag)}<br/>{_q(c.get("version", "undated"))}"]')
        lines.append("  end")
    rel = {}
    for f, t, r in edges(bom):
        rel.setdefault((f, t), []).append(r)
    for d in bom["dependencies"]:
        for t in d.get("dependsOn", []):
            label = ", ".join(rel.get((d["ref"], t), []))
            lines.append(f"  {d['ref']} -->|{label}| {t}" if label else f"  {d['ref']} --> {t}")
    for v in bom.get("vulnerabilities", []):
        lines.append(f'  {v["bom-ref"]}{{{{"{_q(v["id"])}: {v["analysis"]["state"]}"}}}}')
        lines += [f"  {v['bom-ref']} -.-> {a['ref']}" for a in v["affects"]]
    return "\n".join(lines) + "\n"


def dep_labels(bom):
    """{component: (["target (edge class[, conditional])", ...], ["annotation: relation -> target", ...])}."""
    cls, cond = {}, set((f, t) for f, t, _ in conditional_edges(bom))
    for (f, t, _), k in edge_classes(bom).items():
        cls.setdefault((f, t), []).append(k)
    out = {}
    for d in bom["dependencies"]:
        if d["ref"] == ROOT_REF:
            continue
        labels = []
        for t in d.get("dependsOn", []):
            tags = list(dict.fromkeys(cls.get((d["ref"], t), []))) + (["conditional"] if (d["ref"], t) in cond else [])
            labels.append(t + (f" ({', '.join(tags)})" if tags else ""))
        out[d["ref"]] = (labels, [])
    for f, t, r in annotations(bom):
        out.setdefault(f, ([], []))[1].append(f"{r} -> {t}")
    return out


def render_markdown(bom):
    labels = dep_labels(bom)
    adv = {}
    for v in bom.get("vulnerabilities", []):
        for a in v["affects"]:
            adv.setdefault(a["ref"], []).append(f"{v['id']} ({v['analysis']['state']})")
    rows = ["| Component | Layer | Kind | Status | Version | SHA-256 (text) | Depends on (edge class) | Annotation "
            "(not a dependency) | Advisories |", "|---|---|---|---|---|---|---|---|---|"]
    for c in bom["components"]:
        h = (c.get("hashes") or [{}])[0].get("content", "")[:12]
        deps, notes = labels.get(c["bom-ref"], ([], []))
        rows.append(f"| {c['name']} | {prop(c, 'lbom:layer') or ''} | {prop(c, 'lbom:kind') or ''} | "
                    f"{prop(c, 'lbom:status') or ''}{' (not captured)' if prop(c, 'lbom:capture') and prop(c, 'lbom:status') != 'stand_in' else ''} | {c.get('version', '')} | {f'`{h}`' if h else '-'} | "
                    f"{', '.join(deps) or '-'} | {'; '.join(notes) or '-'} | {'; '.join(adv.get(c['bom-ref'], [])) or '-'} |")
    n_dep, n_ann = len(edges(bom)), len(annotations(bom))
    return "\n".join(rows) + f"\n\n{n_dep} dependencies and {n_ann} annotation(s). \"conditional\": the source is " \
        "a stand-in, so the edge has no evidencing words of its own, or B2 states a condition (lbom:dependency).\n"


# ---------------------------------------------------------------------- tables

def write_tables(bom):
    import csv
    tdir = HOME / "outputs" / "tables"
    tdir.mkdir(parents=True, exist_ok=True)
    with (tdir / "t1-components.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "title", "layer", "kind", "issuer", "status", "version", "sha256_text_prefix",
                    "depends_on (edge class; conditional = from the stand-in, or a condition stated in B2)", "annotation (not a dependency)"])
        labels = dep_labels(bom)
        for c in bom["components"]:
            deps, notes = labels.get(c["bom-ref"], ([], []))
            w.writerow([c["bom-ref"], c["name"], {"law": "law and payment"}.get(prop(c, "lbom:layer"), prop(c, "lbom:layer")), prop(c, "lbom:kind"), c.get("publisher", ""),
                        prop(c, "lbom:status"), c.get("version", ""),
                        (c.get("hashes") or [{}])[0].get("content", "")[:12], "; ".join(deps), "; ".join(notes)])
    with (tdir / "t2-advisories.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "affects", "authority", "issue", "proposed_state", "state_as_at", "effective_from",
                    "cyclonedx_state", "cyclonedx_justification", "justification"])
        for v in bom.get("vulnerabilities", []):
            # Three states only (review-v3 A8). A dated change of state is the effective_from column; any other
            # qualifier after the state word moves into the issue text.
            proposed = prop(v, "lbom:proposed_state")
            state = next(st for st in STATES if proposed.startswith(st))
            rest = proposed[len(state):].strip()
            eff = prop(v, "lbom:effective_from") or ""
            issue = v["description"] + (f" [State qualifier: {state} {rest}]" if rest and not eff else "")
            w.writerow([v["id"], "; ".join(a["ref"] for a in v["affects"]), v["source"]["name"], issue,
                        state, prop(v, "lbom:state_as_at") or "", eff, v["analysis"]["state"],
                        v["analysis"].get("justification", ""), v["analysis"]["detail"]])
    return tdir


# ------------------------------------------------------------------------- CLI

def _load(p):
    return json.loads((HOME / p).read_text(encoding="utf-8"))


def _write(p, s):
    p = HOME / p
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(s, encoding="utf-8")
    return p


def rebuild_all():
    """One command, from the stored captures (data/captures; in the release, refetch them first) and the
    cached model outputs: scenario (from sources.md where present, else the stored data/scenario.json),
    both bills with renders, the diff, discovery and its match to B2, the deterministic verifier, the
    adversarial verifier and the pilot scores (cache only, no model is queried), T1 and T2, then both
    bills validated against the CycloneDX 1.6 schema. Returns 1 if either bill fails validation."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))  # explicit: this folder only (-I and -P leave it off)
    import gptoss, pilot
    cfg = _load("data/scenario_config.json")
    caps = [HOME / p for p in cfg["captures"].values()]
    missing = [str(p.relative_to(HOME)) for p in caps if not p.exists()]
    if missing:
        print("captures missing (run refetch first):", ", ".join(missing))
        return 1
    if (HOME / "sources.md").exists():
        scn = scenario_from_sources((HOME / "sources.md").read_text(encoding="utf-8"), cfg)
        _write("data/scenario.json", json.dumps(scn, indent=1, ensure_ascii=False))
        _write("data/scenario_2027-01-01.json", json.dumps(counterpart_bill(scn, cfg["bill_2027"]), indent=1, ensure_ascii=False))
    bills = {"": _load("data/scenario.json"), "_2027-01-01": _load("data/scenario_2027-01-01.json")}
    boms = {}
    for sfx, scn in bills.items():
        boms[sfx] = bom = build(scn)
        _write(f"outputs/scenario{sfx}.cdx.json", json.dumps(bom, indent=2, ensure_ascii=False))
        _write(f"outputs/lbom-graph{sfx}.mmd", render_mermaid(bom))
        _write(f"outputs/lbom-summary{sfx}.md", render_markdown(bom))
    _write("outputs/scenario_diff.json", json.dumps(diff(boms[""], boms["_2027-01-01"]), indent=1))
    cands = [c for p in caps for c in discover(json.loads(p.read_text(encoding="utf-8")))]
    _write("data/candidates_scenario.json", json.dumps(cands, indent=1, ensure_ascii=False))
    _write("data/discovery_vs_b2.json", json.dumps(match_b2(cands, _load("data/b2_frozen.json")), indent=1, ensure_ascii=False))
    gen = {}
    for year, cid in (("2026", "perplexity_general_terms_2026_01_23"), ("2027", "perplexity_general_terms_2027_01_01")):
        gen[year] = discover(_load(cfg["captures"][cid]))
        _write(f"data/candidates_general_{year}.json", json.dumps(gen[year], indent=1, ensure_ascii=False))
    _write("outputs/discovery_general_2026_vs_2027.json",
           json.dumps(candidate_diff(gen["2026"], gen["2027"]), indent=1, ensure_ascii=False))
    ver = {sfx or "_2026-12-10": verify_edges(bills[sfx], boms[sfx]) for sfx in bills}
    _write("outputs/verify/verifier.json", json.dumps(ver, indent=1, ensure_ascii=False))
    gptoss.main(["gptoss"])          # cache only: writes the gpt-oss sheets and outputs/verify/adversary.json
    pilot.main(["pilot"])            # cache only: writes outputs/pilot/results.json and results.md
    write_tables(boms[""])
    status = 0
    for sfx, bom in boms.items():
        errs, how = validate(bom)
        print(f"outputs/scenario{sfx}.cdx.json: {how}: {'OK' if not errs else errs}")
        status |= bool(errs) or not how.startswith("schema")
    for k, v in ver.items():
        print(f"verifier {k}: {v['edges']} edges; " + "; ".join(f"({c}) {n}" for c, n in v["counts"].items()))
    return int(status)


def main(argv=None):
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(prog="lbom")
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("capture"); a.add_argument("id"); a.add_argument("url"); a.add_argument("--wayback")
    a.add_argument("--from-file", action="append", help="cached raw file (relative to papers/legal-bom); repeatable")
    a = sub.add_parser("discover"); a.add_argument("captures", nargs="+"); a.add_argument("--out", required=True)
    a = sub.add_parser("build"); a.add_argument("scenario"); a.add_argument("--out", required=True)
    a.add_argument("--mmd"); a.add_argument("--md")
    a = sub.add_parser("diff"); a.add_argument("old"); a.add_argument("new")
    a = sub.add_parser("textdiff"); a.add_argument("old"); a.add_argument("new")
    a = sub.add_parser("validate"); a.add_argument("bom")
    a = sub.add_parser("fetch"); a.add_argument("url"); a.add_argument("rel")
    a = sub.add_parser("manifest"); a.add_argument("config"); a.add_argument("--out", required=True)
    a = sub.add_parser("refetch"); a.add_argument("manifest")
    a = sub.add_parser("scenario"); a.add_argument("sources"); a.add_argument("config")
    a.add_argument("--out", required=True); a.add_argument("--bill-2027-out")
    a = sub.add_parser("candiff"); a.add_argument("old"); a.add_argument("new"); a.add_argument("--out", required=True)
    a = sub.add_parser("match"); a.add_argument("candidates"); a.add_argument("scenario")
    a.add_argument("--out", required=True)
    sub.add_parser("rebuild-all", help="from the stored captures: both bills, all scores and tables, then schema validation")
    args = ap.parse_args(argv)

    if args.cmd == "rebuild-all":
        return rebuild_all()
    if args.cmd == "capture":
        cap, out = capture(args.id, args.url, args.wayback, args.from_file)
        print(json.dumps({k: cap[k] for k in ("id", "source_url", "retrieved_at", "raw_sha256", "text_sha256",
                                               "effective_date")} | {"chars": len(cap["text"]),
                                                                      "links": len(cap["links"]), "saved": str(out)}, indent=1))
    elif args.cmd == "discover":
        cands = [c for p in args.captures for c in discover(_load(p))]
        _write(args.out, json.dumps(cands, indent=1, ensure_ascii=False))
        counts = {}
        for c in cands:
            counts[(c["source"], c["kind"])] = counts.get((c["source"], c["kind"]), 0) + 1
        for (s, k), n in sorted(counts.items()):
            print(f"{s}\t{k}\t{n}")
        print(f"total\t{len(cands)}\t-> {args.out}")
    elif args.cmd == "build":
        bom = build(_load(args.scenario))
        _write(args.out, json.dumps(bom, indent=2, ensure_ascii=False))
        if args.mmd:
            _write(args.mmd, render_mermaid(bom))
        if args.md:
            _write(args.md, render_markdown(bom))
        errs, how = validate(bom)
        print(f"wrote {args.out}; validation [{how}]: {'OK' if not errs else errs}")
    elif args.cmd == "diff":
        print(json.dumps(diff(_load(args.old), _load(args.new)), indent=1))
    elif args.cmd == "textdiff":
        print("\n".join(textdiff(_load(args.old), _load(args.new))))
    elif args.cmd == "validate":
        errs, how = validate(_load(args.bom))
        print(f"validation [{how}]: {'OK' if not errs else chr(10).join(errs)}")
        return 1 if errs else 0
    elif args.cmd == "fetch":
        print(f"{len(fetch(args.url, args.rel))} bytes -> data/raw/{args.rel}")
    elif args.cmd == "scenario":
        cfg = _load(args.config)
        scn = scenario_from_sources((HOME / args.sources).read_text(encoding="utf-8"), cfg)
        _write(args.out, json.dumps(scn, indent=1, ensure_ascii=False))
        if args.bill_2027_out:
            _write(args.bill_2027_out, json.dumps(counterpart_bill(scn, cfg["bill_2027"]), indent=1, ensure_ascii=False))
        n = sum(d["confirmed"] and not d.get("annotation") for d in scn["dependencies"])
        a = sum(d["confirmed"] and bool(d.get("annotation")) for d in scn["dependencies"])
        print(f"{len(scn['components'])} components, {len(scn['dependencies'])} B2 rows in this bill ({n} confirmed "
              f"dependencies, {a} annotation(s)), {len(scn['counterparts'])} 2027 counterpart rows, "
              f"{len(scn['advisories'])} advisories -> {args.out}")
        for d in scn["dependencies"]:
            if not d["confirmed"]:
                print(f"  not confirmed: {d['id']}: {d.get('not_confirmed_because', 'no quoted evidence')}")
    elif args.cmd == "candiff":
        d = candidate_diff(_load(args.old), _load(args.new))
        _write(args.out, json.dumps(d, indent=1, ensure_ascii=False))
        print(f"old {d['old_total']}, new {d['new_total']}, same (kind, snippet) in both {d['in_both']}; "
              f"only in old {len(d['only_in_old'])}, only in new {len(d['only_in_new'])} -> {args.out}")
    elif args.cmd == "manifest":
        rows = manifest_rows(_load(args.config))
        out = HOME / args.out
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, MANIFEST_FIELDS)
            w.writeheader()
            w.writerows(rows)
        print(f"{len(rows)} rows ({len({r['id'] for r in rows})} documents) -> {args.out}")
    elif args.cmd == "refetch":
        res = refetch(HOME / args.manifest)
        for r in res:
            status = r["error"] or (f"text hash {'MATCH' if r['text_match'] else 'DIFFERS'}; raw bytes "
                                    + ", ".join("same" if x else "differ" for x in r["raw_match"]))
            print(f"{r['id']}: {status}")
        ok = sum(bool(r["text_match"]) for r in res)
        print(f"{ok} of {len(res)} documents reproduce the recorded text hash")
    elif args.cmd == "match":
        m = match_b2(_load(args.candidates), _load(args.scenario))
        _write(args.out, json.dumps(m, indent=1, ensure_ascii=False))
        print("by relation (found, total):", m["by_relation_found_total"])
        print("candidates by kind (used by a B2 edge, total):", m["candidates_by_kind_used_total"])
        print(f"B2 confirmed edges {m['edges']}: found {len(m['found'])}, missed {len(m['missed'])} "
              f"(of which searchable {sum(x['searchable'] for x in m['missed'])}); candidates {m['candidates']}, "
              f"used by some B2 edge {m['candidates_used']}, unused non-section_ref "
              f"{len(m['candidates_unused_excluding_section_ref'])}")


if __name__ == "__main__":
    sys.exit(main())
