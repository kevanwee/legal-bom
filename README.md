# lbom: A Legal Bill of Materials for an AI Agent Transaction

This repository holds the code and results behind the worked example in "A Legal Bill of
Materials for AI Agent Transactions". It contains:

- `lbom`, a small tool that records the legal documents a transaction depends on as a
  CycloneDX 1.6 bill of materials (BOM). Each document carries a hash of its text. Each dependency
  carries its relation and the exact evidencing words. Advisories carry VEX-style states.
- The bills, diffs, figures and tables built with `lbom` for one scenario.

**Scenario.** A consumer habitually resident in Singapore uses the Perplexity Comet browser agent
to buy a physical product from an independent Shopify-hosted merchant, paying with a
Singapore-issued card. The law and the documents are stated as at **10 December 2026**. A second
bill states the same purchase as at 1 January 2027, when new Perplexity General Terms take effect.

This is research code and data, not legal advice.

## Contents

| Path | What it is |
|---|---|
| `code/lbom.py` | The tool: capture, re-fetch, discovery, BOM build, diff, validation, rendering |
| `code/figures.py` | Figures F1 to F3 (SVG and 300 dpi PNG) and tables T1 and T2 |
| `code/test_lbom.py` | Tests |
| `data/scenario_config.json` | Engineering settings: layers, short version labels, capture files, hold-backs, the 2027 bill |
| `data/scenario.json` | The 2026 bill's input: 18 components, the reference set of evidenced dependencies (B2), 15 advisories |
| `data/scenario_2027-01-01.json` | The 2027 bill's input, derived from `scenario.json` by one rule (below) |
| `data/candidates_*.json` | Candidate dependencies proposed by discovery (unconfirmed) |
| `data/discovery_vs_b2.json` | Discovery scored against the reference set (B2) |
| `data/raw/cyclonedx/` | Local copies of the CycloneDX 1.6 schema (Apache-2.0), for offline validation |
| `captures/MANIFEST.csv` | Each captured document: public source URL (a Wayback capture where one exists), retrieval time, raw-file SHA-256 and normalised-text SHA-256 |
| `outputs/scenario.cdx.json`, `outputs/scenario_2027-01-01.cdx.json` | The two bills (CycloneDX 1.6, schema-valid) |
| `outputs/scenario_diff.json` | `lbom diff` of the two bills, unedited |
| `outputs/discovery_general_2026_vs_2027.json` | Discovery run on the 2026 and 2027 General Terms with the same patterns, compared |
| `outputs/lbom-summary*.md`, `outputs/lbom-graph*.mmd` | Markdown table and Mermaid graph of each bill |
| `outputs/figures/` | F1 (SBOM to LBOM mapping), F2 (how a bill is built), F3 (the worked example) |
| `outputs/tables/` | T1 (components) and T2 (advisories) |
| `PILOT_PLAN.md` | Preregistration of the local-model pilot, with its amendments and deviations |
| `code/pilot.py`, `code/pilot_prompt.txt`, `code/pilot_labelsheet.py` | The pilot: model runs and scoring, the one fixed prompt, the label-sheet builder |
| `data/pilot/` | Reference set H (`label_sheet.csv`, `by_law_sheet.csv`), the frozen first cut (`*_claude.csv`), the model pulls (`pull_log.txt`), and the cached raw model outputs (`raw/`) |
| `outputs/pilot/` | Pilot results (`results.json`, `results.md`) and each model's parsed candidates |

The full texts of the captured documents are **not** included, because they are third-party
material. `captures/MANIFEST.csv` and the `refetch` command let anyone download them again from
their public sources and check them against the recorded hashes.

## How to Rerun

You need Python 3 (tested with 3.14.2). `lbom.py` runs on the standard library alone; the two
pinned packages add schema validation and PDF reading. Run all commands from the repository root.

```sh
python -m venv .venv
. .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 1. Tests on the shipped results (no network). Two tests skip: one needs the captured
#    texts, one needs the research tables, which are not part of this repository.
python -I code/test_lbom.py

# 2. Re-download the 11 captured documents from their public URLs and check the text hashes.
#    Obeys robots.txt, waits 1.5 s between requests, never works around a refusal, and
#    caches under data/raw/refetch/ (git-ignored).
python -I code/lbom.py refetch captures/MANIFEST.csv

# 3. Tests again: now the bills and the candidates are also rebuilt from the captures
#    and compared with the shipped files.
python -I code/test_lbom.py
```

To regenerate the outputs once the captures are present:

```sh
L="python -I code/lbom.py"
$L build data/scenario.json --out outputs/scenario.cdx.json --mmd outputs/lbom-graph.mmd --md outputs/lbom-summary.md
$L build data/scenario_2027-01-01.json --out outputs/scenario_2027-01-01.cdx.json --mmd outputs/lbom-graph_2027-01-01.mmd --md outputs/lbom-summary_2027-01-01.md
$L diff outputs/scenario.cdx.json outputs/scenario_2027-01-01.cdx.json > outputs/scenario_diff.json
$L discover data/captures/perplexity_comet_tos_20261206102344.json data/captures/perplexity_general_terms_2026_01_23_20261205073059.json data/captures/perplexity_general_terms_2027_01_01_20261205073102.json data/captures/perplexity_aup_2027_01_01_20261205215752.json data/captures/shopify_terms_of_service_file.json data/captures/shopify_storefront_agent_policy_file.json data/captures/sg_eta_2010_20240716170948.json data/captures/sg_ucta_1977_20240914005234.json data/captures/sg_cpfta_2003_20240811190541.json data/captures/sg_soga_1979_20251206184310.json data/captures/mas_eupg_20241123080123.json --out data/candidates_scenario.json
$L match data/candidates_scenario.json data/scenario.json --out data/discovery_vs_b2.json
$L discover data/captures/perplexity_general_terms_2026_01_23_20261205073059.json --out data/candidates_general_2026.json
$L discover data/captures/perplexity_general_terms_2027_01_01_20261205073102.json --out data/candidates_general_2027.json
$L candiff data/candidates_general_2026.json data/candidates_general_2027.json --out outputs/discovery_general_2026_vs_2027.json
$L validate outputs/scenario.cdx.json
python -I code/figures.py       # F1-F3 (SVG, PNG, caption sidecar) and T1-T2
```

`data/scenario.json` was parsed from the author's research tables by `lbom.py scenario`. Those
tables are not part of this repository, so that one step cannot be rerun here. Every step after
it can.

When we re-downloaded the documents on 12 December 2026, all 11 reproduced their recorded text
hash. The live Shopify Terms page served different raw bytes with the same text. A live page can
change at any time, so its text hash may stop matching. The Wayback captures should not change.

## What the Bills Contain

- **Components.** There are 18, in three layers (agent, merchant, law).
  - 11 are captured with a text hash.
  - 6 are referenced but not captured (current AUP, Refunds Policy, Comet Privacy Notice, JAMS
    Rules, California law, ABS Code of Practice).
  - 1 is a labelled stand-in: the merchant's terms of sale.
- **Dependencies.** Each bill has 19 dependencies plus 1 annotation.
  - A dependency is a relation in the reference set (B2) with quoted evidencing words: incorporates,
    subject_to, governed_by, implied_by_law or overrides. Its "confirmed" flag was set from that set,
    which an AI research assistant compiled (see Evaluation Protocol).
  - Each has an edge class: express (incorporates, subject_to, governed_by) or by_law
    (implied_by_law, overrides). The count is express 12, by_law 7.
  - A relation that touches a document marked as context only (the Shopify Terms, which bind the
    merchant, not the consumer) is recorded as an `lbom:annotation`, outside the dependency graph.
  - The three dependencies whose source is the stand-in merchant terms are marked `conditional`.
    They have no evidencing words of their own; their evidence is the statute's words.
  - Three dependencies in each bill carry an `edge_class_review` flag, where the class rule fits
    poorly. They are left for a human decision.
- **Advisories.** There are 15, with states affected, not_affected or under_investigation, mapped
  to CycloneDX `exploitable`, `not_affected` and `in_triage`.
- **The 2027 bill.** It is built by one rule with no hand edits: every B2 row marked "2027
  counterpart of X" takes the place of row X. `outputs/scenario_diff.json` is the tool's unedited
  output.

## Evaluation Protocol (in Brief)

Discovery is deterministic and uses regular expressions only: links to legal documents,
incorporation wording, governing law, named statutes and section references. It proposes
candidates and never confirms them. It was scored against a reference set of evidenced
dependencies, "B2".

- **Who compiled B2.** An AI research assistant compiled B2: a large language model agent
  (Anthropic's Claude) working from the captured texts. The "confirmed" flags were set from that
  set. No human hand-coded or checked it, and there was no agreement measure.
- **Order.** On 10 December 2026, the assistant wrote B2 at 14:51 UTC, without sight of any
  candidates. Discovery first ran on the scenario at 15:00 UTC. The patterns were last changed
  at 14:16 UTC and were not tuned to B2 afterwards.
- **What B2 is.** B2 is a single model-compiled set, fixed in advance. It is not an independent
  gold standard: it has no human coder and no agreement measure. The figures are indicative.
- **The match rule.** Both texts are normalised. A candidate matches a B2 relation when it comes
  from the relation's source or target document, and the first 50 characters of the candidate's
  snippet occur in a quoted stretch of the B2 evidence, or the reverse.
  - The test is lexical. It does not check the candidate's target, and the matches were not each
    checked by hand.
- **Recall.**
  - 11 of the 20 scored relations were found (55.0%). This is the figure set before the run.
  - Leaving out the 5 implied-by-law relations, recall is 11/15 (73.3%). That exclusion was
    chosen after the results were seen.
  - Scored on the 19 dependencies only, leaving out the annotation, recall is 11/19, or 11/14
    without implied-by-law.
  - By relation: incorporates 7/8, overrides 2/2, governed_by 2/2, subject_to 0/3,
    implied_by_law 0/5.
- **Precision.**
  - At least 22 of the 420 candidates (5.2%) were used by some B2 relation. It is a lower bound,
    because B2 lists only what this scenario needs, so an unused candidate is not necessarily
    false.
  - By candidate kind (used/total): link 4/45, incorporation 7/109, governing_law 8/39,
    statutory_ref 1/55, section_ref 2/172.
  - The 22 candidates map to 11 relations because one clause often triggers several patterns,
    and one candidate serves two relations.

## Limits

- **The merchant's terms are a stand-in.** No real merchant's terms were captured. The edges from
  them are conditional.
- **No human coder.** The same AI research assistant compiled the components, the dependencies
  and the advisories. The evaluation measures discovery against that model-compiled set. No human
  coded or checked the reference set, and there is no agreement measure. The next step is human
  coding of the reference set, with an agreement check.
- **The counts are specific to this scenario.** They are not a measure of how many documents agent
  transactions involve in general.
  - The 18 components count two versions of the Perplexity General Terms separately. Counted
    once, there are 17 documents; if the two AUP entries are also counted once, there are 16.
  - One component, California law, is a body of law named by a term, not a document.
- **The diff compares dependency targets.** A row swapped for its counterpart on the same pair of
  documents is not reported. The two General Terms versions are separate components, so the
  change shows as rewiring rather than as a changed hash.
- **Statute versions.**
  - Statutes were read from Wayback copies of Singapore Statutes Online. The versions are
    recorded in `data/scenario.json`.
  - The CPFTA capture joins s 4 (as at 31 Dec 2021) and the Second Schedule (as at 2025) into one
    hash.
  - The law is stated as at 10 December 2026.

## Local-Model Pilot

The pilot asks whether locally run language models, from model families independent of the
assistant that compiled B2, find dependencies that the regex discovery missed. It was
preregistered in `PILOT_PLAN.md` before any model output was seen, and it is reported whatever
it shows.

**Models.** All four run locally through Ollama. No hosted API is called.

| Model tag | Digest |
|---|---|
| qwen3:14b | `bdbd181c33f2ed1b31c972991882db3cf4d192569092138a7d29e973cd9debe8` |
| gemma3:12b | `b92b218582c521ba287f38f1d6057dcd3c6cbff036f13cac97b5d861f5e58ec3` |
| llama3.1:8b | `46e0c10c039e019119339687c3c1757cc81b9da49709a3b3924863ba87ca666e` |
| mistral-nemo:12b | `e7e06d107c6c86ed0cf45445f1790720b5092149c4c95f4d965844e9afbfdc89` |

**Settings.**
- One prompt (`code/pilot_prompt.txt`) is sent over 6,000-character windows that overlap by 600,
  giving 87 windows per model.
- Generation runs at temperature 0 and seed 42, with JSON output, a context of 8,192 tokens and
  at most 2,048 output tokens. qwen3 runs with thinking off.
- **Fabricated quote:** a quote that does not occur verbatim in the source text. The test is
  case-sensitive, after whitespace and quote marks are normalised.
- **Scoring:** the same 50-character match rule as above.

**How to rerun.** You need Ollama with the four tags above; check the digests with `ollama list`.
Both commands also need the captured texts, from `refetch` above (the fabricated-quote check reads
them).

```sh
python -I code/pilot.py run    # queries any model not yet cached in data/pilot/raw/, then scores
python -I code/pilot.py        # scores from the cached outputs (Ollama not needed)
```

The cached outputs are included, so scoring alone reproduces the table below. Do not run
`code/pilot_labelsheet.py` here. It was a one-time builder: it reads the superseded component
sheet, which is not included, and it would overwrite the coded label sheets.

**The reference sets.**
- **B2** is the 19 dependencies described above.
- **H** comes from a label sheet that a script cut with no language model: 380 passages from the
  11 captured texts that pass a broad name filter (`code/pilot_labelsheet.py`).
  - An AI research assistant (Anthropic's Claude), working blind to B2 and to all candidates,
    drafted the labels. The frozen copies are `data/pilot/*_claude.csv`.
  - The author then reviewed the labels for correctness.
  - H is therefore human-reviewed, not independent human coding.
  - H has 33 express edges. It also has 23 implied-by-law edges, listed separately in
    `by_law_sheet.csv`.

**Results** (from `outputs/pilot/results.md`):

| Method | Candidates | Fabricated quotes | Recall vs B2 (19) | Precision lower bound vs B2 | Recall vs H (33 express) | Precision lower bound vs H |
|---|---|---|---|---|---|---|
| regex baseline | 420 | 0 | 11/19 (57.9%) | 22/420 (5.2%) | 23/33 (69.7%) | 43/420 (10.2%) |
| qwen3:14b | 219 | 12 | 11/19 (57.9%) | 11/219 (5.0%) | 21/33 (63.6%) | 23/219 (10.5%) |
| gemma3:12b | 418 | 32 | 12/19 (63.2%) | 13/418 (3.1%) | 25/33 (75.8%) | 36/418 (8.6%) |
| llama3.1:8b | 286 | 33 | 11/19 (57.9%) | 10/286 (3.5%) | 23/33 (69.7%) | 23/286 (8.0%) |
| mistral-nemo:12b | 323 | 72 | 11/19 (57.9%) | 10/323 (3.1%) | 20/33 (60.6%) | 25/323 (7.7%) |

- **Overlap across the four models, against B2:** the union finds 13 of the 19 and the
  intersection 10.
- **Matches that rest only on fabricated quotes:** 2 B2 edges for qwen3, and 1 each for llama3.1
  and mistral-nemo.
- **Implied-by-law edges:** no method found any of H's 23. They have no evidencing text, so no
  text-based discovery can be expected to find them.
- **Agreement between H and B2:**
  - Express edges: 10 of B2's 14 are also in H, with Cohen's kappa on type of 0.552 over those 10.
  - Implied-by-law edges: 4 pairs appear in both (B2 has 5, H has 23).

**Limits of the pilot.**
- H is drawn only from passages that passed a regex name filter, which favours the regex
  baseline.
- Both reference sets began as Claude's work: B2 entirely, and H as a first cut that the author
  reviewed.
- The counts are small (19 and 33 edges), so the differences between methods are within a few
  edges.
- llama3.1 lost 18 of its 87 windows, and mistral-nemo 1, to output cut off at the 2,048-token
  limit. Those windows count as returning no candidates.

## AI Assistance

AI agents (Anthropic's Claude) assisted, under the author's direction, with source retrieval,
compiling the reference set, the code and drafting.

## Licence

- The code (`code/`) is under the MIT License; see `LICENSE`.
- The data and outputs are under CC BY 4.0; see `LICENSE-DATA`. There are two exceptions:
  - the CycloneDX schema files (Apache-2.0);
  - short quotations from third-party documents, which remain their owners' material.

## Citation

Kevan Jia Wei Wee, 'A Legal Bill of Materials for AI Agent Transactions' (Stanford Computational Law Report, forthcoming)
