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
| `code/lbom.py` | The tool: capture, re-fetch, discovery, BOM build, diff, verifier, validation, rendering, tables, and `rebuild-all` |
| `code/test_lbom.py` | Tests |
| `data/scenario_config.json` | Engineering settings: layers, short version labels, capture files, hold-backs, the 2027 bill, and the recorded author decisions (advisory overrides, an advisory's effective date, the conditional marks, one evidence-as-row rule, the id renames) |
| `CLAUDE-INSTRUCTIONS.md` | The instructions Claude worked from, verbatim: the B2 compilation brief and the label-sheet instructions |
| `data/scenario.json` | The 2026 bill's input: 19 components, the evidenced dependencies (B2 plus the added ones), 15 advisories |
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
| `code/pilot.py`, `code/pilot_prompt.txt`, `code/pilot_labelsheet.py` | The pilot: model runs and scoring, the one fixed prompt, the label-sheet builder |
| `code/gptoss.py`, `code/refset_prompt_passage.txt`, `code/refset_prompt_bylaw.txt`, `code/verifier_prompt.txt` | gpt-oss:20b: the second reference set and the adversarial verifier, each with its one fixed prompt |
| `data/pilot/` | The Claude-drafted label sheets (`*_claude.csv`; `label_sheet.csv` and `by_law_sheet.csv` are identical copies), the gpt-oss labels of the same rows (`*_gptoss.csv`), the model pulls (`pull_log*.txt`), and the cached raw model outputs (`raw/`) |
| `data/verify/raw/` | The adversarial verifier's cached raw outputs |
| `outputs/pilot/` | Pilot results (`results.json`, `results.md`) and each model's parsed candidates |
| `outputs/verify/` | The deterministic verifier (`verifier.json`) and the adversarial verifier (`adversary.json`) |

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

To regenerate everything once the captures are present, run one command:

```sh
python -I code/lbom.py rebuild-all
```

From the stored captures and the cached model outputs, it rebuilds:
- both bills, with their Markdown and Mermaid renders, and the diff between them;
- discovery, and its match against B2;
- the deterministic verifier and the adversarial verifier's record;
- every pilot score (no model is queried);
- Tables T1 and T2.

It then validates both bills against the CycloneDX 1.6 schema, and exits non-zero if either fails
or if the schema check could not run.

`data/scenario.json` was parsed from the author's research tables by `lbom.py scenario`. Those
tables are not part of this repository, so `rebuild-all` starts from the stored `data/scenario.json`
here. Every step after that one can be rerun.

When we re-downloaded the documents on 12 December 2026, all 11 reproduced their recorded text
hash. The live Shopify Terms page served different raw bytes with the same text. A live page can
change at any time, so its text hash may stop matching. The Wayback captures should not change.

## What the Bills Contain

- **Components.** There are 19, in three layers (agent, merchant, law).
  - 11 are captured with a text hash.
  - 7 are referenced but not captured (current AUP, Refunds Policy, Comet Privacy Notice, JAMS
    Rules, California law, ABS Code of Practice, and the consumer's cardholder agreement with the
    card issuer). They have no hash. The bill marks each with `lbom:capture` = "not captured: no
    text, no hash", and the summaries print "referenced (not captured)". The cardholder agreement's
    version is "unknown".
  - 1 is a labelled stand-in: the merchant's terms of sale.
- **Dependencies.** Each bill has 22 dependencies plus 1 annotation.
  - Each is a relation in the reference set (B2) with quoted evidencing words. The types are
    incorporates, subject_to, governed_by, implied_by_law, overridden_by and regulated_by.
    Every edge runs from the dependent source to the source it depends on, so a CycloneDX
    `dependsOn` reads "the contract depends on the statute". `overridden_by` means that a statute,
    or another document's clause, displaces a term of the source; it replaced `overrides`, which ran
    the other way (round 13, 16 December 2026). `regulated_by` means that a statute or regulator
    governs the contract or its performance without writing terms into it. B2 keeps its row ids;
    edges whose id named the old direction are renamed in the bill (for example
    `dep_merchant_overridden_by_cpfta`), each carrying its B2 id as `b2_id`
    (`id_renames` in `data/scenario_config.json`). The "confirmed" flag was set from that
    set, which an AI research assistant compiled (see Evaluation Protocol).
  - B2 was revised on 13 December 2026, after the author's review:
    - two edges were added on the Consumer Protection (Fair Trading) Act 2003 (CPFTA): its
      anti-contracting-out provision (s 35(1)), by which the merchant terms, and likewise the General
      Terms, are overridden_by the CPFTA. B2 records that s 35 does not reach the CPFTA's Part 3 remedies;
    - the stand-in merchant terms → CPFTA edge was retyped from implied_by_law to regulated_by
      (CPFTA Part 2, ss 3(a), 6(1) and 7(5));
    - the two General Terms → CPFTA edges added earlier were dropped;
    - one edge was added: the cardholder agreement is regulated by the MAS E-Payments User Protection
      Guidelines (EUPG) (para 2.1, "account agreement"; narrowed to the paragraphs the EUPG keeps
      for cards, paras 4.2–4.6, 4.10–4.12 and 4.14–4.16). Liability apportionment for cards stays
      with the EUPG → ABS Code edge (fn 3). No captured contract names the cardholder agreement; the
      EUPG presupposes it, and the bill records that note.
  - B2 was revised again on 16 December 2026: every override edge now runs from the contract it acts
    on; the UCTA choice-of-law edge runs from the General Terms' governing-law clause (s 11.7) to
    UCTA s 27(2), not from UCTA to California law; and the Comet Terms → MAS EUPG edge is
    regulated_by, not implied_by_law.
  - Each has an edge class: express (incorporates, subject_to, governed_by) or by_law
    (implied_by_law, overridden_by, regulated_by). By type: incorporates 8, overridden_by 4,
    implied_by_law 3, regulated_by 3, subject_to 2, governed_by 2. By class: express 12, by_law 10.
  - Each also carries an `lbom:basis` property, which records two attributes separately:
    - the relation type;
    - the evidential basis: the kind of document whose words evidence the edge (contract,
      legislation, regulatory or other).

    The basis is the kind of the document that holds the evidencing words. When the source has no
    text (the stand-in or an uncaptured document), that is the target. The counts are contract 12,
    legislation 7 and regulatory 3. In two edges the basis and the class disagree:
    - the General Terms' privacy reference, overridden_by the Comet Terms, is class by_law, but its
      basis is contract;
    - the MAS reference to the ABS Code is class express, but its basis is regulatory.
  - A relation that touches a document marked as context only (the Shopify Terms, which bind the
    merchant, not the consumer) is recorded as an `lbom:annotation`, outside the dependency graph.
  - Five dependencies in each bill are marked `conditional`:
    - the three whose source is the stand-in merchant terms (to the Sale of Goods Act, the
      Electronic Transactions Act and the CPFTA);
    - the stand-in overridden_by the CPFTA (s 35(1)). This one and the stand-in's CPFTA edge hold only
      if Singapore law, or a Singapore court applying the Act, reaches the sale with a merchant
      abroad (author decision, 13 December 2026), a question the paper does not pursue;
    - the General Terms overridden_by the CPFTA (s 35(1)), for which B2 states a condition.
  - Three dependencies in each bill carry an `edge_class_review` flag, where the class rule fits
    poorly. They are left for a human decision.
- **Advisories.** There are 15, with states affected, not_affected or under_investigation, mapped
  to CycloneDX `exploitable`, `not_affected` and `in_triage`.
  - Each state is assessed as at 10 December 2026 (`lbom:state_as_at`).
  - One advisory, on the 2027 agentic exclusions, is under_investigation (author decision,
    13 December 2026) and also has an `lbom:effective_from` of 1 January 2027.
- **The 2027 bill.** It is built by one rule with no hand edits: every B2 row marked "2027
  counterpart of X" takes the place of row X. `outputs/scenario_diff.json` is the tool's unedited
  output.

## Evaluation Protocol (in Brief)

Discovery is deterministic and uses regular expressions only: links to legal documents,
incorporation wording, governing law, named statutes and section references. It proposes
candidates and never confirms them. It was scored against a reference set of evidenced
dependencies, "B2".

- **Who compiled B2.** An AI research assistant compiled B2: Claude Opus 5.5 (model ID
  `claude-opus-5-5`), run between 10 and 13 December 2026, working from the captured texts. Its brief
  is in `CLAUDE-INSTRUCTIONS.md`. Unlike the local models' outputs, which are cached with their
  digests and can be regenerated, the main reference set cannot be regenerated by digest. The "confirmed" flags were set from that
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
- **Agreement with an agent-compiled reference set.** This is not recall against ground truth.
  - 11 of the 20 scored relations were found (55.0%). This is the figure set before the run.
  - Leaving out the 5 implied-by-law relations, 11 of 15 (73.3%) were found. That exclusion was
    chosen after the results were seen.
  - Scored on the 19 dependencies only, leaving out the annotation, the figures are 11/19, or 11/14
    without implied-by-law.
  - By relation, in B2's types as scored (before round 13): incorporates 7/8, overrides 2/2,
    governed_by 2/2, subject_to 0/3, implied_by_law 0/5.
- **Precision.**
  - At least 22 of the 420 candidates (5.2%) were used by some B2 relation. It is a lower bound,
    because B2 lists only what this scenario needs, so an unused candidate is not necessarily
    false.
  - By candidate kind (used/total): link 4/45, incorporation 7/109, governing_law 8/39,
    statutory_ref 1/55, section_ref 2/172.
  - The 22 candidates map to 11 relations because one clause often triggers several patterns,
    and one candidate serves two relations.

## Limits

- **The merchant's terms are a stand-in.** No real merchant's terms were captured. All three
  edges from them are conditional.
- **B2 scores are frozen.** Every score against B2 uses `data/b2_frozen.json`, B2 as it stood
  before the 13 December 2026 revisions. Rows added or revised since are not scored, so the
  discovery scores, Table 2 and the agreement figures are unchanged.
- **No human coder.** The same AI research assistant compiled the components, the dependencies
  and the advisories. The evaluation measures discovery against that model-compiled set, and
  against two more sets compiled by language models (see Local-Model Pilot). Agreement between
  those sets is measured, but no human coded or checked any of them. The next step is human coding,
  with an agreement check.
- **The counts are specific to this scenario.** They are not a measure of how many documents agent
  transactions involve in general.
  - The 19 components count two versions of the Perplexity General Terms separately. Counted
    once, there are 18 documents; if the two AUP entries are also counted once, there are 17.
  - One component, California law, is a body of law named by a term, not a document.
- **The diff compares dependency targets.** A row swapped for its counterpart on the same pair of
  documents is not reported. The two General Terms versions are separate components, so the
  change shows as rewiring rather than as a changed hash.
- **Statute versions.**
  - Statutes were read from Wayback copies of Singapore Statutes Online. The versions are
    recorded in `data/scenario.json`.
  - The CPFTA capture joins s 4 (as at 31 Dec 2021), the Second Schedule (as at 2025) and s 35
    (from 1 Nov 2022) into one hash.
  - The law is stated as at 10 December 2026.

## Local-Model Pilot

The pilot asks whether locally run language models, from model families independent of the
assistant that compiled B2, find dependencies that the regex discovery missed.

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
python -I code/gptoss.py run   # gpt-oss:20b: second reference set and adversarial verifier (cached)
```

The cached outputs are included, so scoring alone (or `rebuild-all`) reproduces the tables below. Do not run
`code/pilot_labelsheet.py` here. It was a one-time builder: it reads the superseded component
sheet, which is not included, and it would overwrite the coded label sheets.

**The reference sets.** Every score below is agreement with an agent-compiled reference set. None of
them is recall against ground truth.
- **B2** is the 19 dependencies described above, compiled by the AI research assistant.
- **The Claude-drafted set.** A script cut a label sheet with no language model: 380 passages from
  the 11 captured texts that pass a broad name filter (`code/pilot_labelsheet.py`), plus 70 pairs of
  a contract and a body of law.
  - A Claude agent (Claude Opus 5.5, `claude-opus-5-5`), working blind to B2 and to every
    candidate, labelled both sheets (`data/pilot/*_claude.csv`). Its instructions are in
    `CLAUDE-INSTRUCTIONS.md`; its labels, like B2, cannot be regenerated by digest.
  - The author's verification of these labels has been removed, so the set is the agent's draft.
  - It holds 33 express edges and 23 implied-by-law pairs.
- **The gpt-oss set.** gpt-oss:20b, a model family outside the pilot, labelled the same 380 passages
  and 70 pairs locally (`code/gptoss.py`).
  - It ran blind to B2 and to every candidate, with one fixed prompt for each sheet, at temperature
    0 and seed 42, on the CPU, with low reasoning effort.
  - Its tag and digest: `gpt-oss:20b`, `f38aa0c53da5f8c49d08c43a99df24ff53167fe68e24664a7777288e7656fdfe`.
  - It holds 51 express edges and 29 implied-by-law pairs.

**Results** (from `outputs/pilot/results.md`; express edges matched / reference size):

| Method | Candidates | Fabricated quotes | B2 (19) | Claude-drafted set (33) | gpt-oss set (51) |
|---|---|---|---|---|---|
| regex baseline | 420 | 0 | 11 (57.9%) | 23 (69.7%) | 29 (56.9%) |
| qwen3:14b | 219 | 12 | 11 (57.9%) | 21 (63.6%) | 24 (47.1%) |
| gemma3:12b | 418 | 32 | 12 (63.2%) | 25 (75.8%) | 33 (64.7%) |
| llama3.1:8b | 286 | 33 | 11 (57.9%) | 23 (69.7%) | 25 (49.0%) |
| mistral-nemo:12b | 323 | 72 | 11 (57.9%) | 20 (60.6%) | 24 (47.1%) |

**The same, with matches through fabricated quotes removed.** A candidate whose quote is not
verbatim cannot match.

| Method | B2 (19) | Claude-drafted set (33) | gpt-oss set (51) |
|---|---|---|---|
| regex baseline | 11 | 23 | 29 |
| qwen3:14b | 9 | 20 | 23 |
| gemma3:12b | 12 | 25 | 33 |
| llama3.1:8b | 10 | 22 | 24 |
| mistral-nemo:12b | 10 | 18 | 21 |

- **gemma3's gain survives.** None of its matches rests on a fabricated quote. It leads the regex by
  1, 2 and 4 edges against the three sets.
- **Precision lower bounds** are in `results.md`.
- **Overlap across the four models:** against B2, the union is 13 and the intersection 10.
- **Implied-by-law edges:** no method found any. They have no evidencing text.
- **Agreement between the reference sets** (raw agreement, Cohen's kappa, n):
  - Claude-drafted against gpt-oss:

    | Measure | Raw | Kappa | n |
    |---|---|---|---|
    | Dependency Y/N | 0.792 | 0.527 | 380 |
    | Target, where both said Y | 0.923 | 0.870 | 78 |
    | Type, where both said Y | 0.590 | 0.356 | 78 |
    | Implied-by-law Y/N | 0.629 | 0.211 | 70 |

  - B2 against each set, on edge type: 10 of B2's 14 express edges are in each set.

    | Set | Raw | Kappa | n |
    |---|---|---|---|
    | Claude-drafted | 0.700 | 0.552 | 10 |
    | gpt-oss | 0.800 | 0.683 | 10 |

    Implied-by-law pairs found in both B2 and the set: 4 for each set (B2 has 5).

## Verifiers

**Deterministic** (`outputs/verify/verifier.json`). It runs three checks on each confirmed dependency:
- (a) the evidencing words appear verbatim in a hashed capture of the edge's documents. Only
  whitespace is normalised, and the non-breaking hyphen is read as "-".
- (b) that capture's hash matches the bill.
- (c) each cited section number opens a line of the capture.

| Bill | Edges | (a) pass / fail | (b) pass / fail | (c) pass / fail / no number cited |
|---|---|---|---|---|
| 10 Dec 2026 | 22 | 22 / 0 | 22 / 0 | 15 / 0 / 7 |
| 1 Jan 2027 | 22 | 22 / 0 | 22 / 0 | 17 / 0 / 5 |

The CPFTA capture includes s 35 (version from 1 November 2022), as a third raw file.

**Adversarial** (`outputs/verify/adversary.json`). gpt-oss:20b argued against 27 of the 28
distinct edges across both bills and disputed 22. Its arguments are recorded as data only. It
decides nothing, and several of its arguments are plainly wrong. Six answers are marked `stale`:
those edges were revised after the model answered, and the model is no longer available locally to
ask again. The cardholder agreement edge was never put to it.

**Limits of the pilot.**
- Both labelled sets are drawn only from passages that passed a regex name filter, which favours
  the regex baseline.
- All three reference sets were compiled by language-model agents; no human coded any of them.
- The counts are small, so the differences between methods are within a few edges.
- llama3.1 lost 18 of its 87 windows, and mistral-nemo 1, to output cut off at the 2,048-token
  limit. Those windows count as returning no candidates.
- gpt-oss ran on the CPU because the GPU was busy; CPU and GPU arithmetic can differ, so a GPU
  rerun may not give identical labels.

## AI Assistance

AI agents (Anthropic's Claude Opus 5.5, model ID `claude-opus-5-5`, used 10–13 December 2026)
assisted, under the author's direction, with source retrieval, compiling the reference set (B2),
drafting the Claude pilot sheets, the code and drafting. `CLAUDE-INSTRUCTIONS.md` holds, verbatim,
the B2 compilation brief and the label-sheet instructions. A locally run open-weight model (gpt-oss:20b)
labelled the second reference set and acted as the adversarial verifier.

## Licence

- The code (`code/`) is under the MIT License; see `LICENSE`.
- The data and outputs are under CC BY 4.0; see `LICENSE-DATA`. There are two exceptions:
  - the CycloneDX schema files (Apache-2.0);
  - short quotations from third-party documents, which remain their owners' material.

## Citation

Kevan Jia Wei Wee, 'A Legal Bill of Materials for AI Agent Transactions' (Stanford Computational Law Report, forthcoming)
