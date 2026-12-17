---
type: Lineage Road
title: The Moonshot AI Kimi Open-Weight MoE Spur
description: Traces Moonshot AI's large-scale open-weight Kimi mixture-of-experts line from Kimi K2 (Jul 2025, 1T parameters)
  to Kimi K3.1 Pro (Oct 2026, 2.8T multimodal parameters).
road_id: spur-moonshot-kimi
road_tier: spur
stop_count: 2
status: active
generated:
  by: map-of-ai-compiler/1.1
  at: '2026-12-17T18:00:00Z'
verified:
- by: human:zeroasterisk
  at: '2026-12-17T18:00:00Z'
sources:
- resource: https://arxiv.org/abs/2507.20534
  title: 'Kimi Team, Kimi K2: Open Agentic Intelligence, arXiv 2507.20534 [109]'
- resource: https://en.wikipedia.org/wiki/Kimi_%28chatbot%29
  title: 'Wikipedia: Kimi (chatbot) [64]'
- resource: https://huggingface.co/moonshotai/Kimi-K3.1-Pro
  title: 'Hugging Face: moonshotai/Kimi-K3.1-Pro'
---

# The Moonshot AI Kimi Open-Weight MoE Spur

**Road ID**: `spur-moonshot-kimi` · **Hierarchy Class**: `spur` · **Stops**: `2` · [Back to Roads Index](/roads/index.md)

## Historical & Architectural Rationale

Traces Moonshot AI's large-scale open-weight Kimi mixture-of-experts line from Kimi K2 (Jul 2025, 1T parameters) to Kimi K3.1 Pro (Oct 2026, 2.8T multimodal parameters).

## 3-Test Knowledge Graph Audit

- **Lawyer Test**: 100% single-organization Moonshot AI lineage; separated from `branch-deepseek-moe` so DeepSeek and Moonshot AI models are never conflated.
- **Reddit Test**: Cleanly pairs Moonshot's `kimi-k2-2025 -> kimi-k31-pro-2026` inside `open-weights-movement` without implying derivation from DeepSeek-R1.
- **Individuals Involved Test**: Moonshot AI's Kimi research team is credited independently along its own model releases.

## Ordered Milestone Stops (West → East)

| # | Year | Milestone | Province | One-Line Summary |
|---|------|-----------|----------|------------------|
| 1 | `2025.55` | [Kimi K2](/milestones/kimi-k2-2025.md) | [The Open-Weights Commons](/provinces/open-weights-movement.md) | Moonshot's 1 T-parameter open MoE (Jul 2025): trillion-parameter open weights |
| 2 | `2026.81` | [Kimi K3.1 Pro](/milestones/kimi-k31-pro-2026.md) | [The Open-Weights Commons](/provinces/open-weights-movement.md) | Moonshot releases Kimi K3.1 Pro (23 Oct 2026): 2.8T-parameter multimodal open-weight model |

## Directed Road Segments

- [Kimi K2](/milestones/kimi-k2-2025.md) (`2025.55`) → [Kimi K3.1 Pro](/milestones/kimi-k31-pro-2026.md) (`2026.81`)
