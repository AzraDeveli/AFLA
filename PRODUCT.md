# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

- **Primary:** operators and owners of dried-fig processing plants who run the pre-sorting line. Today their workers hand-pick figs under UV lamps in dark rooms; AFLA replaces that step.
- **Evaluators:** the T3 Gemstone Challenge · Edge AI jury, who read the team introduction file (`tanıtım/`) and run the submitted repository on their own T3 Gemstone O1 board.

## Product Purpose

AFLA is a low-cost, open-source unit that pre-sorts dried figs suspected of aflatoxin contamination. Each fig is imaged under dark, white and 365 nm UV-A light inside a closed cabin; a model on the board decides clean or suspect and a tilting tray drops it into the matching bin. Success means catching fluorescent (BGY) figs without exposing workers to UV, with a photo record of every fig.

## Positioning

Three-light imaging that removes ambient light physically (UV − dark, in linear light) combined with a two-class detector (`fig`, `fluorescence`) that runs entirely on the board, offline. Workers are taken out of UV exposure.

## Operating Context

- Runs inside a closed, light-tight cabin; no internet at runtime.
- Operator watches an offline web panel (`app/assets/index.html`, port 7000) from a phone or PC: live frames, state strip, batch counters, per-fig records, CSV export.
- Competition context: submission is a fork of `t3gemstone/challenge-01`, evaluated offline on the jury's board; 30–90 s uncut live demo video; official language Turkish.

## Capabilities and Constraints

- Target platform: **T3 Gemstone O1** (TI AM67A: 4× Cortex-A53 Linux, 2× Cortex-R5F real-time, 2× C7x DSP + MMA, 4 TOPS). Existing code was written for Arduino UNO Q and has not been ported yet.
- Real-time side drives belt, LED strobe, tray servo, lid switch and e-stop; UV pulse ≤ 300 ms; if Linux stops answering the fig goes to the suspect bin.
- Primary metric: recall on suspect figs; secondary: false-reject rate, `fluorescence` mAP@0.5, latency/FPS.
- Open: real dataset (target ≥ 1000 dark/white/UV triplets), trained model, R5F firmware port.

## Brand Commitments

- Name AFLA; logo and palette in `docs/brand/` (ink `#1d1b17`, paper `#f3efe6`, fig `#6b4423`, BGY `#b8f02a`/`#d8ff5c`, UV-A `#6c3bd1`); Inter Display / Inter, mono labels.
- Always keep the disclaimer: AFLA does not replace laboratory analysis; it automates manual UV pre-sorting.
- In team/competition material, never say the system runs on Arduino UNO Q. Frame the current state as: simulations have been done; the system will be transferred to the real world on T3 Gemstone O1.

## Evidence on Hand

- Gazebo simulation screenshots and capture-phase figure: `docs/images/`.
- Operator panel screenshot from simulation: `docs/images/panel.png`.
- Team photos and CVs: `tanıtım/`.
- **Do not publish simulation metrics** (recall, false reject, latency, cycle time): the simulation is at an early stage. No real-fig data or on-board measurements exist yet; do not fabricate them.

## Product Principles

1. Honesty over impressiveness: plans are labelled as plans, no unmeasured numbers.
2. Safety lives in the real-time core, not in Linux.
3. Everything runs on the board, offline and reproducibly.
4. The cost of a missed contaminated fig outweighs a wrongly rejected clean one.
