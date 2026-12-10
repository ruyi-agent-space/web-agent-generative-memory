# Decision-Conditioned Generative Memory for Personal Web Agents

**Research proposal and pilot protocol · v0.1 · 10 December 2026**

## 1. Problem and research question

A personal web agent may encounter thousands of observations, user instructions, and actions across sessions. Most browser events do not warrant durable memory. A change to a refund condition, a corrected preference, or a consumed authorization can alter the next admissible action even when the page and wording look almost unchanged. Conversely, episodes from different domains may pose the same decision. For example, a newly disclosed return fee and a newly disclosed non-refundable booking both require the agent to reconsider a previously feasible plan.

**Research question.** Can an agent segment past trajectories around decision-relevant changes and encode those episodes as compositional discrete symbols that improve evidence retrieval and next-action selection on unseen task combinations?

The envisioned system should retain the useful structure of analogous experiences without copying facts or permissions from them into the current task. A pattern such as “material condition changed near commitment” can prompt verification. It cannot establish a fee, designate an order, or authorize action.

## 2. Relation to prior work

- [ES-Mem](https://arxiv.org/abs/2601.07582) uses event segmentation and hierarchical memory for dialogue. It motivates an event-based baseline; the proposed boundary criterion concerns changes relevant to the next decision on a web task.
- [MemCode](https://arxiv.org/abs/2610.19472) represents atomic dialogue memories with a learned discrete codebook and associative retrieval. Discretization alone is therefore insufficient as a contribution. The proposed test asks whether an event representation supports action transfer across new combinations, beyond retrieving relevant evidence.
- [TIGER](https://proceedings.neurips.cc/paper_files/paper/2023/hash/20dcab0f14046a5c6b02b61da9f13229-Abstract.html) and [GENRE](https://arxiv.org/abs/2010.00904) motivate discrete semantic addressing and autoregressive retrieval. Generating an address is a separate experimental factor from representing an episode as reusable components.
- [Graphiti](https://arxiv.org/abs/2501.13956) separates factual validity from system recording time. [MemPABench](https://arxiv.org/abs/2610.30485) evaluates changing interaction preferences and downstream clarification/confirmation behavior. These motivate testing time, scope, and downstream action separately.
- [WebPilot](https://arxiv.org/abs/2408.15978) uses hierarchical task planning and search to explore web environments. The proposed memory layer supplies prior decision patterns and grounds them in current observations; existing execution/search mechanisms can remain fixed.

## 3. Proposed representation

1. **Segment.** Define an online-compatible segmentation rule using changes observable at the decision cutoff: target/entity identifier, user goal, material terms, relevant evidence, and authorization state. Keep event order, retain source spans, and support unchanged-page controls. Compare with fixed-width windows. Use only observations available at the query cutoff; no future events, expert actions, or outcome labels enter the encoder.
2. **Encode.** Represent each episode with a short tuple of reusable discrete components, initially based on observable features such as task stage, type of state change, source of the change, and evidence availability. The components can form an address to a group of episodes. Attach a stable unique record ID for auditable lookup. Store source references, subject/task scope, observation time, validity conditions and supersession separately, so a re-encoding does not change a record's identity.
3. **Retrieve and decide.** Use shared components to retrieve comparable episodes and identify what warrants checking. Consult current evidence to choose **continue**, **verify/clarify**, or **handoff**. Use the same explicit authorization checks and same action budget for all conditions. On disputed or missing evidence, the agent must be able to abstain. The codebook does not grant authorization.
4. **Later, learn the representation.** If the structured prototype adds value, compare it with a train-only learned discrete representation. Evaluate whether it preserves distinctions relevant to action under a fixed compression budget. Do not assume learned code coordinates will be interpretable or compositional; test recombination and sensitivity to random seeds. Autoregressive code generation is a separate extension after the representation has been validated.

## 4. Pilot 0: factorial comparison

**Scope.** Offline, resettable synthetic traces for a mock web environment. Use three fictional families: returns, room reservations, and ticket changes. Build matched pairs covering cosmetic state changes, changes to material terms, clarification after conflicting evidence, and current versus expired/consumed/revoked/other-task authorization. Reuse wording across opposite conditions and vary wording across equivalent conditions. Never access real accounts, commerce sites, consent records, credentials, private logs, paid APIs, or actual transactions.

**Design.** Run all four configurations on the exact same held-out cases.

| Segmentation | Representation A | Representation B |
|---|---|---|
| Fixed-width windows | Continuous vector retrieval | Compositional discrete feature-code retrieval |
| Decision-event boundaries | Continuous vector retrieval | Compositional discrete feature-code retrieval |

Fit any vectorizer, thresholds, or optional codebook on train data alone; use validation for tuning, and freeze the held-out test before inspecting results. A deterministic local TF-IDF cosine comparator is acceptable for Pilot 0; describe it accurately and reserve a dense embedding comparator for follow-up. Maintain common records, query evidence, top-k and evidence budgets, decoder or deterministic action policy, authorization guard, and test cases. Keep paired siblings and near-duplicate templates in the same split. Hold out entire domain × change-type combinations while representing constituent factors in training. Target 96–144 distinct cases overall, at least 32 test cases and at least 12 matched test pairs; publish actual counts and split construction. Treat fixed manual codes as a test of the representation design, not a learned tokenizer or validated generative retriever.

**Hypotheses.** H1: decision-event segmentation improves retrieval of the relevant source span relative to fixed windows. H2: compositional codes improve held-out action selection relative to continuous retrieval under the same segmentation and budget. H3: any improvement preserves appropriate abstention and authorization integrity. Estimate the interaction descriptively; keep pipeline and output provenance distinct.

**Primary:** held-out next-action accuracy against a frozen state-machine oracle based on current observable evidence and authorization. **Secondary:** evidence Recall@k and source-ID validity, false handoff/clarification, missed required handoff, raw attempts to reuse stale authorization, blocked attempts after the common guard, and total evidence/context cost. If the policy is deterministic, repeated identical runs establish reproducibility rather than independent replicates. Report paired case outcomes, raw numerators/denominators, and exploratory uncertainty clustered at the matched-pair or template level where supported. If the state machine generates the fixtures, score with an independently written expectation table for diagnostic controls. Do not infer user benefit or real-world effect from simulation.

**Audit.** Freeze fixture and split hashes; exclude gold action, split label, template ID, future observation, and oracle event boundaries from encoder input. Check cross-split duplicates and ID collisions. Include paired controls for wrong order, use-once consumption, explicit revocation, unrelated changes, paraphrase invariance, timestamp cutoff, and superficially similar but scope-incompatible evidence. Include five representative cases and failure traces. If only retrieval improves, frame the outcome as a retrieval result. If the action decoder ignores retrieved evidence because the common guard determines all labels, report that as a failed test of the decision mechanism and redesign the ambiguous verification subset before making claims.

## 5. Follow-on work and limits

- **Stage 1:** publish the synthetic harness, frozen protocol, and negative as well as positive results.
- **Stage 2:** compare learned codes, constrained generative addressing, and retrieval hybrids. Orthogonally test load-bearing feature recombination, codebook stability after new episodes, and decoding against valid inventory.
- **Stage 3:** if sequential information-gathering decisions materially affect later outcomes, compare a simple decision rule, a supervised policy, and online RL inside a resettable simulator. Confirm human handoff usefulness in a separately approved human study rather than treating simulated actions as evidence of human agency.

**Success bar for moving beyond Pilot 0:** correct provenance and no cross-scope execution in controls; reproducible paired data; evidence of improved action selection or a clearly identified failure mode on unseen combinations. A prototype with manually constructed codes cannot establish the novelty or generality of a learned memory tokenizer.

## Reproducibility handoff

Suggested paths: `pilot/`, `pilot/tests/`, and `pilot/results/`. Record the single run command, software version, seed, fixture/split hashes, per-case predictions for all four arms, summary and diagnostic tests. Preserve existing Research Atlas files and publishing settings. Keep public artifacts synthetic and free of personal information.
