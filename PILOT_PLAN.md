# Local-model discovery pilot: preregistration

Fixed on 12 December 2026, before any model output was seen. Do not change
anything below after a run starts. If a change is unavoidable, record it
under "Deviations" with the date and the reason, and report it in the essay.

## Question

Can locally run language models from model families independent of the
assistant that compiled B2 find the dependencies the regex discovery
missed? How do they compare with the regex baseline on recall and precision?

## Reporting commitment

The result is reported in the essay whatever it shows. A weak result is
reported as a weak result.

## Reference sets

1. **B2:** the existing reference set, compiled by an AI assistant, with 19
   dependencies (annotation excluded).
2. **H:** the author's own coding. The author codes it blind to B2 and to
   all candidates, using `data/pilot/coding_sheet.csv`. All headline
   figures are scored against H. Scores against B2 are secondary.
   Agreement between H and B2 is reported as dependency-level overlap, plus
   Cohen's kappa on type where both sets have an edge.

## Models

These run locally through Ollama: no API calls, temperature 0, fixed seed 42,
and the exact model tag and digest recorded from `ollama list`.

- qwen3:14b (Alibaba)
- gemma3:12b (Google)
- llama3.1:8b (Meta)
- mistral-nemo:12b (Mistral AI)

No Anthropic model is used. If a model cannot run, it is dropped and the
drop is recorded. It is not replaced by one picked after any results are
seen.

## Input and prompt

- **Input:** the same captured texts and the same 18 components that the
  regex discovery used. Long documents are split into fixed windows with a
  fixed overlap, and these settings are set before the run.
- **Prompt:** one prompt, written once and stored in
  `code/pilot_prompt.txt`.
- **What the prompt asks for:** every passage in which the text names
  another legal source and creates a relation to it. For each passage it
  returns the verbatim evidence quote, the target named, and one type from:
  incorporates, subject_to, governed_by, implied_by_law, overrides.
- **Output format:** JSON.
- **No tuning:** the prompt is not tuned against B2, H or any score.

## Scoring

- **Match rule:** the existing one. A match is a 50-character overlap
  between the candidate's evidence text and the reference evidence text.
  The rule is unchanged.
- **Per model:**
  - candidates;
  - matched dependencies;
  - recall (matched / reference size);
  - precision lower bound (matched candidates / candidates).
- **Same table:** the regex baseline is reported in the same table, scored
  against H and against B2.
- **Fabricated quotes:** a candidate whose quote does not appear verbatim in
  the source text is counted as fabricated and reported separately.
- **Overlap across models:** the union and the intersection across models
  are reported.

## Amendment 1 (12 December 2026, before any pilot result was read): WITHDRAWN

Withdrawn by the author on 12 December 2026, still before any result was
read. The pilot uses the four local models only. The text is kept below as
a record.

**Phase 2 adds two hosted models.** It uses the same prompt, windows and
scoring as phase 1. It runs only after H is coded.

- **An OpenAI model.** It is pinned to a dated snapshot, recorded at run
  time, at temperature 0. It counts as a model family independent of B2.
- **An Anthropic Opus model.** It is pinned to the exact model ID,
  temperature 0. It is the same family as the assistant that compiled B2,
  so it is a circularity probe and not an independent model.
  - It is scored against both H and B2.
  - The difference (recall against B2 minus recall against H) is reported
    as a self-agreement gap.
  - It is reported separately from the independent models.
  - It is never used as evidence of discovery quality against B2 alone.

**Rules for both:**

- Only the captured public texts are sent. Nothing identifies the author.
- The API cost is recorded.
- If either cannot run, it is dropped and the drop is recorded. It is not
  replaced.

## Amendment 2 (12 December 2026, before any pilot result was read): how H is coded

H is coded from a pre-cut label sheet, `data/pilot/label_sheet.csv`. The
script `code/pilot_labelsheet.py` builds it, with no language model.

**Filter.** The script selects every sentence in the 11 captured component
texts that matches a broad name filter:

- a capitalised phrase ending in Terms, Policy, Agreement, Act, Guidelines,
  Procedures, Rules, Regulations, Convention, Code, Notice or Addendum, not
  preceded by "this" or "these";
- "law of" or "laws of";
- a URL;
- "JAMS";
- "statute" or "statutory".

It selected 380 passages.

**What the author enters for each passage:**

- dependency (Y/N);
- target: one of the 18 component ids, or "other";
- type: one of the five types.

**What counts in H.** H's express edges are the Y rows whose target is a
component id.

**Edges that come from law.** The author lists the implied_by_law edges
separately, in `data/pilot/by_law_sheet.csv`. These edges do not depend on
any wording in the contract.

**The limit.** H can contain only express edges whose evidencing sentence
passed the filter. The essay states this limit.

## Amendment 3 (12 December 2026, author decision; the author has not seen any pilot result)

**The first cut.** A fresh Claude agent pre-labels both sheets. The author
then reviews and corrects them.

- **Blind conditions.** The agent works without access to:
  - B2 or scenario*.json;
  - discovery_vs_b2.json or any candidates file;
  - outputs/;
  - sources.md, research-notes.md, draft.md and review files.
- **Frozen copies.** Its labels are frozen as `data/pilot/label_sheet_claude.csv`
  and `data/pilot/by_law_sheet_claude.csv`. The author edits
  `label_sheet.csv` and `by_law_sheet.csv`.

**Consequence for reporting.**

- H is described as human-reviewed: drafted by the AI research assistant and
  reviewed for correctness by the author. It is not described as independent
  human coding. This wording was confirmed by the author on 12 December 2026.
  The essay calls H "an author-verified answer key". By the author's decision,
  the essay does not state how many labels were changed. The repository holds
  the record instead: the frozen `_claude` copies next to the final sheets.
- The report includes:
  - the number and rate of labels the author changed, which is the measure
    of human correction;
  - scores against both the Claude pre-labels and the final H.
- The essay states the anchoring risk.

## Deviations

Recorded in full in ENGINEERING.md, under "Local-model discovery pilot". In
brief:

1. **Settings the plan did not specify.** These were fixed in code before
   any run:
   - JSON output mode;
   - a context limit of 8,192 tokens and an output limit of 2,048;
   - 6,000-character windows with an overlap of 600;
   - the rule for duplicates;
   - the test for a fabricated quote: case-sensitive, after whitespace and
     quote marks are normalised, with no ellipses.
2. **One HTTP 500 from Ollama.** The identical request was retried once, and
   the retry succeeded.
3. **Two passes.** The second pass resumed from the cache, with the same code
   and settings.
4. **Reporting lines added after the results.** Two lines were added after
   the results had been seen: matches that rest only on fabricated quotes,
   and windows lost to parse errors. No score changed.
5. **Output-limit truncation.** 18 llama3.1 windows and one mistral-nemo
   window hit the output limit and are counted as returning no candidates.
   The limit was not raised.
