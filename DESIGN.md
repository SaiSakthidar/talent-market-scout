---
name: Talent Market Scout
description: A talent market brief issued like a weather-service forecast bulletin, with counted observations, a three-level outlook warning band and stated uncertainty, in a light day desk and a dark night desk.
colors:
  navy: "#0e2740"
  navy-2: "#173a5c"
  navy-3: "#264d73"
  fog: "#e9eff3"
  fog-2: "#f3f6f8"
  paper: "#ffffff"
  rule: "#cfd9e0"
  rule-2: "#dde5eb"
  control-border: "#9db0c0"
  ink: "#0e2740"
  ink-2: "#455c72"
  ink-3: "#566d82"
  observation-blue: "#1f6fb2"
  observation-blue-deep: "#175a93"
  blue-tint: "#e4eef7"
  level-1-favourable: "#1a7a6a"
  level-1-tint: "#e1f1ee"
  level-2-competitive: "#e1761c"
  level-2-tint: "#fbeadb"
  level-3-hard-to-fill: "#b8322a"
  level-3-tint: "#f7e3e1"
  night-navy: "#081827"
  night-fog: "#0b1622"
  night-fog-2: "#101f2f"
  night-paper: "#112336"
  night-rule: "#26415a"
  night-rule-2: "#1b3248"
  night-ink: "#e7eef5"
  night-ink-2: "#b0c3d4"
  night-ink-3: "#94a9bc"
  night-blue: "#6cb2ef"
  night-blue-deep: "#8ec6f6"
  night-blue-tint: "#163350"
  night-action: "#2a78bf"
  night-action-hover: "#3787d1"
  night-strong: "#d7e5f1"
  night-bar: "#6fb0e6"
  night-control: "#4a6883"
  night-ok: "#4fc7ab"
  night-err: "#ff948b"
  night-est-fg: "#f5b97d"
  night-level-1-tint: "#10302b"
  night-level-2-tint: "#3b260f"
  night-level-3-tint: "#3d1c1a"
typography:
  title-lg:
    fontFamily: "Hanken Grotesk, Segoe UI, system-ui, sans-serif"
    fontSize: "34px"
    fontWeight: 700
    lineHeight: 1.12
    letterSpacing: "-0.015em"
  headline:
    fontFamily: "Hanken Grotesk, Segoe UI, system-ui, sans-serif"
    fontSize: "27px"
    fontWeight: 700
    lineHeight: 1.18
    letterSpacing: "-0.012em"
  title:
    fontFamily: "Hanken Grotesk, Segoe UI, system-ui, sans-serif"
    fontSize: "19px"
    fontWeight: 700
    lineHeight: 1.5
    letterSpacing: "-0.005em"
  body:
    fontFamily: "Hanken Grotesk, Segoe UI, system-ui, sans-serif"
    fontSize: "15px"
    fontWeight: 400
    lineHeight: 1.5
  figure:
    fontFamily: "Spline Sans Mono, ui-monospace, SFMono-Regular, Menlo, monospace"
    fontSize: "14px"
    fontWeight: 500
    lineHeight: 1.5
  label:
    fontFamily: "Spline Sans Mono, ui-monospace, SFMono-Regular, Menlo, monospace"
    fontSize: "12.5px"
    fontWeight: 500
    lineHeight: 1.5
    letterSpacing: "0.04em"
rounded:
  control: "5px"
  surface: "6px"
  chip: "4px"
  bar: "1px"
spacing:
  xs: "6px"
  sm: "12px"
  md: "20px"
  lg: "28px"
  sheet: "44px"
components:
  button-primary:
    backgroundColor: "{colors.observation-blue}"
    textColor: "{colors.paper}"
    rounded: "{rounded.control}"
    padding: "0 20px"
    height: "42px"
  button-primary-hover:
    backgroundColor: "{colors.observation-blue-deep}"
  button-secondary:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    padding: "0 20px"
    height: "42px"
  button-secondary-hover:
    backgroundColor: "{colors.fog-2}"
  button-ghost:
    backgroundColor: "transparent"
    textColor: "{colors.observation-blue-deep}"
    rounded: "{rounded.control}"
    padding: "0 10px"
    height: "42px"
  input:
    backgroundColor: "{colors.paper}"
    textColor: "{colors.ink}"
    rounded: "{rounded.control}"
    padding: "0 12px"
    height: "42px"
  surface:
    backgroundColor: "{colors.paper}"
    rounded: "{rounded.surface}"
    padding: "26px 28px 28px"
  chip:
    backgroundColor: "{colors.fog}"
    textColor: "{colors.ink}"
    rounded: "{rounded.chip}"
    padding: "5px 10px"
  topbar:
    backgroundColor: "{colors.navy}"
    textColor: "{colors.paper}"
    height: "56px"
  warning-band-head-favourable:
    backgroundColor: "{colors.level-1-favourable}"
    textColor: "{colors.paper}"
    padding: "11px 16px"
  warning-band-head-competitive:
    backgroundColor: "{colors.level-2-competitive}"
    textColor: "{colors.navy}"
    padding: "11px 16px"
  warning-band-head-hard-to-fill:
    backgroundColor: "{colors.level-3-hard-to-fill}"
    textColor: "{colors.paper}"
    padding: "11px 16px"
  basis-estimate:
    backgroundColor: "{colors.level-2-tint}"
    textColor: "#8a4a0a"
    rounded: "{rounded.chip}"
    padding: "5px 10px"
---

# Design System: Talent Market Scout

## Overview

**Creative North Star: "The Forecast Desk"**

The market brief is issued like a weather-service bulletin. Observations are counted, the outlook is issued at a named warning level, and uncertainty is stated beside the figure it qualifies. The shell is a marine-navy bar over a fog-blue ground, and every working surface is a white instrument card with a hairline blue-grey rule. The system is plain, dense and quiet: nothing decorates, and colour is reserved for action (blue) and warning level (teal, amber, red). On screen the same system has a second theme, the night desk, with the same structure and roles on a darker palette (see Colors).

Figures are the voice. Every number and micro-label is set in Spline Sans Mono, tabular and right-aligned, so columns read like a gauge log. Prose, and every plain-language chip or value (plan titles, lead skills, suggested title), is Hanken Grotesk; mono is reserved for figures, dates and micro-labels. Fine isobar contour lines appear on the brief masthead in white, and as a low-contrast field (`iso-field`, 10 to 18% strokes in `--iso`: navy on light, white on dark) behind the intake, clarify, plan and run stages and the intake aside. That makes the document recognisable as a bulletin without turning the app into a themed toy.

The system refuses the generic dark SaaS KPI dashboard and the cream editorial report; the night desk is the same bulletin at night, not a neon dashboard. It must also survive print: the brief is a client PDF, always light, and the print layout is exactly two A4 pages.

The on-screen brief speaks in plain language. The UI never shows job-board call counts, page caps, model probabilities, scores or query internals; those technical details live only in the Markdown and JSON downloads (run notes).

**Key Characteristics:**
- Navy top bar, mono micro-labels, bar-count warning band: recognisable with the content removed.
- Two themes, light and dark, switched by `data-theme` on `<html>`; print is always light. Flat surfaces separated by 1px rules, no shadows at rest.
- Mono tabular figures, right-aligned, always beside their n.
- Estimates are visibly labelled, never styled like measured values.
- Colour never carries state alone: the warning level is word plus bar count plus colour.

## Colors

A restrained marine palette: one navy family, one action blue, three warning levels. Neutrals are tinted toward the navy hue.

### Primary
- **Marine Navy** (#0e2740): the top bar, brief masthead, selected segmented options, body ink, and the filled state of the confidence meter.
- **Observation Blue** (#1f6fb2): the action colour. Primary buttons, focus ring, completed cycle steps, checked radios, the salary-band span. Hover deepens to **Observation Blue Deep** (#175a93), also the link and ghost-button text colour. **Blue Tint** (#e4eef7) is the selected-option and ghost-hover wash.

### Secondary: the outlook warning levels
- **Favourable Teal** (#1a7a6a, tint #e1f1ee): outlook level 1; also success ("ok") ticks.
- **Competitive Amber** (#e1761c, tint #fbeadb): outlook level 2; also "ask" log ticks, warn notices and the estimate basis tag.
- **Hard-to-Fill Red** (#b8322a, tint #f7e3e1): outlook level 3; also errors and the chip-remove hover.

### Neutral
- **Fog** (#e9eff3): page ground and chip fill. **Fog 2** (#f3f6f8): hover wash and empty/context panels.
- **Paper** (#ffffff): every card, rail, aside and the brief sheet.
- **Rule** (#cfd9e0) and **Rule 2** (#dde5eb): card borders and inner dividers. **Control Border** (#9db0c0): the stronger stroke for inputs, selects, secondary buttons and radio options.
- **Ink** (#0e2740, same as navy), **Ink 2** (#455c72, secondary text), **Ink 3** (#566d82, hints and labels). **Navy 2/3** (#173a5c, #264d73): hover border and data bars.

### Dark theme: the night desk
Defined in `app/globals.css` as `@media screen { :root[data-theme="dark"] { ... } }` with `color-scheme: dark`. Because it sits inside `@media screen`, print never sees it and the PDF stays light. Every component reads semantic role tokens, so the theme swaps values, not rules. Contrast was audited for every text element at every stage in both themes (all pass WCAG AA 4.5:1, 3:1 large).

- **Ground layering:** the navy shell (#081827) is darker than the fog ground (#0b1622); paper surfaces (#112336) are lighter than the ground; Fog 2 (#101f2f) is the hover and context wash. Rules are #26415a and #1b3248. The sheet gets a 1px ring in the rule colour (`box-shadow: 0 0 0 1px`) since a dark sheet has no light edge to separate it.
- **Ink:** #e7eef5, secondary #b0c3d4, hints #94a9bc.
- **Blue:** link and focus blue #6cb2ef, deep #8ec6f6, tint #163350. The action fill is a separate role (#2a78bf, hover #3787d1, white text) so buttons keep white-text contrast.
- **Warning levels unchanged:** `--lvl-1/2/3` keep their light values (#1a7a6a, #e1761c, #b8322a), so band heads and their text are identical in both themes. Only the tints (#10302b, #3b260f, #3d1c1a), the ok and err text colours (#4fc7ab, #ff948b), the estimate text (#f5b97d) and the warn and err borders (#7d4d1e, #80403b) shift.
- **Top-bar line:** a 1px #1f3a55 bottom border exists only in dark (`--topbar-line` is transparent in light).

### Semantic role tokens
Components use roles, not raw hexes; each has a light and a dark value. `--action` / `--action-hover` / `--on-action` (button fill and its text), `--strong` / `--on-strong` (selected segmented option, confidence meter fill: navy on light, pale blue-white on dark), `--bar` (skills bars and the salary span), `--track` (bar track), `--est-stripe` (estimate hatching), `--control`, `--control-2`, `--control-hover` (input, select and secondary-button strokes), `--placeholder`, `--chip-border`, `--est-fg` (estimate tag text), `--warn-border`, `--err-border`, `--iso` (isobar field stroke: navy on light, white on dark), `--focus-ring`, `--selection`, `--docbar` (translucent sticky document bar), `--topbar-line`, `--select-arrow` (inline chevron colour). The `night-*` frontmatter colours are the dark values of these roles.

### Theme behaviour
- On first visit the theme follows `prefers-color-scheme`.
- A toggle at the right end of the top bar (sun or moon icon, 36px, labelled "Switch to dark/light mode") flips it and saves the choice in `localStorage` key `scout-theme`.
- A saved choice beats the system setting.
- A tiny inline script in `app/layout.tsx` sets `data-theme` before paint, so there is no flash; if storage fails, the toggle still works for the session.

### Named Rules
**The Warning Colour Rule.** Teal, amber and red mean outlook level or state and nothing else. They never decorate, never fill a chart series, and never appear without a word. Holds in both themes.
**The Redundant Level Rule.** A level is always word plus bar count (1, 2 or 3 bars) plus colour. Remove the colour and the band must still read.
**The One Action Blue Rule.** Observation Blue is the only action colour; the amber tint and teal tint are never used for buttons.
**The Role Token Rule.** Colour in components comes from a semantic role (`--action`, `--bar`, `--control`, ...), never a raw hex, so both themes stay in step. A new surface needs a light and a dark value for every role it uses.
**The Night Layering Rule.** In dark the shell is darker than the ground and paper surfaces are lighter than the ground. Never invert the stack, and never recolour the warning levels for dark.

## Typography

**Body Font:** Hanken Grotesk (fallback Segoe UI, system-ui, sans-serif), loaded via next/font.
**Label/Figure Font:** Spline Sans Mono (weights 400, 500; fallback ui-monospace, SFMono-Regular, Menlo), loaded via next/font; used only for figures, dates and micro-labels.

**Character:** A humanist grotesk for prose against a mono for instrument readouts. The pairing separates what is said from what was measured.

### Hierarchy
- **Masthead title** (700, 34px, 1.12, -0.015em; 27px under 820px; 21pt print): the brief headline.
- **Stage headline** (700, 27px, 1.18, -0.012em): app stage h1.
- **Section title** (700, 19px, -0.005em): brief section h2; 18px for clarify questions; 15px for the aside.
- **Summary** (400, 16.5px, 1.55): the brief summary paragraph. Body copy otherwise 15px / 1.5, notes 14 to 14.5px, hints 13px. Measure capped at 62 to 68ch.
- **Figure** (mono 500, 14px, tabular): salary figures, costs, facts values, table numbers.
- **Label** (mono 500, 11.5 to 12.5px, 0.04 to 0.12em tracking): column heads, meters, the stamp line, the issue time.

### Named Rules
**The Mono Figure Rule.** Every numeral that is a measurement, count, money value or time is set in Spline Sans Mono with tabular numerals and aligned right in tables. Prose numerals stay in Hanken, and plain-language chips and values (titles, skills) are Hanken, not mono.
**The Two-Weight Rule.** Text is 400, 500 (mono), 600 (labels, buttons) or 700 (headings); 800 is reserved for the warning band title only.

## Layout

A three-column app shell: 256px scan-cycle rail, fluid stage (content capped at 760px), 368px aside, under a 56px sticky top bar. Under 1180px the aside drops below the stage; under 820px the shell is one column, the rail collapses to a four-up step strip, the findings table reflows to stacked rows (finding, then postings and confidence inline), and the document toolbar becomes a three-column grid with the PDF action first and full width. These responsive rules are `@media screen` only, so print keeps the two-column Pay/Postings layout. The Read mode (issued brief) drops the rail and aside and centres a 940px white sheet on the fog ground. Form fields sit on a two-column grid with 20px / 22px gaps and collapse to one column on small screens, where the intake form footer sticks to the bottom of the viewport (hint hidden).

Spacing is not tokenised in the code; the recurring rhythm is 6, 8, 12, 14, 20, 26 to 28 and, inside the brief sheet, 44px horizontal section padding with 26px vertical. Density is moderate and tabular; dividers, not whitespace, separate rows.

## Elevation & Depth

Flat. Depth is conveyed by tone (fog ground, white surface; in dark, a darker shell under a lighter paper surface) and 1px hairline rules; there are no resting shadows. The one dark-only exception is the brief sheet's 1px ring in the rule colour, which is a border substitute, not a shadow. Apart from that ring, the only box-shadow in the system is the 3px focus halo on inputs (`0 0 0 3px var(--focus-ring)`, rgb(31 111 178 / 0.25) light, rgb(108 178 239 / 0.35) dark) plus a 2px outline on `:focus-visible` elsewhere. Sticky bars (top bar, docbar) separate from content with a rule, not a shadow.

### Named Rules
**The Flat-By-Default Rule.** Surfaces carry no shadow. A shadow appears only as a focus indication.

## Shapes

Small, engineered corners: 6px on surfaces, notices and the sheet; 5px on buttons, inputs, selects and options; 4px on chips and basis tags; 1 to 3px on bars and meter ticks. Circles are used only for cycle marks, radio dots and status dots. Warning band carries a 2px border in its level colour. No pills, no oversized radii.

## Components

### Buttons
- **Shape:** 5px radius, 42px tall (34px small), 600 weight at 15px.
- **Primary:** Observation Blue fill, white text, 20px side padding; hover deepens to Observation Blue Deep.
- **Secondary:** white fill, Control Border stroke; hover turns the border navy and fills Fog 2.
- **Ghost:** transparent, blue-deep text, 10px padding; hover Blue Tint.
- **States:** active nudges 1px down; disabled drops to 50% opacity; loading shows a 16px white spinner and blocks pointer events. Transitions are 0.16s on a strong ease-out curve (`cubic-bezier(0.22, 1, 0.36, 1)`).

### Inputs / Fields
- **Style:** 42px, white, 1px Control Border, 5px radius, 12px padding. Selects use an inline chevron.
- **Focus:** border Observation Blue plus the 3px blue halo. **Hover:** border Navy 3. **Error:** red border via `aria-invalid`, red 13px message beside an icon.
- **Segmented control:** joined options in one 5px-radius frame; checked option fills navy with white 600 text.
- **Option rows:** radio cards with an 18px dot; checked state gets a blue border and Blue Tint fill.

### Chips
Mono 13.5px on Fog with a Rule border and 4px radius is kept for figure-like tags. Plain-language chips use Hanken 500 14px: plan titles on Fog (`text`), lead skills on Blue Tint with a blue-grey border (`plain`). A remove button turns red on hover.

### Navigation (Scan cycle rail and top bar)
Navy 56px top bar: bold 17px brand left, server status dot, mono issue time and the theme toggle right. The rail (headed "Scan cycle", a functional nav label naming the four-step process, not a kicker) is a numbered four-step list joined by a 2px line: pending (rule), active (blue ring with a pulsing halo), waiting (navy fill), done (blue fill, blue connector).

### Cards / Containers
White surface, 1px Rule border, 6px radius, no shadow; form padding 26px 28px. Notices are the same card with a warn (amber tint, amber border) or error (red tint) variant and an icon.

### Warning Band (signature)
A 2px level-coloured frame with a solid head: the outlook word in 800-weight uppercase (15px, 0.04em) with a mono level label, and a three-bar gauge at the right (bars 12, 16 and 20px tall, 20px wide; inactive bars are outlined, not filled). Level 1 Favourable is teal with white text, level 2 Competitive is amber with navy text, level 3 Hard to fill is red with white text. The body holds the one-line reason and meta. Its small sibling, the confidence meter, is three mono-labelled ticks (4px wide) filled navy for Low/Medium/High.

### Salary range and basis tag
A dot-plot pay chart on a 66px track: one translucent navy dot per disclosed salary, a blue bar for the middle 50%, mono end labels and a per-year scale, with a note stating that each dot is one disclosed posting and the bar spans the middle 50%. When the figure is an estimate the span is hatched (135 degree stripes in two blues), the basis tag turns amber ("Estimated, model knowledge, not from postings") and the Facts line appends "(estimate)". Computed bands show a blue-tint tag with a check.

### Skills bars
Horizontal 12px bars on a Fog track in Navy 3, each scaled relative to the top skill (not to 100%), with mono count and share at the right. A note states the scale ("Bars are relative to the most requested skill"). Below 820px the label takes its own row.

### Model-written narrative
The summary is followed by a small note that the narrative is written by the model from the computed figures and that the outlook band is the verdict; the market context paragraph is a dashed Fog 2 panel labelled "from model knowledge, not from postings".

### Brief masthead
Navy block with an authored isobar SVG (seven white contour loops at 7 to 17% opacity and one amber centre dot) bleeding off the top right, 34px title, and a mono stamp line. The same SVG in ink tone is the stage background field.

## Do's and Don'ts

### Do:
- **Do** label every model-sourced figure or paragraph "model knowledge, not from postings", with the amber basis treatment and a hatched range; measured values use the plain blue treatment.
- **Do** put the posting count (n) next to every figure and confidence tag.
- **Do** issue outlook as word plus bar count plus colour, using #1a7a6a, #e1761c, #b8322a only.
- **Do** keep the print layout intact: hide topbar, rail, aside and docbar (`.noprint`), fit the brief to exactly two A4 pages (@page A4, 10mm 11mm margins), 9.6pt body, force colours with `print-color-adjust: exact`, and avoid breaks inside bands, table rows, ranges, bars and facts.
- **Do** keep responsive rules inside `@media screen` so print keeps its two-column layouts.
- **Do** scale bars against the top item and say so in a note beside the chart.
- **Do** define every new colour as a role token with both a light and a dark value, and put dark values only inside `@media screen`.
- **Do** keep the on-screen brief in plain language; technical run detail (call counts, page caps, probabilities, scores, query internals) belongs only in the Markdown and JSON downloads.
- **Do** honour `prefers-reduced-motion` (all animation and transition durations collapse to 0.001ms).

### Don't:
- **Don't** use a generic dark SaaS KPI dashboard look or a cream editorial-report look; the night desk keeps the bulletin structure.
- **Don't** show job-board call counts, page caps, model probabilities, scores or query internals anywhere in the UI.
- **Don't** let print inherit dark: no dark values outside `@media screen`.
- **Don't** use teal, amber or red for decoration, or let colour alone signal state.
- **Don't** add resting shadows, pill radii or gradients; the only gradient is the loading shimmer and the estimate hatching.
- **Don't** draw isobars at higher contrast than the 10 to 18% ink field, or anywhere but the masthead and the stage and aside backgrounds; hide the field below 820px and in print.
- **Don't** put eyebrow or kicker labels above headings. The "Scan cycle" rail heading is a functional nav label, not a kicker, and is not a pattern to copy.
- **Don't** set plain-language text (titles, skills, suggested title) in mono.
- **Don't** show unknown quota or invented numbers; absence is stated ("Not enough data").
