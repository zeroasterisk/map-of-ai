---
type: Lineage Road
title: The Google Gemma & Decision Gemma Open-Weights Road
description: Pure Google open-weights lineage branching from Gemini 1.0 (Dec 2023) through Gemma 1 (Feb 2024), Gemma 2 (Jun
  2024), Gemma 3 (Mar 2025), Gemma 4 (Apr 2026), to dgem / Decision Gemma (2026).
road_id: branch-google-gemma
road_tier: branch
stop_count: 6
status: active
generated:
  by: map-of-ai-compiler/1.1
  at: '2026-12-17T18:00:00Z'
verified:
- by: human:zeroasterisk
  at: '2026-12-17T18:00:00Z'
sources:
- resource: https://blog.google/technology/ai/google-gemini-ai/
  title: Google blog, Introducing Gemini, 6 Dec 2023 [5]
- resource: https://arxiv.org/abs/2312.11805
  title: Gemini Team, arXiv 2312.11805 [44]
- resource: https://blog.google/technology/developers/gemma-3/
  title: Google Developers Blog, Introducing Gemma 3, 12 Mar 2025 [63]
- resource: https://github.com/GoogleCloudPlatform/dgem
  title: 'GoogleCloudPlatform/dgem: Decision Gemma (GitHub) [116]'
---

# The Google Gemma & Decision Gemma Open-Weights Road

**Road ID**: `branch-google-gemma` · **Hierarchy Class**: `branch` · **Stops**: `6` · [Back to Roads Index](/roads/index.md)

## Historical & Architectural Rationale

Pure Google open-weights lineage branching from Gemini 1.0 (Dec 2023) through Gemma 1 (Feb 2024), Gemma 2 (Jun 2024), Gemma 3 (Mar 2025), Gemma 4 (Apr 2026), to dgem / Decision Gemma (2026).

## 3-Test Knowledge Graph Audit

- **Lawyer Test**: 100% Google open-weights family; never chains through Meta Llama, Mistral, or DeepSeek.
- **Reddit Test**: Gives Google's open-weights Gemma family (`Gemma 1 -> Gemma 2 -> Gemma 3 -> Gemma 4 -> dgem`) its own clean horizontal branch from Gemini 1.0.
- **Individuals Involved Test**: Reflects the Google DeepMind Gemma team's explicit statement that Gemma models are built from the same research and technology as Gemini.

## Ordered Milestone Stops (West → East)

| # | Year | Milestone | Province | One-Line Summary |
|---|------|-----------|----------|------------------|
| 1 | `2023.93` | [Gemini 1.0](/milestones/gemini-2023.md) | [The Closed Frontier](/provinces/closed-frontier-labs.md) | Google announces natively multimodal Gemini 1.0 Ultra, Pro, and Nano (6 Dec 2023) |
| 2 | `2024.14` | [Google Gemma](/milestones/gemma-2024.md) | [The Open-Weights Commons](/provinces/open-weights-movement.md) | Google launches Gemma 2B and 7B open-weights models (21 Feb 2024) from Gemini tech |
| 3 | `2024.49` | [Gemma 2](/milestones/gemma2-2024.md) | [The Open-Weights Commons](/provinces/open-weights-movement.md) | Google releases Gemma 2 9B and 27B (27 Jun 2024) with logit distillation |
| 4 | `2025.19` | [Gemma 3](/milestones/gemma3-2025.md) | [The Open-Weights Commons](/provinces/open-weights-movement.md) | Google launches Gemma 3 (12 Mar 2025): single-GPU multimodal open models in 1B–27B sizes |
| 5 | `2026.25` | [Gemma 4](/milestones/gemma4-2026.md) | [The Open-Weights Commons](/provinces/open-weights-movement.md) | Gemma 4 under Apache 2.0 (2 Apr 2026) leads byte-for-byte open model benchmarks |
| 6 | `2026.31` | [dgem (Decision Gemma)](/milestones/dgem-2026.md) | [The Open-Weights Commons](/provinces/open-weights-movement.md) | Google Cloud open-sources dgem: calibrated Gemma model for structured micro-decisions |

## Directed Road Segments

- [Gemini 1.0](/milestones/gemini-2023.md) (`2023.93`) → [Google Gemma](/milestones/gemma-2024.md) (`2024.14`)
- [Google Gemma](/milestones/gemma-2024.md) (`2024.14`) → [Gemma 2](/milestones/gemma2-2024.md) (`2024.49`)
- [Gemma 2](/milestones/gemma2-2024.md) (`2024.49`) → [Gemma 3](/milestones/gemma3-2025.md) (`2025.19`)
- [Gemma 3](/milestones/gemma3-2025.md) (`2025.19`) → [Gemma 4](/milestones/gemma4-2026.md) (`2026.25`)
- [Gemma 4](/milestones/gemma4-2026.md) (`2026.25`) → [dgem (Decision Gemma)](/milestones/dgem-2026.md) (`2026.31`)
