"""Tests for lbom on a small fixture. Advisories here are FAKE fixtures, not legal content.

    python -E -P papers/legal-bom/code/test_lbom.py
(-E -P rather than -I so the already-installed jsonschema in user site-packages can run the
CycloneDX 1.6 schema check; under -I that one test is skipped and the structural checks still run.)
"""
import sys, unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # explicit: this folder only
import lbom

REAL_BOM = Path(__file__).resolve().parent.parent / "outputs" / "scenario.cdx.json"


def json_load(p):
    import json
    return json.loads(p.read_text(encoding="utf-8"))

HTML = """<html><head><title>x</title><script>var s = "subject to";</script></head><body>
<nav><a href="/legal/privacy">Privacy</a> Menu subject to change</nav>
<main><h1>Agent Terms</h1><p>Last updated: March 3rd, 2026</p>
<p>The <a href="https://example.test/legal/general-terms">General Terms</a> are incorporated
   into these Agent Terms by reference.</p>
<p>These terms are governed by the laws of Singapore. Section 13 of the Electronic Transactions
   Act 2010 applies; see also s 13(2) and Schedule 2.</p>
<p>Nothing else here.</p></main><footer>Footer text</footer></body></html>"""


def fixture_capture(html=HTML):
    text, links = lbom.extract(html)
    return {"id": "agent_terms", "url": "https://example.test/legal/agent-terms",
            "text_sha256": lbom.text_hash(text), "text": text,
            "links": [{"href": lbom._resolve(l["href"], "https://example.test/legal/agent-terms"),
                       "text": l["text"]} for l in links]}


def scenario(c_hash="c" * 64):
    return {
        "name": "fixture", "as_of": "2026-12-10T00:00:00Z",
        "components": [
            {"id": "agent", "title": "Agent Terms", "kind": "contract", "sha256": "a" * 64},
            {"id": "general", "title": "General Terms", "kind": "contract", "sha256": "b" * 64},
            {"id": "statute", "title": "Fixture Act", "kind": "statute", "sha256": c_hash},
            {"id": "other", "title": "Unrelated Policy", "kind": "policy", "sha256": "d" * 64},
        ],
        "dependencies": [
            {"from": "agent", "to": "general", "relation": "incorporates", "evidence": "x", "confirmed": True},
            {"from": "general", "to": "statute", "relation": "subject_to", "evidence": "y", "confirmed": True},
            {"from": "agent", "to": "other", "relation": "incorporates", "evidence": "z", "confirmed": False},
        ],
        "advisories": [{"id": "FAKE-ADV-1", "affects": ["statute"], "source_id": "FAKE-SRC",
                        "issue": "Fixture issue (fake).", "state": "under_investigation",
                        "justification": "Fixture justification (fake)."}],
    }


class Discovery(unittest.TestCase):
    def setUp(self):
        self.cap = fixture_capture()
        self.cands = lbom.discover(self.cap)

    def kinds(self, kind):
        return [c for c in self.cands if c["kind"] == kind]

    def test_extract_drops_chrome_and_scripts(self):
        self.assertNotIn("Menu", self.cap["text"])
        self.assertNotIn("Footer", self.cap["text"])
        self.assertNotIn("var s", self.cap["text"])

    def test_link_to_legal_document(self):
        links = self.kinds("link")
        self.assertEqual([c["target"] for c in links], ["https://example.test/legal/general-terms"])
        self.assertIn("incorporated", links[0]["snippet"])

    def test_incorporation_language(self):
        self.assertEqual([c["match"] for c in self.kinds("incorporation")],
                         ["incorporated into these Agent Terms by reference"])

    def test_governing_law(self):
        self.assertTrue(any("laws of Singapore" in c["match"] for c in self.kinds("governing_law")))

    def test_statutory_and_section_refs(self):
        self.assertIn("Electronic Transactions Act 2010", [c["match"] for c in self.kinds("statutory_ref")])
        self.assertEqual({c["match"] for c in self.kinds("section_ref")}, {"Section 13", "s 13(2)", "Schedule 2"})

    def test_candidates_unconfirmed_with_evidence(self):
        for c in self.cands:
            self.assertIs(c["confirmed"], False)
            self.assertIn(c["match"], c["snippet"])
            if c["kind"] != "link":  # pattern hits point at their exact place in the text
                self.assertEqual(self.cap["text"][c["offset"]:c["offset"] + len(c["match"])], c["match"])

    def test_effective_date_and_hash(self):
        self.assertEqual(lbom.effective_date(self.cap["text"])[0], "March 3rd, 2026")
        self.assertEqual(lbom.text_hash("a  b\nc"), lbom.text_hash("a b c"))  # re-flow does not change hash


class CycloneDX(unittest.TestCase):
    def setUp(self):
        self.bom = lbom.build(scenario())

    def test_top_level(self):
        b = self.bom
        self.assertEqual((b["bomFormat"], b["specVersion"], b["version"]), ("CycloneDX", "1.6", 1))
        self.assertRegex(b["serialNumber"], r"^urn:uuid:[0-9a-f-]{36}$")
        self.assertEqual(b["metadata"]["component"]["bom-ref"], "scenario")

    def test_components(self):
        c = self.bom["components"][0]
        self.assertEqual((c["type"], c["bom-ref"]), ("data", "agent"))
        self.assertEqual(c["hashes"], [{"alg": "SHA-256", "content": "a" * 64}])

    def test_only_confirmed_dependencies(self):
        deps = {d["ref"]: d["dependsOn"] for d in self.bom["dependencies"]}
        self.assertEqual(deps["agent"], ["general"])          # unconfirmed agent->other dropped
        self.assertEqual(deps["general"], ["statute"])
        self.assertEqual(sorted(deps["scenario"]), ["agent", "other"])

    def test_vulnerability_state_mapping(self):
        v = self.bom["vulnerabilities"][0]
        self.assertEqual(v["analysis"]["state"], "in_triage")
        self.assertEqual(v["affects"], [{"ref": "statute"}])
        self.assertEqual(lbom.check_structure(self.bom), [])

    def test_schema(self):
        errs, how = lbom.validate(self.bom)
        if not how.startswith("schema"):
            self.skipTest(how)
        self.assertEqual(errs, [])
        bad = lbom.build(scenario())
        bad["vulnerabilities"][0]["analysis"]["state"] = "affected"   # not a CycloneDX value
        self.assertTrue(any("schema" in e for e in lbom.validate(bad)[0]))


class Diff(unittest.TestCase):
    def test_transitive(self):
        d = lbom.diff(lbom.build(scenario()), lbom.build(scenario(c_hash="e" * 64)))
        self.assertEqual(d["changed"], ["statute"])
        self.assertEqual(set(d["impacted"]), {"general", "agent", "scenario"})
        self.assertEqual(d["impacted"]["agent"], "statute <- general <- agent")
        self.assertNotIn("other", d["impacted"])

    def test_no_change(self):
        d = lbom.diff(lbom.build(scenario()), lbom.build(scenario()))
        self.assertEqual((d["changed"], d["impacted"]), ([], {}))


class Render(unittest.TestCase):
    def test_mermaid_and_markdown(self):
        bom = lbom.build(scenario())
        mmd = lbom.render_mermaid(bom)
        self.assertIn("agent -->|incorporates| general", mmd)
        self.assertIn("FAKE-ADV-1 -.-> statute", mmd)
        self.assertEqual(sum(l.startswith("|") for l in lbom.render_markdown(bom).splitlines()), 2 + 4)


class Figure(unittest.TestCase):
    def test_f2_svg_parses_and_has_stage_labels(self):
        import xml.etree.ElementTree as ET
        import figures
        texts = self._safe_texts(figures.build_svg())
        for label, *_ in figures.STAGES:
            self.assertIn(label, texts)
        self.assertEqual(len(figures.STAGES), 5)

    def _safe_texts(self, svg):
        """Renderer-safe (no <marker>, no stroke-dasharray: PyMuPDF drops both) and print-scale
        (viewBox <= 605 wide, every font-size >= 11, every stroke-width either 0 or >= 0.75)."""
        import re, xml.etree.ElementTree as ET
        self.assertNotIn("<marker", svg)
        self.assertNotIn("stroke-dasharray", svg)
        root = ET.fromstring(svg)
        self.assertLessEqual(float(root.get("viewBox").split()[2]), 605)
        sizes = [float(x) for x in re.findall(r'font-size="([\d.]+)"', svg)]
        self.assertTrue(sizes and min(sizes) >= 11, min(sizes or [0]))
        widths = [float(x) for x in re.findall(r'stroke-width="([\d.]+)"', svg)]
        self.assertTrue(all(w == 0 or w >= 0.75 for w in widths), sorted(set(widths)))
        return {t.text for t in root.iter("{http://www.w3.org/2000/svg}text")}

    def test_f1_svg(self):
        import figures
        texts = self._safe_texts(figures.build_f1_svg())
        for left, _ in figures.MAPPING:
            self.assertIn(left.split()[0], " ".join(texts))

    @unittest.skipUnless(REAL_BOM.exists(), "outputs/scenario.cdx.json not built yet")
    def test_f3_svg_has_every_component(self):
        import figures, json
        bom = json.loads(REAL_BOM.read_text(encoding="utf-8"))
        joined = " ".join(self._safe_texts(figures.build_f3_svg(bom)))
        for c in bom["components"]:  # labels may wrap over two lines
            self.assertIn(" ".join(figures.SHORT[c["bom-ref"]].split()[:2]), joined)


# --------------------------------------------------------------------------- Phase 2

SOURCES_FIXTURE = """# Part B
## B1. Components
| id | title | kind | issuer | official URL | version / effective date | status | why in the stack |
|---|---|---|---|---|---|---|---|
| a | Doc A | contract_terms | X | https://example.test/a | v1 | captured (fixture) | root |
| b | Doc B | policy | X | not captured | unknown | referenced | incorporated |
| m | Merchant (STAND-IN) | contract_terms | n/a | `https://<store>/policies/x` | n/a | stand_in | placeholder |
## B2. Dependencies
| id | from → to | relation | exact evidencing words | pinpoint |
|---|---|---|---|---|
| d1 | a → b | incorporates | "B forms part of these Terms." | s 1 |
| d2 | a → b | overrides | same words as above | s 1 |
| d3 | a → m | subject_to | "purchases are between you and the merchant" | s 2 |
| d4 | a → b | (not a legal relation: version succession) | "Effective" | header |
| d5 | b → m | incorporates | no quoted words here | s 3 |
## B3. Advisories
| id | affected component(s) | authority (source ID) | issue (one sentence) | proposed state | justification |
|---|---|---|---|---|---|
| FAKE-1 | a; m | S99 (fake) | Fake issue. | not_affected (as at today) | Fake reason, `requires_environment`. |
| FAKE-2 | b | S98 (fake) | Fake issue two. | under_investigation | Fake reason two. |
"""
FIXTURE_CFG = {"name": "fixture", "as_of": "2026-12-10T00:00:00Z", "entry": ["a"],
               "layers": {"a": "agent", "b": "agent", "m": "merchant"}, "versions": {"a": "v1"},
               "captures": {"a": "x.json"}, "hold_back": {"d3": "fixture hold-back"},
               "bill_2027": {"name": "v", "as_of": "2027-01-01T00:00:00Z"}}


class ScenarioFromSources(unittest.TestCase):
    def setUp(self):
        self.scn = lbom.scenario_from_sources(SOURCES_FIXTURE, FIXTURE_CFG)
        self.deps = {d["id"]: d for d in self.scn["dependencies"]}

    def test_components_verbatim_and_status(self):
        a, b, m = self.scn["components"]
        self.assertEqual((a["status"], a["capture"], a["url"]), ("captured", "x.json", "https://example.test/a"))
        self.assertEqual((b["status"], "capture" in b, "url" in b), ("referenced", False, False))
        self.assertEqual((m["status"], "url" in m), ("stand_in", False))   # placeholder URL is not a URL

    def test_confirmation_rule(self):
        conf = {k: d["confirmed"] for k, d in self.deps.items()}
        self.assertEqual(conf, {"d1": True, "d2": True, "d3": False, "d4": False, "d5": False})
        self.assertEqual(self.deps["d2"]["evidence"], self.deps["d1"]["evidence"])   # "same words as above"
        self.assertEqual(self.deps["d3"]["not_confirmed_because"], "fixture hold-back")
        self.assertIsNone(self.deps["d4"]["relation"])

    def test_advisories_verbatim(self):
        f1, f2 = self.scn["advisories"]
        self.assertEqual((f1["affects"], f1["state"], f1["cdx_justification"]),
                         (["a", "m"], "not_affected", "requires_environment"))
        self.assertEqual((f1["source_id"], f1["issue"], f1["proposed_state"]),
                         ("S99 (fake)", "Fake issue.", "not_affected (as at today)"))
        self.assertEqual(f2["state"], "under_investigation")

    def test_malformed_row_rejected(self):
        with self.assertRaises(ValueError):
            lbom.scenario_from_sources(SOURCES_FIXTURE.replace("| b | Doc B |", "| b | Doc B | extra |"), FIXTURE_CFG)

    def test_bom_dedupes_and_types_edges(self):
        scn = dict(self.scn, components=[{k: v for k, v in c.items() if k != "capture"} | {"sha256": "a" * 64}
                                          for c in self.scn["components"]])
        bom = lbom.build(scn)
        deps = {d["ref"]: d["dependsOn"] for d in bom["dependencies"]}
        self.assertEqual((deps["a"], deps["scenario"]), (["b"], ["a"]))   # two typed edges, one dependsOn
        self.assertEqual(sorted(lbom.edges(bom)), [("a", "b", "incorporates"), ("a", "b", "overrides")])
        self.assertEqual(bom["vulnerabilities"][0]["analysis"]["justification"], "requires_environment")
        errs, how = lbom.validate(bom)
        self.assertEqual(errs, [], how)

    def test_counterpart_bill_diff(self):
        """The later bill swaps each row for its "2027 counterpart of" row, by rule; the diff sees the rewiring."""
        md = SOURCES_FIXTURE.replace("## B3.", "| d1b | a → m | incorporates (2027 counterpart of d1) | \"M forms part.\" | s 1 |\n## B3.")
        scn = lbom.scenario_from_sources(md, FIXTURE_CFG)
        self.assertEqual([d["id"] for d in scn["counterparts"]], ["d1b"])
        self.assertNotIn("d1b", [d["id"] for d in scn["dependencies"]])
        later = lbom.counterpart_bill(scn, FIXTURE_CFG["bill_2027"])
        self.assertEqual(sorted(d["id"] for d in later["dependencies"]), ["d1b", "d2", "d3", "d4", "d5"])
        strip = lambda x: dict(x, components=[{k: v for k, v in c.items() if k != "capture"} for c in x["components"]])
        d = lbom.diff(lbom.build(strip(scn)), lbom.build(strip(later)))
        self.assertEqual(d["rewired"], {"a": {"added": ["m"], "removed": []}})  # d2 still points a -> b
        self.assertEqual(d["now_reachable"], ["m"])  # d3 (a -> m) is held back, so only d1b reaches m
        self.assertEqual(lbom.edges(lbom.build(strip(later))), [("a", "b", "overrides"), ("a", "m", "incorporates")])

    def test_match_b2(self):
        cands = [{"id": "a:c1", "source": "a", "kind": "incorporation", "snippet": "B forms part of these Terms."},
                 {"id": "a:c2", "source": "a", "kind": "governing_law", "snippet": "Venue is somewhere."}]
        m = lbom.match_b2(cands, self.scn)
        self.assertEqual([x["id"] for x in m["found"]], ["d1", "d2"])
        self.assertEqual((m["candidates_used"], m["candidates_unused_excluding_section_ref"]), (1, ["a:c2"]))


HOME = REAL_BOM.parent.parent
CFG_PATH = HOME / "data" / "scenario_config.json"


def captures_present():
    return CFG_PATH.exists() and all((HOME / p).exists() for p in json_load(CFG_PATH)["captures"].values())


NO_CAPTURES = ("captured texts are not present (they are not redistributed): run "
               "`code/lbom.py refetch captures/MANIFEST.csv` first")


class ShippedResults(unittest.TestCase):
    """Checks on the shipped data and outputs that need no captured texts."""
    @unittest.skipUnless(REAL_BOM.exists(), "outputs/scenario.cdx.json not built yet")
    def test_bills_diff_and_match_reproduce(self):
        import json
        scn = json_load(HOME / "data" / "scenario.json")
        later = lbom.counterpart_bill(scn, json_load(CFG_PATH)["bill_2027"])
        self.assertEqual(later, json_load(HOME / "data" / "scenario_2027-01-01.json"))
        b26, b27 = json_load(REAL_BOM), json_load(HOME / "outputs" / "scenario_2027-01-01.cdx.json")
        for bom in (b26, b27):
            errs, how = lbom.validate(bom)
            self.assertEqual(errs, [], how)
        self.assertEqual(lbom.diff(b26, b27), json_load(HOME / "outputs" / "scenario_diff.json"))
        m = lbom.match_b2(json_load(HOME / "data" / "candidates_scenario.json"), scn)
        self.assertEqual(json.loads(json.dumps(m)), json_load(HOME / "data" / "discovery_vs_b2.json"))  # tuples -> lists
        self.assertEqual(lbom.candidate_diff(json_load(HOME / "data" / "candidates_general_2026.json"),
                                             json_load(HOME / "data" / "candidates_general_2027.json")),
                         json_load(HOME / "outputs" / "discovery_general_2026_vs_2027.json"))

    @unittest.skipUnless(captures_present(), NO_CAPTURES)
    def test_bills_and_candidates_rebuild_from_captures(self):
        cfg = json_load(CFG_PATH)

        def no_raw(bom):  # a live page (Shopify) can serve new bytes with the same text; the text hash must match
            for c in bom["components"]:
                c["properties"] = [p for p in c["properties"] if p["name"] != "lbom:raw_sha256"]
            return bom
        self.assertEqual(no_raw(lbom.build(json_load(HOME / "data" / "scenario.json"))), no_raw(json_load(REAL_BOM)))
        self.assertEqual(no_raw(lbom.build(json_load(HOME / "data" / "scenario_2027-01-01.json"))),
                         no_raw(json_load(HOME / "outputs" / "scenario_2027-01-01.cdx.json")))
        cands = []
        for p in cfg["captures"].values():
            cands += lbom.discover(json_load(HOME / p))
        self.assertEqual(cands, json_load(HOME / "data" / "candidates_scenario.json"))
        for year, cid in (("2026", "perplexity_general_terms_2026_01_23"), ("2027", "perplexity_general_terms_2027_01_01")):
            self.assertEqual(lbom.discover(json_load(HOME / cfg["captures"][cid])),
                             json_load(HOME / "data" / f"candidates_general_{year}.json"))


class RealScenario(unittest.TestCase):
    """The committed scenario and BOM are exactly what the pipeline makes from sources.md."""
    @unittest.skipUnless(REAL_BOM.exists() and (REAL_BOM.parent.parent / "sources.md").exists(),
                         "sources.md (the research tables the scenario is parsed from) is not in this release")
    @unittest.skipUnless(captures_present(), NO_CAPTURES)
    def test_regenerates_and_validates(self):
        import json
        home = REAL_BOM.parent.parent
        cfg = json.loads((home / "data" / "scenario_config.json").read_text(encoding="utf-8"))
        scn = lbom.scenario_from_sources((home / "sources.md").read_text(encoding="utf-8"), cfg)
        self.assertEqual(scn, json.loads((home / "data" / "scenario.json").read_text(encoding="utf-8")))
        bom = lbom.build(scn)
        self.assertEqual(bom, json.loads(REAL_BOM.read_text(encoding="utf-8")))
        errs, how = lbom.validate(bom)
        self.assertEqual(errs, [], how)

    @unittest.skipUnless(REAL_BOM.exists(), "outputs/scenario.cdx.json not built yet")
    def test_edge_classes(self):
        """Every dependency, in the 2026 and 2027 bills, has its class by relation; nothing touching a B1
        CONTEXT ONLY component is a dependency (review-v3 A5)."""
        import json
        home = REAL_BOM.parent.parent
        for path in (REAL_BOM, home / "outputs" / "scenario_2027-01-01.cdx.json"):
            bom = json.loads(path.read_text(encoding="utf-8"))
            context = {c["bom-ref"] for c in bom["components"] if "CONTEXT ONLY" in c.get("description", "")}
            cls = lbom.edge_classes(bom)
            self.assertEqual(set(cls), set(lbom.edges(bom)))  # no edge left unclassified
            for (f, t, r), k in cls.items():
                self.assertFalse({f, t} & context, (f, t, r))
                self.assertEqual(k, lbom.EDGE_CLASS[r], (f, t, r))
            self.assertIn("edge class", lbom.render_markdown(bom))

    @unittest.skipUnless(REAL_BOM.exists(), "outputs/scenario.cdx.json not built yet")
    def test_annotation_and_conditional(self):
        """19 dependencies plus 1 annotation in both bills; the annotation is outside dependsOn; every edge
        from the stand-in, and only those, is conditional; both show in the summary and in F3."""
        import json, figures
        home = REAL_BOM.parent.parent
        for path in (REAL_BOM, home / "outputs" / "scenario_2027-01-01.cdx.json"):
            bom = json.loads(path.read_text(encoding="utf-8"))
            ann = lbom.annotations(bom)
            self.assertEqual((len(lbom.edges(bom)), ann),
                             (19, [("shopify_terms_of_service", "merchant_terms_of_sale_standin", "subject_to")]))
            deps = {d["ref"]: d["dependsOn"] for d in bom["dependencies"]}
            self.assertEqual(deps["shopify_terms_of_service"], [])
            stand = {c["bom-ref"] for c in bom["components"] if lbom.prop(c, "lbom:status") == "stand_in"}
            self.assertEqual(set(lbom.conditional_edges(bom)), {e for e in lbom.edges(bom) if e[0] in stand})
            self.assertEqual(len(lbom.conditional_edges(bom)), 3)
            md = lbom.render_markdown(bom)
            self.assertIn("19 dependencies and 1 annotation(s)", md)
            self.assertEqual(md.count("conditional)"), 3)
        svg = figures.build_f3_svg(json.loads(REAL_BOM.read_text(encoding="utf-8")))
        self.assertEqual(svg.count(">law*<"), 3)
        self.assertIn("annotation, not a dependency", svg)

    def test_t2_three_states(self):
        import csv, figures
        figures.write_tables(json_load(REAL_BOM))
        with (REAL_BOM.parent / "tables" / "t2-advisories.csv").open(encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
        self.assertEqual({r["proposed_state"] for r in rows}, {"affected", "not_affected", "under_investigation"})
        r = next(r for r in rows if r["id"] == "adv_agentic_exclusions_2027")
        self.assertIn("becomes affected on 1 Jan 2027", r["issue"])


class Pilot(unittest.TestCase):
    def test_fabricated_quote_check(self):
        import pilot
        src = "The Perplexity Acceptable Use Policy forms part of\n  these Terms. Other text."
        self.assertTrue(pilot.is_verbatim("Acceptable Use Policy forms part of these Terms.", src))  # whitespace only
        self.assertTrue(pilot.is_verbatim("\u201cforms part of\u201d", 'x "forms part of" y'))      # curly vs straight
        self.assertFalse(pilot.is_verbatim("acceptable use policy forms part of these terms.", src))  # case changed
        self.assertFalse(pilot.is_verbatim("The Policy ... these Terms.", src))                       # ellipsis
        self.assertFalse(pilot.is_verbatim("", src))
        rels, stripped, err = pilot.parse('<think>x</think>{"relations": [{"evidence_quote": 1, "type": "governed_by"}]}')
        self.assertEqual((rels, stripped, err), ([{"evidence_quote": "1", "target": "", "type": "governed_by"}], True, None))
        self.assertEqual(pilot.parse("not json")[2][:5], "json:")

    def test_h_loader(self):
        """Amendment 2 sheets: express edges = Y rows with a component-id target; by-law = Y pairs."""
        import csv, pilot, tempfile, os
        scn = {"components": [{"id": "a", "title": "Doc A", "capture": "x.json"}, {"id": "b", "title": "Policy B"},
                              {"id": "law", "title": "Some Act 1999"}], "dependencies": []}
        with tempfile.TemporaryDirectory() as d:
            lab, bl = os.path.join(d, "label.csv"), os.path.join(d, "bylaw.csv")
            def write(path, header, rows):
                with open(path, "w", newline="", encoding="utf-8-sig") as f:
                    w = csv.writer(f)
                    w.writerow(header)
                    w.writerows(rows)
            passage = "Policy B forms part of these Terms and applies to every purchase you make."
            write(lab, ["n", "document", "passage", "dependency_Y_N", "target", "type", "note"],
                  [[1, "a", passage, "", "", "", ""], [2, "a", "Other text naming the Foo Rules.", "", "", "", ""]])
            write(bl, ["contract", "law", "applies_Y_N", "note"], [["a", "law", "", ""]])
            self.assertIsNone(pilot.load_h(lab, bl, scn))                                     # nothing coded: "H pending"
            write(lab, ["n", "document", "passage", "dependency_Y_N", "target", "type", "note"],
                  [[1, "a", passage, "Y", "b", "incorporates", ""], [2, "a", "Other text naming the Foo Rules.", "Y", "other",
                   "incorporates", ""], [3, "a", "x", "N", "b", "", ""]])
            write(bl, ["contract", "law", "applies_Y_N", "note"], [["a", "law", "Y", ""], ["b", "law", "N", ""]])
            h = pilot.load_h(lab, bl, scn)
        self.assertEqual(h["express"]["dependencies"], [{"id": "h1", "from": "a", "to": "b", "relation": "incorporates",
                                                         "evidence": passage, "confirmed": True}])   # "other" target dropped
        self.assertEqual(h["by_law"], [("a", "law")])
        cands = [{"id": "c1", "source": "a", "kind": "incorporates", "snippet": passage, "target": "Policy B"},
                 {"id": "c2", "source": "a", "kind": "implied_by_law", "snippet": "z", "target": "Some Act  1999"}]
        s = pilot.score_h(cands, h, scn)
        self.assertEqual((s["express"]["matched"], s["express"]["recall"]), (1, 1.0))
        self.assertEqual((s["by_law"]["found"], s["by_law"]["size"]), (1, 1))
        b2 = {"components": scn["components"], "dependencies": [
            {"id": "d1", "from": "a", "to": "b", "relation": "incorporates", "evidence": f'"{passage}"', "confirmed": True},
            {"id": "d2", "from": "a", "to": "law", "relation": "implied_by_law", "evidence": '"x"', "confirmed": True}]}
        a = pilot.agreement(h, b2)
        self.assertEqual((a["express"]["b2_edges_also_in_h"], a["express"]["kappa_on_type"], a["by_law"]["both"]), (1, 1.0, 1))

if __name__ == "__main__":
    unittest.main(verbosity=2)
