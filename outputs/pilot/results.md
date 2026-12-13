# Local-model discovery pilot: results

Window 6000 characters, overlap 600; temperature 0, seed 42; prompt `code/pilot_prompt.txt`.
Scores are agreement with agent-compiled reference sets, not recall against ground truth: B2 was compiled by the AI research assistant, the Claude-drafted set by a blind Claude agent, the gpt-oss set by gpt-oss:20b.

## All matches

| Method | Candidates | Fabricated quotes | Agreement with B2 | Precision lower bound, B2 | Agreement with Claude-drafted set | Precision lower bound, Claude-drafted set | Agreement with gpt-oss set | Precision lower bound, gpt-oss set |
|---|---|---|---|---|---|---|---|---|
| regex baseline | 420 | 0 | 11/19 (57.9%) | 22/420 (5.2%) | 23/33 (69.7%) | 43/420 (10.2%) | 29/51 (56.9%) | 51/420 (12.1%) |
| qwen3:14b | 219 | 12 | 11/19 (57.9%) | 11/219 (5.0%) | 21/33 (63.6%) | 23/219 (10.5%) | 24/51 (47.1%) | 24/219 (11.0%) |
| gemma3:12b | 418 | 32 | 12/19 (63.2%) | 13/418 (3.1%) | 25/33 (75.8%) | 36/418 (8.6%) | 33/51 (64.7%) | 43/418 (10.3%) |
| llama3.1:8b | 286 | 33 | 11/19 (57.9%) | 10/286 (3.5%) | 23/33 (69.7%) | 23/286 (8.0%) | 25/51 (49.0%) | 27/286 (9.4%) |
| mistral-nemo:12b | 323 | 72 | 11/19 (57.9%) | 10/323 (3.1%) | 20/33 (60.6%) | 25/323 (7.7%) | 24/51 (47.1%) | 27/323 (8.4%) |

## Matches through fabricated quotes removed

| Method | Candidates | Fabricated quotes | Agreement with B2 | Precision lower bound, B2 | Agreement with Claude-drafted set | Precision lower bound, Claude-drafted set | Agreement with gpt-oss set | Precision lower bound, gpt-oss set |
|---|---|---|---|---|---|---|---|---|
| regex baseline | 420 | 0 | 11/19 (57.9%) | 22/420 (5.2%) | 23/33 (69.7%) | 43/420 (10.2%) | 29/51 (56.9%) | 51/420 (12.1%) |
| qwen3:14b | 219 | 12 | 9/19 (47.4%) | 9/219 (4.1%) | 20/33 (60.6%) | 22/219 (10.0%) | 23/51 (45.1%) | 23/219 (10.5%) |
| gemma3:12b | 418 | 32 | 12/19 (63.2%) | 13/418 (3.1%) | 25/33 (75.8%) | 36/418 (8.6%) | 33/51 (64.7%) | 43/418 (10.3%) |
| llama3.1:8b | 286 | 33 | 10/19 (52.6%) | 9/286 (3.1%) | 22/33 (66.7%) | 22/286 (7.7%) | 24/51 (47.1%) | 26/286 (9.1%) |
| mistral-nemo:12b | 323 | 72 | 10/19 (52.6%) | 9/323 (2.8%) | 18/33 (54.5%) | 23/323 (7.1%) | 21/51 (41.2%) | 22/323 (6.8%) |

B2 edges matched only through fabricated quotes: regex baseline: none; qwen3:14b: dep_comet_general_disclaimers, dep_general2027_incorporates_jams; gemma3:12b: none; llama3.1:8b: dep_general2027_incorporates_jams; mistral-nemo:12b: dep_general2026_governed_by_california.
Parse errors (unparseable JSON, mostly output cut off at the 2,048-token limit): qwen3:14b 0; gemma3:12b 0; llama3.1:8b 18; mistral-nemo:12b 1.

Across the models (B2): union 13, intersection 10.

Across the models (Claude-drafted set): union 29, intersection 16.

Across the models (gpt-oss set): union 39, intersection 16.
Claude-drafted set, by-law edges found as (source, target) pairs: regex baseline 0/23; qwen3:14b 0/23; gemma3:12b 0/23; llama3.1:8b 0/23; mistral-nemo:12b 0/23.
B2 and the Claude-drafted set: 10 of 14 B2 edges not implied by law also in the set (33 edges); on edge type, raw agreement 0.7 and kappa 0.552 (n = 10). By law: 4 pairs in both (B2 5, set 23).
gpt-oss set, by-law edges found as (source, target) pairs: regex baseline 0/29; qwen3:14b 0/29; gemma3:12b 0/29; llama3.1:8b 0/29; mistral-nemo:12b 0/29.
B2 and the gpt-oss set: 10 of 14 B2 edges not implied by law also in the set (51 edges); on edge type, raw agreement 0.8 and kappa 0.683 (n = 10). By law: 4 pairs in both (B2 5, set 29).
Claude-drafted set and gpt-oss set: dependency_Y_N: raw 0.792, kappa 0.527 (n = 380); target_where_both_Y: raw 0.923, kappa 0.87 (n = 78); type_where_both_Y: raw 0.59, kappa 0.356 (n = 78); by_law_Y_N: raw 0.629, kappa 0.211 (n = 70). Y counts (Claude, gpt-oss): dependency [88, 147], by law [23, 29].

Models: qwen3:14b bdbd181c33f2ed1b31c972991882db3cf4d192569092138a7d29e973cd9debe8; gemma3:12b b92b218582c521ba287f38f1d6057dcd3c6cbff036f13cac97b5d861f5e58ec3; llama3.1:8b 46e0c10c039e019119339687c3c1757cc81b9da49709a3b3924863ba87ca666e; mistral-nemo:12b e7e06d107c6c86ed0cf45445f1790720b5092149c4c95f4d965844e9afbfdc89
