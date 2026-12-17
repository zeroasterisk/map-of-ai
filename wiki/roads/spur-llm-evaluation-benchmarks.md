---
type: Lineage Road
title: The MMLU, BIG-bench & ARC Prize Reasoning Evaluation Spur
description: Traces frontier reasoning benchmarks from Hendrycks et al.'s MMLU (Sep 2020) and Srivastava et al.'s 204-task
  BIG-bench (Jun 2022) to Chollet & Knoop's $1 M ARC Prize on ARC-AGI (Jun 2024), OpenAI's o1/o3 reasoning models evaluated
  on ARC-AGI (Dec 2024), and ARC-AGI-3 (Mar 2026).
road_id: spur-llm-evaluation-benchmarks
road_tier: spur
stop_count: 5
status: active
generated:
  by: map-of-ai-compiler/1.1
  at: '2026-12-17T18:00:00Z'
verified:
- by: human:zeroasterisk
  at: '2026-12-17T18:00:00Z'
sources:
- resource: https://arxiv.org/abs/2009.03300
  title: Hendrycks et al., MMLU, arXiv 2009.03300 [63]
- resource: https://arcprize.org/
  title: ARC Prize Foundation (arcprize.org), Jun 2024 [121]
- resource: https://arcprize.org/blog/arc-agi-3-launch
  title: ARC Prize, ARC-AGI-3 Launch, 25 Mar 2026
---

# The MMLU, BIG-bench & ARC Prize Reasoning Evaluation Spur

**Road ID**: `spur-llm-evaluation-benchmarks` · **Hierarchy Class**: `spur` · **Stops**: `5` · [Back to Roads Index](/roads/index.md)

## Historical & Architectural Rationale

Traces frontier reasoning benchmarks from Hendrycks et al.'s MMLU (Sep 2020) and Srivastava et al.'s 204-task BIG-bench (Jun 2022) to Chollet & Knoop's $1 M ARC Prize on ARC-AGI (Jun 2024), OpenAI's o1/o3 reasoning models evaluated on ARC-AGI (Dec 2024), and ARC-AGI-3 (Mar 2026).

## 3-Test Knowledge Graph Audit

- **Lawyer Test**: Academic and public evaluation benchmarks (`MMLU -> BIG-bench -> ARC Prize -> o1/o3 preview -> ARC-AGI-3`).
- **Reddit Test**: ARC Prize (June 2024), o1/o3 ARC-AGI evaluation (Dec 2024), and the interactive ARC-AGI-3 launch (Mar 2026) form the defining fluid-reasoning benchmark progression.
- **Individuals Involved Test**: Dan Hendrycks, Aarohi Srivastava, and François Chollet's evaluation benchmarks are linked in chronological sequence.

## Ordered Milestone Stops (West → East)

| # | Year | Milestone | Province | One-Line Summary |
|---|------|-----------|----------|------------------|
| 1 | `2020.68` | [MMLU](/milestones/mmlu-2020.md) | [The Scaling-Law Fault Line](/provinces/scaling-law-empiricists.md) | Hendrycks et al. (7 Sep 2020): 57 subjects, ~16 k questions; the yardstick to GPT-4 |
| 2 | `2022.44` | [BIG-bench](/milestones/big-bench-2022.md) | [The Scaling-Law Fault Line](/provinces/scaling-law-empiricists.md) | 204 tasks, ~450 authors (9 Jun 2022): evaluation becomes a discipline |
| 3 | `2024.44` | [ARC Prize Launched](/milestones/arc-prize-2024.md) | [Reasoning Ridge](/provinces/reasoning-test-time-compute.md) | François Chollet and Mike Knoop launch the $1M ARC Prize for novel fluid reasoning (Jun 2024) |
| 4 | `2024.93` | [o1 & o3 preview](/milestones/o1-2024.md) | [Reasoning Ridge](/provinces/reasoning-test-time-compute.md) | Full o1 ships (5 Dec 2024); o3 announced 20 Dec at 87.5 % on ARC-AGI |
| 5 | `2026.23` | [ARC-AGI-3](/milestones/arc-agi-3-2026.md) | [Reasoning Ridge](/provinces/reasoning-test-time-compute.md) | ARC Prize launches ARC-AGI-3 (25 Mar 2026), interactive reasoning benchmark for frontier agents |

## Directed Road Segments

- [MMLU](/milestones/mmlu-2020.md) (`2020.68`) → [BIG-bench](/milestones/big-bench-2022.md) (`2022.44`)
- [BIG-bench](/milestones/big-bench-2022.md) (`2022.44`) → [ARC Prize Launched](/milestones/arc-prize-2024.md) (`2024.44`)
- [ARC Prize Launched](/milestones/arc-prize-2024.md) (`2024.44`) → [o1 & o3 preview](/milestones/o1-2024.md) (`2024.93`)
- [o1 & o3 preview](/milestones/o1-2024.md) (`2024.93`) → [ARC-AGI-3](/milestones/arc-agi-3-2026.md) (`2026.23`)
