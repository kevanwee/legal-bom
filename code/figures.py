"""Figures F1-F3 and tables T1-T2. Standard-library SVG, house style in production/PRODUCTION.md §4.

    python -E -P papers/legal-bom/code/figures.py
writes outputs/figures/f{1,2,3}-*.svg, 300 dpi PNGs rendered with PyMuPDF and sidecar .md files, and
outputs/tables/t1-components.csv, t2-advisories.csv. F3 and the tables read outputs/scenario.cdx.json.
No <marker> or stroke-dasharray: PyMuPDF drops both (production/PRODUCTION.md §4).
F2's stage text describes only what lbom does as recorded in ENGINEERING.md.
"""
import textwrap
from pathlib import Path
from xml.sax.saxutils import escape

OUT = Path(__file__).resolve().parent.parent / "outputs" / "figures"
FONT = "Times New Roman, Times, serif"

# (label, lines describing the stage, artefact produced, human step?)
STAGES = [
    ("Capture",
     ["Fetch a live page or Wayback raw copy; cache it",
      "Extract and normalise the text",
      "Record URL, UTC time, text SHA-256 and stated date"],
     "capture record", False),
    ("Candidate Dependencies",
     ["Pattern scan, no LLM",
      "Links, incorporation, governing law, statutory references",
      "Exact sentence kept as evidence"],
     "candidates, confirmed: false", False),
    ("Human Confirmation",
     ["Reviewer reads each candidate and its evidence",
      "Sets confirmed: true",
      "Unconfirmed candidates stay out of the BOM"],
     "confirmed dependencies", True),
    ("Advisories",
     ["Known issues from the cited sources",
      "Each with source, affected documents, analysis state and justification"],
     "VEX-style advisories", False),
    ("CycloneDX 1.6 BOM",
     ["Components, dependencies, vulnerabilities",
      "Validated against the 1.6 schema",
      "Diff, graph and table"],
     "scenario.cdx.json", False),
]

CAPTION = ("Figure 2. How a legal bill of materials (LBOM) is built. The lbom tool captures each "
           "document and records a hash of its normalised text. It proposes candidate dependencies "
           "with their evidence. Only those a human reviewer confirms enter the bill of materials, "
           "together with advisories drawn from cited sources, and the result is emitted as "
           "CycloneDX 1.6 JSON.")
SOURCE = "Source: the authors' lbom tool (papers/legal-bom/code/lbom.py), as documented in ENGINEERING.md."

# Print scale (production/PRODUCTION.md §4): viewBox 605 wide = 16 cm; text >= 11, titles 13-14, lines >= 0.75.
W, BOX_W, GAP, LEFT, TOP, BOX_H, LINE, WRAP = 605, 180, 24, 14, 24, 150, 13.5, 31


def _text(x, y, s, size=11, weight="normal", style="normal", anchor="start"):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="{FONT}" font-size="{size}" font-weight="{weight}" '
            f'font-style="{style}" text-anchor="{anchor}" fill="#000">{escape(s)}</text>')


def _dashed_rect(x, y, w, h, dash=4, gap=3, sw=1.0):
    """Dashed border as explicit segments: PyMuPDF (the Word PNG fallback) ignores stroke-dasharray."""
    segs = []
    for (x1, y1, x2, y2) in ((x, y, x + w, y), (x + w, y, x + w, y + h), (x + w, y + h, x, y + h), (x, y + h, x, y)):
        length = abs(x2 - x1) + abs(y2 - y1)
        dx, dy = (x2 - x1) / length, (y2 - y1) / length
        t = 0
        while t < length:
            e = min(t + dash, length)
            segs.append(f'<line x1="{x1 + dx * t:.1f}" y1="{y1 + dy * t:.1f}" x2="{x1 + dx * e:.1f}" '
                        f'y2="{y1 + dy * e:.1f}" stroke="#000" stroke-width="{sw}"/>')
            t += dash + gap
    return segs


def build_svg():
    """Five stages as a snake: 1 -> 2 -> 3 on the first row, then down to 4 and back left to 5."""
    col = [LEFT + k * (BOX_W + GAP) for k in range(3)]
    row2 = TOP + BOX_H + 40
    where = [(col[0], TOP), (col[1], TOP), (col[2], TOP), (col[2], row2), (col[1], row2)]
    h = row2 + BOX_H + 10
    out = _svg_open(W, h)
    for i, ((label, lines, artefact, human), (x, y)) in enumerate(zip(STAGES, where)):
        cx = x + BOX_W / 2
        out += _dashed_rect(x, y, BOX_W, BOX_H) if human else [_rect(x, y, BOX_W, BOX_H, 1.0)]
        out.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="10" fill="#fff" stroke="#000" stroke-width="1"/>')
        out.append(_text(x, y + 4.5, str(i + 1), 12, "bold", anchor="middle"))
        out.append(_text(cx, y + 21, label, 13, "bold", anchor="middle"))
        out.append(f'<line x1="{x + 12}" y1="{y + 29}" x2="{x + BOX_W - 12}" y2="{y + 29}" stroke="#000" stroke-width="0.75"/>')
        ty = y + 46
        for item in lines:
            for j, part in enumerate(textwrap.wrap(item, WRAP)):
                out.append(_text(x + 9 + (0 if j == 0 else 7), ty, ("\u2022 " if j == 0 else "") + part))
                ty += LINE
            ty += 3
        out.append(_rect(x + 8, y + BOX_H - 26, BOX_W - 16, 18, 0, "#e6e6e6").replace('stroke="#000"', 'stroke="none"'))
        out.append(_text(cx, y + BOX_H - 13, artefact, 11, style="italic", anchor="middle"))
    my = TOP + BOX_H / 2
    out += _polyline([(col[0] + BOX_W + 2, my), (col[1] - 2, my)], 1.0)
    out += _polyline([(col[1] + BOX_W + 2, my), (col[2] - 2, my)], 1.0)
    out += _polyline([(col[2] + BOX_W / 2, TOP + BOX_H + 2), (col[2] + BOX_W / 2, row2 - 12)], 1.0)
    out += _polyline([(col[2] - 2, row2 + BOX_H / 2), (col[1] + BOX_W + 2, row2 + BOX_H / 2)], 1.0)
    lx, ly = col[0] + 4, row2 + 20
    out.append(_rect(lx, ly, 24, 12, 1.0)); out.append(_text(lx + 32, ly + 10, "automated step (lbom)"))
    out += _dashed_rect(lx, ly + 24, 24, 12); out.append(_text(lx + 32, ly + 34, "human step"))
    out.append(_rect(lx, ly + 48, 24, 12, 0, "#e6e6e6").replace('stroke="#000"', 'stroke="none"'))
    out.append(_text(lx + 32, ly + 58, "artefact the stage produces", style="italic"))
    out.append("</svg>")
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------ shared helpers

def _svg_open(w, h):
    return [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}">',
            f'<rect width="{w}" height="{h}" fill="#fff"/>']


def _rect(x, y, w, h, sw=1.2, fill="#fff"):
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{w:.1f}" height="{h:.1f}" fill="{fill}" stroke="#000" stroke-width="{sw}"/>'


def _head(x1, y1, x2, y2, size=6, colour="#000"):
    """Arrowhead polygon at (x2, y2) pointing along the segment (x1, y1) -> (x2, y2)."""
    import math
    a = math.atan2(y2 - y1, x2 - x1)
    pts = [(x2, y2)] + [(x2 - size * math.cos(a + s * 0.45), y2 - size * math.sin(a + s * 0.45)) for s in (1, -1)]
    return '<polygon points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y in pts) + f'" fill="{colour}"/>'


def _polyline(pts, sw=0.9, colour="#000"):
    """Open path with an explicit polygon head at its last point."""
    d = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    return [f'<polyline points="{d}" fill="none" stroke="{colour}" stroke-width="{sw}"/>',
            _head(*pts[-2], *pts[-1], colour=colour)]


def _save(stem, svg, title, caption, source, generated):
    """Write the SVG, a 300 dpi PNG rendered with PyMuPDF (the Word fallback renderer) and the sidecar."""
    (OUT / f"{stem}.svg").write_text(svg, encoding="utf-8")
    (OUT / f"{stem}.md").write_text(
        f"# {title}\n\n**Caption.** {caption}\n\n**Source note.** {source}\n\n**Generated by.** "
        "`python -E -P papers/legal-bom/code/figures.py` (run from the workspace root; `-E -P` rather than "
        f"`-I` so the installed PyMuPDF can render the PNG). {generated}\n", encoding="utf-8")
    import fitz  # PyMuPDF, already installed (user site-packages): run with -E -P, not -I
    with fitz.open(stream=svg.encode("utf-8"), filetype="svg") as doc:
        doc[0].get_pixmap(dpi=300).save(OUT / f"{stem}.png")


# ------------------------------------------------------------------ F1: SBOM -> LBOM

# (SBOM element, LBOM equivalent in lbom). Left column: sources.md Part A (S1 NTIA 2021 baseline
# fields and p 16; S2 CISA 2026 hash and generation context; S5 CycloneDX 1.6 schema; S6 CISA VEX).
# Right column: what lbom records, per ENGINEERING.md.
MAPPING = [
    ("Component", "Legal document: contract terms, policy, statute, regulatory guidance, industry code, notice"),
    ("Supplier", "Issuer of the document"),
    ("Version", "Stated “last updated” or effective date"),
    ("Component hash value", "SHA-256 of the normalised text"),
    ("Dependency relationship", "Confirmed relation (incorporates, subject_to, governed_by, implied_by_law, "
                                "overrides) with the exact evidencing words"),
    ("Timestamp and generation context", "Retrieval time (UTC) and source URL or Wayback capture"),
    ("Vulnerability with VEX status, kept apart from components",
     "Advisory citing an authority, with state affected, not_affected or under_investigation and a justification"),
]
F1_CAPTION = ("Figure 1. From software bill of materials (SBOM) to legal bill of materials (LBOM). Each "
              "SBOM element on the left has the legal equivalent that the lbom tool records on the right. "
              "Both are emitted in CycloneDX 1.6: the document kind and the relation type are carried as "
              "properties, because the standard has no document component type and no typed dependency.")
F1_SOURCE = ("Source: SBOM elements from the NTIA (2021) and CISA (2026) minimum elements, the CycloneDX 1.6 "
             "specification and the CISA VEX minimum requirements; LBOM equivalents from the authors' lbom tool.")


def build_f1_svg():
    lx, rx, bw_l, bw_r, top, gap, line = 22, 222, 170, 373, 34, 7, 14
    rows, y = [], top
    for left, right in MAPPING:
        ll, rl = textwrap.wrap(left, 27), textwrap.wrap(right, 64)
        h = 10 + line * max(len(ll), len(rl))
        rows.append((y, h, ll, rl))
        y += h + gap
    out = _svg_open(W, y + 4)
    out.append(_text(lx + bw_l / 2, 18, "SBOM element", 13, "bold", anchor="middle"))
    out.append(_text(rx + bw_r / 2, 18, "LBOM equivalent (lbom)", 13, "bold", anchor="middle"))
    for i, (y, h, ll, rl) in enumerate(rows):
        out += [_rect(lx, y, bw_l, h, 1.0), _rect(rx, y, bw_r, h, 1.0)]
        out.append(f'<circle cx="{lx}" cy="{y + h / 2:.1f}" r="9" fill="#fff" stroke="#000" stroke-width="1"/>')
        out.append(_text(lx, y + h / 2 + 4, str(i + 1), 11, "bold", anchor="middle"))
        for j, t in enumerate(ll):
            out.append(_text(lx + 15, y + 15 + line * j, t))
        for j, t in enumerate(rl):
            out.append(_text(rx + 8, y + 15 + line * j, t))
        out += _polyline([(lx + bw_l + 3, y + h / 2), (rx - 3, y + h / 2)], 1.0)
    out.append("</svg>")
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------ F3: the worked example

SHORT = {  # figure labels only; full titles are in the BOM and T1
    "perplexity_comet_tos": "Comet Terms of Service",
    "perplexity_general_terms_2026_01_23": "Perplexity General Terms (23 Jan 2026)",
    "perplexity_general_terms_2027_01_01": "Perplexity General Terms (1 Jan 2027)",
    "perplexity_aup_2027_01_01": "Acceptable Use Policy (1 Jan 2027)",
    "perplexity_refunds_policy": "Refunds Policy",
    "perplexity_comet_privacy_notice": "Comet Privacy Notice",
    "perplexity_aup_current": "Acceptable Use Policy (in force)",
    "jams_rules": "JAMS Arbitration Rules",
    "shopify_terms_of_service": "Shopify Terms of Service",
    "merchant_terms_of_sale_standin": "Merchant terms of sale (stand-in)",
    "shopify_storefront_agent_policy": "Shopify storefront agent notice",
    "california_law": "California law",
    "sg_ucta_1977": "Unfair Contract Terms Act 1977",
    "mas_eupg": "MAS E-Payments User Protection Guidelines",  # fits at BW 350
    "abs_credit_card_code": "ABS Code of Practice – Credit Cards",
    "sg_eta_2010": "Electronic Transactions Act 2010",
    "sg_soga_1979": "Sale of Goods Act 1979",
    "sg_cpfta_2003": "Consumer Protection (Fair Trading) Act 2003",
}
# Vertical order within each layer column, chosen so that most edges join neighbours.
ORDER = {
    "agent": ["perplexity_comet_tos", "perplexity_general_terms_2026_01_23", "perplexity_general_terms_2027_01_01",
              "perplexity_aup_2027_01_01", "perplexity_refunds_policy", "perplexity_comet_privacy_notice",
              "perplexity_aup_current", "jams_rules"],
    "merchant": ["shopify_terms_of_service", "merchant_terms_of_sale_standin", "shopify_storefront_agent_policy"],
    "law": ["california_law", "sg_ucta_1977", "mas_eupg", "abs_credit_card_code", "sg_eta_2010",
            "sg_soga_1979", "sg_cpfta_2003"],
}
ABBR = {"incorporates": "inc", "subject_to": "sub", "governed_by": "gov", "implied_by_law": "law", "overrides": "ovr"}
# Edge class (TASKS.md Revision 3 B) as line weight and tone: greyscale-safe, no dashes.
CLASS_STYLE = {"express": (1.6, "#000"), "by_law": (0.75, "#000"), "annotation": (1.2, "#888")}
STATE_FILL = {"exploitable": "#000", "in_triage": "#999", "not_affected": "#fff"}
F3_CAPTION = ("Figure 3. The worked example as at 10 December 2026: a Singapore consumer buys a physical product "
              "from a Shopify-hosted merchant through Perplexity Comet. Boxes are the documents in the bill of "
              "materials, grouped into agent, merchant and law layers; arrows are the human-confirmed dependencies, "
              "labelled with their relation; line weight gives the edge class (heavy: express; thin: by law), and "
              "an asterisk marks a conditional edge from the stand-in; the grey line without an arrowhead is an "
              "annotation, not a dependency; circles mark the advisories attached to each document. The merchant's "
              "own terms are a labelled stand-in.")
F3_SOURCE = "Source: the authors' legal bill of materials for the scenario (outputs/scenario.cdx.json), built with lbom."


def _layout_f3(bom):
    import json
    from lbom import prop, edges  # noqa: E402 (code/ is on sys.path when run as a script)
    comps = {c["bom-ref"]: c for c in bom["components"]}
    for layer, ids in ORDER.items():
        for i in ids:
            assert prop(comps[i], "lbom:layer") == layer, i
    assert {i for ids in ORDER.values() for i in ids} == set(comps), "ORDER must list every component"
    adv = {}
    for v in bom.get("vulnerabilities", []):
        for a in v["affects"]:
            adv.setdefault(a["ref"], []).append(v["analysis"]["state"])
    entry = next(d["dependsOn"] for d in bom["dependencies"] if d["ref"] == "scenario")
    from lbom import edge_classes, annotations, conditional_edges
    cls, cond = edge_classes(bom), set(conditional_edges(bom))
    eds = [(f, t, r, cls[(f, t, r)], (f, t, r) in cond) for f, t, r in edges(bom)]
    return comps, adv, entry, eds + [(f, t, r, "annotation", False) for f, t, r in annotations(bom)], prop


def build_f3_svg(bom):
    comps, adv, entry, eds, prop = _layout_f3(bom)
    BW, BH, VG, TOP3 = 150, 34, 12, 36
    colx = {"agent": 44, "merchant": 247, "law": 450}
    pos = {}
    for layer, ids in ORDER.items():
        y0 = TOP3 + (0 if layer != "merchant" else 3 * (BH + VG))
        for k, i in enumerate(ids):
            pos[i] = (colx[layer], y0 + k * (BH + VG))
    h = TOP3 + 8 * (BH + VG) + 84
    out = _svg_open(W, h)
    for layer, x in colx.items():
        out.append(_text(x + BW / 2, 16, f"{layer.capitalize()} layer", 13, "bold", anchor="middle"))
        out.append(f'<line x1="{x}" y1="{22}" x2="{x + BW}" y2="{22}" stroke="#000" stroke-width="0.75"/>')
    # Edges first, so that boxes and labels sit on top.
    pairs, labels, brackets = {}, [], []
    for f, t, r, k, conditional in eds:  # one line per (from, to, edge class); * marks a conditional edge
        pairs.setdefault((f, t, k), []).append(ABBR[r] + ("*" if conditional else ""))
    lane = {"agent": 0, "law": 0, "merchant": 0}
    # Cross-layer edges leave and enter boxes at spread-out points, so that lines and labels do not pile up.
    cross = list(dict.fromkeys((f, t) for (f, t, _) in pairs
                               if prop(comps[f], "lbom:layer") != prop(comps[t], "lbom:layer")))
    outs, ins = {}, {}
    for f, t in sorted(cross, key=lambda e: pos[e[1]][1]):
        outs.setdefault(f, []).append(t)
    for f, t in sorted(cross, key=lambda e: pos[e[0]][1]):
        ins.setdefault(t, []).append(f)

    def spread(lst, item):
        return BH * (lst.index(item) + 1) / (len(lst) + 1)
    for (f, t, cl), rs in pairs.items():
        sw, col = CLASS_STYLE[cl]
        same = [k for (a, b, k) in pairs if (a, b) == (f, t)]  # classes sharing this pair
        (fx, fy), (tx, ty) = pos[f], pos[t]
        lf, lt = prop(comps[f], "lbom:layer"), prop(comps[t], "lbom:layer")
        label = ", ".join(dict.fromkeys(rs))
        if lf == lt:
            k = ORDER[lf].index(t) - ORDER[lf].index(f)
            if abs(k) == 1:  # neighbours: a short vertical arrow, offset if the pair also runs the other way
                off = 0.3 if any((a, b) == (t, f) for (a, b, _) in pairs) else 0.5
                off += 0.2 * (same.index(cl) - (len(same) - 1) / 2)
                x = fx + BW * (off if k > 0 else 1 - off)
                y1, y2 = (fy + BH, ty) if k > 0 else (fy, ty + BH)
                out += _polyline([(x, y1), (x, y2)], sw, col)[:1 if cl == "annotation" else 2]
                labels.append((x - 3, (y1 + y2) / 2 + 4, label, "end"))  # left: advisory dots sit top-right
            else:  # bracket round the left of the column
                lane[lf] += 1
                bx, ys, yt = fx - 7 * lane[lf], fy + 8 + 3 * lane[lf], ty + BH / 2
                out += _polyline([(fx, ys), (bx, ys), (bx, yt), (fx, yt)], sw, col)[:1 if cl == "annotation" else 2]
                brackets.append((bx, ys, label))
        else:
            x1, x2 = (fx + BW, tx) if tx > fx else (fx, tx + BW)
            y1, y2 = fy + spread(outs[f], t), ty + spread(ins[t], f)
            out += _polyline([(x1, y1), (x2, y2)], sw, col)[:1 if cl == "annotation" else 2]
            frac = max(0.2, 24 / abs(x2 - x1))  # short edges: keep the label clear of the source box
            labels.append((x1 + (x2 - x1) * frac, y1 + (y2 - y1) * frac + 4, label, "middle"))
    if brackets:  # all brackets share one label when they share a relation; else label each
        if len({b[2] for b in brackets}) == 1:
            bx, ys, lab = min(brackets, key=lambda b: b[1])
            labels.append((2, ys - 4, lab, "start"))
        else:
            labels += [(bx - 2, ys - 3, lab, "end") for bx, ys, lab in brackets]
    for i, (x, y) in pos.items():
        status = prop(comps[i], "lbom:status")
        if status == "referenced":
            out += _dashed_rect(x, y, BW, BH)
        elif status == "stand_in":
            out += [_rect(x, y, BW, BH, 1.0), _rect(x + 2.5, y + 2.5, BW - 5, BH - 5, 0.75)]
        else:
            out.append(_rect(x, y, BW, BH, 2.0 if i in entry else 1.0))
        for j, part in enumerate(textwrap.wrap(SHORT[i], 26)[:2]):
            out.append(_text(x + 6, y + 14 + 12.5 * j, part, 11, "bold" if i in entry else "normal"))
        for k, st in enumerate(adv.get(i, [])):
            out.append(f'<circle cx="{x + BW - 6 - 8.5 * k:.1f}" cy="{y}" r="3.5" fill="{STATE_FILL[st]}" '
                       f'stroke="#000" stroke-width="0.75"/>')
    for x, y, t, anchor in labels:
        width = 5.2 * len(t) + 4
        x0 = x - (width if anchor == "end" else width / 2 if anchor == "middle" else 0)
        out.append(f'<rect x="{x0:.1f}" y="{y - 9:.1f}" width="{width:.1f}" height="12" fill="#fff" stroke="none"/>')
        out.append(_text(x0 + 2, y, t, 11, style="italic"))
    ly = h - 76
    out += [_rect(10, ly, 20, 11, 2.0), _text(36, ly + 9, "transaction's own agreement")]
    out += [_rect(178, ly, 20, 11, 1.0), _text(204, ly + 9, "captured (text hashed)")]
    out += _dashed_rect(318, ly, 20, 11) + [_text(344, ly + 9, "referenced, not captured")]
    out += [_rect(478, ly, 20, 11, 1.0), _rect(480.5, ly + 2.5, 15, 6, 0.75), _text(504, ly + 9, "stand-in")]
    ly2 = ly + 20
    for k, (st, lab) in enumerate((("exploitable", "advisory: affected"), ("in_triage", "advisory: under investigation"),
                                    ("not_affected", "advisory: not affected"))):
        x = 10 + k * 168
        out.append(f'<circle cx="{x + 10}" cy="{ly2 + 5}" r="3.5" fill="{STATE_FILL[st]}" stroke="#000" stroke-width="0.75"/>')
        out.append(_text(x + 20, ly2 + 9, lab))
    ly3 = ly2 + 19
    for k, (cl, lab) in enumerate((("express", "edge class: express"), ("by_law", "edge class: by law"),
                                    ("annotation", "annotation, not a dependency"))):
        x = 10 + k * 168
        sw, col = CLASS_STYLE[cl]
        out += _polyline([(x, ly3 + 5), (x + 22, ly3 + 5)], sw, col)[:1 if cl == "annotation" else 2]
        out.append(_text(x + 28, ly3 + 9, lab))
    out.append(_text(10, ly3 + 28, "inc incorporates; sub subject to; gov governed by; law implied by law; ovr overrides; "
                     "* conditional (from the stand-in)",
                     style="italic"))
    out.append("</svg>")
    return "\n".join(out) + "\n"


# ------------------------------------------------------------------ tables

def write_tables(bom):
    import csv
    from lbom import prop, dep_labels, STATES
    tdir = OUT.parent / "tables"
    tdir.mkdir(parents=True, exist_ok=True)
    with (tdir / "t1-components.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "title", "layer", "kind", "issuer", "status", "version", "sha256_text_prefix",
                    "depends_on (edge class; conditional = source is the stand-in)", "annotation (not a dependency)"])
        labels = dep_labels(bom)
        for c in bom["components"]:
            deps, notes = labels.get(c["bom-ref"], ([], []))
            w.writerow([c["bom-ref"], c["name"], prop(c, "lbom:layer"), prop(c, "lbom:kind"), c.get("publisher", ""),
                        prop(c, "lbom:status"), c.get("version", ""),
                        (c.get("hashes") or [{}])[0].get("content", "")[:12], "; ".join(deps), "; ".join(notes)])
    with (tdir / "t2-advisories.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["id", "affects", "authority", "issue", "proposed_state", "cyclonedx_state",
                    "cyclonedx_justification", "justification"])
        for v in bom.get("vulnerabilities", []):
            # Three states only (review-v3 A8): any qualifier after the state word moves into the issue text.
            proposed = prop(v, "lbom:proposed_state")
            state = next(st for st in STATES if proposed.startswith(st))
            rest = proposed[len(state):].strip()
            issue = v["description"] + (f" [State qualifier: {state} {rest}]" if rest else "")
            w.writerow([v["id"], "; ".join(a["ref"] for a in v["affects"]), v["source"]["name"], issue,
                        state, v["analysis"]["state"],
                        v["analysis"].get("justification", ""), v["analysis"]["detail"]])
    return tdir


def main():
    import json, sys
    sys.path.insert(0, str(Path(__file__).resolve().parent))  # explicit: this folder only, for lbom
    OUT.mkdir(parents=True, exist_ok=True)
    _save("f2-lbom-process", build_svg(), "F2: How an LBOM Is Built", CAPTION, SOURCE,
          "Stage text is the `STAGES` list in `code/figures.py`, which follows `ENGINEERING.md`.")
    _save("f1-sbom-to-lbom", build_f1_svg(), "F1: From SBOM to LBOM", F1_CAPTION, F1_SOURCE,
          "Rows are the `MAPPING` list in `code/figures.py`: left column from `sources.md` Part A (S1, S2, S5, S6), "
          "right column from `ENGINEERING.md`.")
    bom = json.loads((OUT.parent / "scenario.cdx.json").read_text(encoding="utf-8"))
    _save("f3-worked-example", build_f3_svg(bom), "F3: The Worked Example", F3_CAPTION, F3_SOURCE,
          "Drawn from `outputs/scenario.cdx.json` (components, confirmed dependencies with their relation, "
          "advisory states); box positions are the `ORDER` list and labels the `SHORT` list in `code/figures.py` "
          "(full titles in T1). Key: inc incorporates, sub subject to, gov governed by, law implied by law, ovr "
          "overrides. Edge class (`lbom:edge_class` in each dependency): express (incorporates, subject_to, "
          "governed_by), by_law (implied_by_law, overrides). A B2 row touching a B1 CONTEXT ONLY component is "
          "an `lbom:annotation`, not a dependency (grey, no arrowhead): 19 dependencies plus 1 annotation. `*` marks "
          "a dependency whose source is the stand-in merchant terms (`conditional` in its `lbom:dependency`). "
          "Three edges in this bill carry an `edge_class_review` flag for human decision (see ENGINEERING.md). The brackets on the left of the agent layer all carry the single label shown at top left.")
    tdir = write_tables(bom)
    print(f"wrote F1, F2, F3 (.svg, .png, .md) to {OUT} and T1, T2 to {tdir}")


if __name__ == "__main__":
    main()
