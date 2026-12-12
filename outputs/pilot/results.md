# Local-model discovery pilot: results

Window 6000 characters, overlap 600; temperature 0, seed 42; prompt `code/pilot_prompt.txt`.

| Method | Candidates | Fabricated quotes | Recall vs B2 (19) | Precision lower bound vs B2 | Recall vs H (express) | Precision lower bound vs H (express) |
|---|---|---|---|---|---|---|
| regex baseline | 420 | 0 | 11/19 (57.9%) | 22/420 (5.2%) | 23/33 (69.7%) | 43/420 (10.2%) |
| qwen3:14b | 219 | 12 | 11/19 (57.9%) | 11/219 (5.0%) | 21/33 (63.6%) | 23/219 (10.5%) |
| gemma3:12b | 418 | 32 | 12/19 (63.2%) | 13/418 (3.1%) | 25/33 (75.8%) | 36/418 (8.6%) |
| llama3.1:8b | 286 | 33 | 11/19 (57.9%) | 10/286 (3.5%) | 23/33 (69.7%) | 23/286 (8.0%) |
| mistral-nemo:12b | 323 | 72 | 11/19 (57.9%) | 10/323 (3.1%) | 20/33 (60.6%) | 25/323 (7.7%) |

B2 edges matched only through fabricated quotes: regex baseline: none; qwen3:14b: dep_comet_general_disclaimers, dep_general2027_incorporates_jams; gemma3:12b: none; llama3.1:8b: dep_general2027_incorporates_jams; mistral-nemo:12b: dep_general2026_governed_by_california.
Parse errors (unparseable JSON, mostly output cut off at the 2,048-token limit): qwen3:14b 0; gemma3:12b 0; llama3.1:8b 18; mistral-nemo:12b 1.

Across the models (B2): union 13, intersection 10.
Union: dep_aup_incorporated_claim, dep_comet_general_disclaimers, dep_comet_incorporates_general, dep_comet_incorporates_privacy_notice, dep_comet_overrides_general_privacy, dep_general2026_governed_by_california, dep_general2026_incorporates_jams, dep_general2027_governed_by_california, dep_general2027_incorporates_aup, dep_general2027_incorporates_jams, dep_general2027_incorporates_refunds, dep_payment_abs_code, dep_ucta_overrides_california_choice
Intersection: dep_aup_incorporated_claim, dep_comet_general_disclaimers, dep_comet_incorporates_general, dep_comet_incorporates_privacy_notice, dep_comet_overrides_general_privacy, dep_general2026_governed_by_california, dep_general2027_governed_by_california, dep_general2027_incorporates_aup, dep_general2027_incorporates_jams, dep_general2027_incorporates_refunds

H: scored.
H by-law edges found as (source, target) pairs (no text-based method is expected to find them): regex baseline 0/23; qwen3:14b 0/23; gemma3:12b 0/23; llama3.1:8b 0/23; mistral-nemo:12b 0/23.
Agreement, express: 10 of 14 B2 edges also in H (33 H edges); kappa on type 0.552 over 10 pairs. By law: 4 pairs in both (B2 5, H 23).

Models: qwen3:14b bdbd181c33f2ed1b31c972991882db3cf4d192569092138a7d29e973cd9debe8; gemma3:12b b92b218582c521ba287f38f1d6057dcd3c6cbff036f13cac97b5d861f5e58ec3; llama3.1:8b 46e0c10c039e019119339687c3c1757cc81b9da49709a3b3924863ba87ca666e; mistral-nemo:12b e7e06d107c6c86ed0cf45445f1790720b5092149c4c95f4d965844e9afbfdc89
