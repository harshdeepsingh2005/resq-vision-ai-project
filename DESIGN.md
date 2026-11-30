---
name: ResQ-Vision AI
description: High-contrast, poppy dark-mode disaster intelligence workspace built on an Electric Signal visual system.
colors:
  electric-cyan: "#06B6D4"
  electric-cyan-bright: "#22D3EE"
  electric-cyan-tint: "#083344"
  vivid-coral: "#FF4D6D"
  vivid-coral-tint: "#3B0D19"
  acid-lime: "#84CC16"
  acid-lime-tint: "#1A2E05"
  solar-amber: "#F59E0B"
  solar-amber-tint: "#3B2604"
  electric-violet: "#8B5CF6"
  electric-violet-tint: "#2E1065"
  obsidian-ground: "#0B0F19"
  obsidian-surface: "#111827"
  obsidian-elevated: "#182234"
  obsidian-recessed: "#070A12"
  ink-primary: "#F8FAFC"
  ink-secondary: "#94A3B8"
  ink-muted: "#64748B"
  signal-border: "#1E293B"
  signal-border-strong: "#334155"
typography:
  display:
    fontFamily: "Space Grotesk, Inter, -apple-system, BlinkMacSystemFont, sans-serif"
    fontSize: "1.875rem"
    fontWeight: 700
    lineHeight: 1.15
    letterSpacing: "-0.025em"
  headline:
    fontFamily: "Space Grotesk, Inter, -apple-system, BlinkMacSystemFont, sans-serif"
    fontSize: "1.25rem"
    fontWeight: 600
    lineHeight: 1.3
    letterSpacing: "-0.015em"
  title:
    fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif"
    fontSize: "1rem"
    fontWeight: 600
    lineHeight: 1.4
    letterSpacing: "-0.01em"
  body:
    fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 400
    lineHeight: 1.55
    letterSpacing: "0em"
  label:
    fontFamily: "Inter, -apple-system, BlinkMacSystemFont, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 600
    lineHeight: 1.35
    letterSpacing: "0.02em"
  mono:
    fontFamily: "JetBrains Mono, ui-monospace, SFMono-Regular, monospace"
    fontSize: "0.75rem"
    fontWeight: 500
    lineHeight: 1.45
    letterSpacing: "0em"
rounded:
  none: "0px"
  sm: "4px"
  md: "8px"
  lg: "12px"
  full: "9999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "16px"
  lg: "24px"
  xl: "32px"
  2xl: "48px"
components:
  button-primary:
    backgroundColor: "{colors.electric-cyan}"
    textColor: "{colors.obsidian-ground}"
    typography: "{typography.label}"
    rounded: "{rounded.md}"
    padding: "10px 18px"
    height: "38px"
  button-primary-hover:
    backgroundColor: "{colors.electric-cyan-bright}"
  button-secondary:
    backgroundColor: "{colors.obsidian-elevated}"
    textColor: "{colors.ink-primary}"
    typography: "{typography.label}"
    rounded: "{rounded.md}"
    padding: "10px 18px"
    height: "38px"
  button-danger:
    backgroundColor: "{colors.vivid-coral}"
    textColor: "{colors.ink-primary}"
    typography: "{typography.label}"
    rounded: "{rounded.md}"
    padding: "10px 18px"
    height: "38px"
  card-panel:
    backgroundColor: "{colors.obsidian-surface}"
    textColor: "{colors.ink-primary}"
    rounded: "{rounded.lg}"
    padding: "20px"
  input-field:
    backgroundColor: "{colors.obsidian-recessed}"
    textColor: "{colors.ink-primary}"
    typography: "{typography.body}"
    rounded: "{rounded.md}"
    padding: "10px 14px"
    height: "38px"
  badge-provenance:
    backgroundColor: "{colors.electric-violet-tint}"
    textColor: "{colors.ink-primary}"
    typography: "{typography.mono}"
    rounded: "{rounded.full}"
    padding: "3px 10px"
  nav-item-active:
    backgroundColor: "{colors.electric-cyan-tint}"
    textColor: "{colors.electric-cyan-bright}"
    typography: "{typography.body}"
    rounded: "{rounded.md}"
    padding: "10px 14px"
---

# Design System: ResQ-Vision AI

## Overview

**Creative North Star: "Electric Signal"**

ResQ-Vision AI trades muted paper tones for a high-contrast, modern **Electric Signal** workspace: deep obsidian surfaces (`#0B0F19` / `#111827`) that make satellite imagery, flood-segmentation overlays, and telemetry pop with unmistakable clarity. Primary actions ignite in **Electric Cyan** (`#06B6D4`), verified human approvals lock in **Acid Lime** (`#84CC16`), model predictions glow in **Electric Violet** (`#8B5CF6`), and critical alerts or rejections cut through in **Vivid Coral** (`#FF4D6D`).

**Key Characteristics:**
- Deep obsidian canvas (`#0B0F19`) with layered slate surfaces (`#111827` and `#182234`) for zero-glare focus on imagery and maps.
- High-saturation poppy signal accents (`#06B6D4`, `#FF4D6D`, `#84CC16`, `#8B5CF6`, `#F59E0B`) strictly bound to interactive actions and epistemic states.
- Crisp `1px` slate borders (`#1E293B`) and modern `8px–12px` card radii.
- Bold `Space Grotesk` / `Inter` display and body hierarchy paired with `JetBrains Mono` (`tabular-nums`) telemetry.

## Colors

### Primary
- **Electric Cyan** (`#06B6D4`) & **Bright Cyan** (`#22D3EE`): Primary CTAs (`Run Flood Segmentation`, `Start AI Assessment`, `Approve Version`), active tabs, and focus rings.
- **Cyan Tint** (`#083344`): Active navigation pills and selected table row highlights.

### Secondary & Semantic Signals
- **Electric Violet** (`#8B5CF6`) / **Tint** (`#2E1065`): `model_predicted` CV outputs and AI-drafted claims.
- **Acid Lime** (`#84CC16`) / **Tint** (`#1A2E05`): `human_verified`, `confirmed`, `approved`, and `completed` states.
- **Solar Amber** (`#F59E0B`) / **Tint** (`#3B2604`): `needs_review`, `uncertain`, `unverified`, and advisory banners.
- **Vivid Coral** (`#FF4D6D`) / **Tint** (`#3B0D19`): `incorrect`, `rejected`, `failed`, and destructive actions.

### Neutral
- **Obsidian Ground** (`#0B0F19`): Main app background.
- **Obsidian Surface** (`#111827`): Primary cards, tables, and workspace panels.
- **Obsidian Elevated** (`#182234`): Secondary buttons, hover surfaces, and interactive controls.
- **Obsidian Recessed** (`#070A12`): Input wells, image viewports, and JSON trace drawers.
- **Ink Primary** (`#F8FAFC`), **Ink Secondary** (`#94A3B8`), **Ink Muted** (`#64748B`).

### Named Rules
**The Poppy Signal Rule.** High-saturation accents live on dark obsidian surfaces where they achieve maximum contrast; never flood large background panels with neon fills.

**The Epistemic Glow Rule.** Model predictions stay Electric Violet (`#8B5CF6`) until a human reviewer explicitly confirms them into Acid Lime (`#84CC16`).

## Typography

**Display Font:** `Space Grotesk, Inter, sans-serif`  
**Body Font:** `Inter, -apple-system, BlinkMacSystemFont, sans-serif`  
**Telemetry Mono Font:** `JetBrains Mono, ui-monospace, monospace`

### Hierarchy
- **Display** (`700`, `1.875rem` / `30px`, `1.15` line-height, `-0.025em`)
- **Headline** (`600`, `1.25rem` / `20px`, `1.3` line-height, `-0.015em`)
- **Title** (`600`, `1rem` / `16px`, `1.4` line-height)
- **Body** (`400`, `0.875rem` / `14px`, `1.55` line-height)
- **Label** (`600`, `0.75rem` / `12px`, `0.02em` tracking)
- **Mono** (`500`, `0.75rem` / `12px`, `tabular-nums`)

## Layout

- **Left Navigation Rail (`232px`):** Recessed obsidian rail (`#070A12`) with `1px solid #1E293B` right divider and Electric Cyan active pills.
- **Top Context Header (`60px`):** Sticky dark glass header (`rgba(17, 24, 39, 0.9)`) with the Solar Amber advisory notice and live offline runtime pill.
- **Split Workspaces:** `65% / 35%` canvas-to-inspector layout on desktop (`≥1280px`), stacking cleanly on tablet/mobile.

## Elevation & Depth

Depth is achieved by stepping from Obsidian Recessed (`#070A12`) → Obsidian Ground (`#0B0F19`) → Obsidian Surface (`#111827`) → Obsidian Elevated (`#182234`), rimmed with `1px solid #1E293B` borders and a subtle cyan focus ring (`0 0 0 2px #0B0F19, 0 0 0 4px #06B6D4`).

## Shapes

- **Cards & Panels:** `12px` radius with `1px solid #1E293B` border.
- **Buttons & Inputs:** `8px` radius.
- **Provenance & Status Pills:** `9999px` full-pill badges with tinted backgrounds and `1px` matching borders.

## Components

- **Buttons:** Primary Electric Cyan (`#06B6D4`) with dark obsidian ink (`#0B0F19`) for maximum contrast; Secondary Elevated Slate (`#182234`); Danger Vivid Coral (`#FF4D6D`).
- **CV Segmentation Overlay Viewer:** Dark recessed viewport (`#070A12`) with crisp Electric Cyan/Violet flood-mask overlay, opacity slider, and Acid Lime / Solar Amber / Vivid Coral review controls.
- **Agent Graph & Trace Inspector:** Collapsible node cards with colour-coded status dots, latency badges, and recessed JSON inspection wells.

## Do's and Don'ts

### Do:
- **Do** keep the `"Decision-Support Prototype — Advisory Only — Human Review Required"` banner visible in the header.
- **Do** pair every status colour with an explicit text label.
- **Do** keep dark obsidian ink (`#0B0F19`) on Electric Cyan (`#06B6D4`) and Acid Lime (`#84CC16`) buttons for ≥7:1 contrast.

### Don't:
- **Don't** turn `model_predicted` violet badges into `human_verified` lime before human review.
- **Don't** use white text on bright cyan or lime fills.
- **Don't** hide missing coordinates or untrained-model disclaimers.
