# Outline: 2027 Edge AI Inference Benchmark Report

- **Narrative Pattern**: Technical Benchmark Review (Cover → Key KPI → Architecture Breakdown → Rollout)
- **Target Slides**: 4 slides (12-minute engineering review)

## Slide 01 — Cover: 2027 Edge AI Inference (`01_cover` / `cover-hero` / `anchor`)
- **Core Message**: 2.4x faster edge inference inside a 15W thermal envelope.
- **Visual**: 16:9 dark-tech silicon processor backdrop (`edge-chip`) with clean dark left safe zone for title & metadata.

## Slide 02 — Benchmark KPI: 18 ms p99 Latency (`02_benchmark` / `big-kpi` / `breathing`)
- **Core Message**: Fused INT4 + SRAM cuts p99 latency from 43 ms to 18 ms while holding 14.6W.
- **Continuity**: `18 ms` Morphs to `03_architecture` via `latency-metric`.

## Slide 03 — Architecture: Three-Stage Fusion Pipeline (`03_architecture` / `process-flow` / `dense`)
- **Core Message**: Three hardware/compiler co-design stages hold 18 ms deterministic latency.
- **Stages**: Group-wise INT4 Dequant (62% less DRAM traffic) → Unified 32 MB SRAM Cache → Thermal DVFS Scheduler (<15W).

## Slide 04 — Deployment Roadmap (`04_roadmap` / `closing-cta` / `anchor`)
- **Core Message**: Ready for Q1 SDK freeze, Q2 pilot validation, and Q3 volume rollout.
