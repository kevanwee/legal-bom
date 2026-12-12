| Component | Layer | Kind | Status | Version | SHA-256 (text) | Depends on (edge class) | Annotation (not a dependency) | Advisories |
|---|---|---|---|---|---|---|---|---|
| Comet Terms of Service ("Browser Terms") | agent | contract_terms | captured | Last updated July 8, 2025 | `c188e3cbf9ec` | perplexity_comet_privacy_notice (express), merchant_terms_of_sale_standin (express), mas_eupg (by_law), perplexity_general_terms_2027_01_01 (express, by_law) | - | adv_floating_incorporation (exploitable); adv_amazon_tool_not_person (in_triage); adv_shopify_agent_notice (in_triage) |
| Perplexity Terms of Service (General Terms), version of 23 Jan 2026 | agent | contract_terms | captured | Last updated January 23, 2026 | `7b99816b1cbd` | jams_rules (express), california_law (express) | - | adv_floating_incorporation (exploitable); adv_ucta_choice_of_law (in_triage); adv_arbitration_not_exclusion (not_affected); adv_cpfta_unconscionable_terms (in_triage); adv_aup_incorporation_2026 (in_triage) |
| Perplexity Terms of Service (General Terms), version effective 1 Jan 2027 | agent | contract_terms | captured | Effective: January 1, 2027 | `1aec20b12b83` | perplexity_aup_2027_01_01 (express), perplexity_refunds_policy (express), jams_rules (express), california_law (express), sg_ucta_1977 (by_law) | - | adv_floating_incorporation (exploitable); adv_agentic_exclusions_2027 (not_affected) |
| Perplexity Acceptable Use Policy (effective 1 Jan 2027) | agent | policy | captured | Effective: January 1, 2027 | `bf83538e2b4c` | perplexity_general_terms_2027_01_01 (express) | - | - |
| Perplexity Acceptable Use Policy (version currently in force) | agent | policy | referenced | unverified | - | - | - | adv_aup_incorporation_2026 (in_triage) |
| Perplexity Refunds Policy | agent | policy | referenced | unknown | - | - | - | - |
| Comet Privacy Notice | agent | policy | referenced | unknown | - | - | - | - |
| JAMS Comprehensive Arbitration Rules & Procedures (and Streamlined Rules, as applicable) | agent | arbitral_rules | referenced | then in effect | - | - | - | - |
| Law of the State of California (governing law) | law | foreign_law | referenced | as in force from time to time | - | - | - | adv_ucta_choice_of_law (in_triage) |
| Merchant storefront terms of service and refund policy (STAND-IN) | merchant | contract_terms | stand_in | n/a (stand-in) | - | sg_soga_1979 (by_law, conditional), sg_eta_2010 (by_law, conditional), sg_cpfta_2003 (by_law, conditional) | - | adv_cpfta_unconscionable_terms (in_triage); adv_eta_input_error_natural_person (in_triage); adv_quoine_deterministic_only (in_triage); adv_chwee_kin_keong_mistake (in_triage); adv_soga_non_excludable (exploitable) |
| Shopify Terms of Service (merchant-facing) | merchant | contract_terms | captured | Last updated on: October 20, 2026 | `833957b0236c` | - | subject_to -> merchant_terms_of_sale_standin | - |
| Shopify storefront agent instructions (robots.txt / agents.md) | merchant | notice | captured | retrieved 10 Dec 2026 | `f43c542648ed` | - | - | adv_shopify_agent_notice (in_triage) |
| Electronic Transactions Act 2010 | law | statute | captured | 2020 RevEd; consolidation in force from 1 Feb 2023 | `730512538dad` | - | - | adv_eta_no_attribution (exploitable); adv_eta_input_error_natural_person (in_triage); adv_quoine_deterministic_only (in_triage) |
| Unfair Contract Terms Act 1977 | law | statute | captured | 2020 RevEd; in operation 31 Dec 2021 | `529c04659097` | california_law (by_law) | - | - |
| Consumer Protection (Fair Trading) Act 2003 | law | statute | captured | 2020 RevEd; s 4 as at 31 Dec 2021 | `f7ff8923fb5c` | - | - | - |
| Sale of Goods Act 1979 | law | statute | captured | 2020 RevEd; version of 1 Apr 2022 | `6d87e2de7688` | - | - | adv_soga_non_excludable (exploitable) |
| MAS E-Payments User Protection Guidelines | law | regulatory_guidance | captured | with effect from 16 Dec 2024 | `c3c37a8ae684` | abs_credit_card_code (express) | - | adv_mas_eupg_cards (not_affected); adv_mas_eupg_authorised (in_triage) |
| ABS Code of Practice for Banks – Credit Cards | law | industry_code | referenced | unknown | - | - | - | adv_mas_eupg_authorised (in_triage) |

19 dependencies and 1 annotation(s). "conditional": the source is a stand-in, so the edge has no evidencing words of its own.
