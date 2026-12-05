# RepairFair showcase: design system

One contract for every page (`index.html`, `product.html`, `research.html`, `go-to-market.html`, `dashboard.html`, `sales-sheet.html`). Pages reuse these tokens and components exactly; a new need gets added here first.

## Direction: the inspection sheet

Each page is one printed workshop form lying on a blue-grey desk: the NSW safety check (pink slip) report every workshop fills in. Navy ruling, a form header with the rego plate, items with tick boxes per result, and a sign-off strip with a stamp. It fits the product (a quote the driver approves item by item) and the research (about 45% of "not needed" complaints started at a pink slip or rego inspection).

Kept out: the SaaS landing page (centred headline, phone mock-up, row of icon cards) and the dark glowing "car HUD".

Page roles:
- `index.html` (case study): "Case study inspection report". Items checked = the pieces of work.
- `product.html`: the quote itself. The working example quote is the hero.
- `research.html`: the findings report. Each finding is an inspected item with its evidence.
- `go-to-market.html`: the plan as a checked list of decisions, with the price calculator as a working form.
- `dashboard.html`: the live dashboard, built from the anonymised Power BI CSVs, with the .pbix as a download (title, one-line takeaway, source line).

## Colour

| Token | Hex | Role |
|---|---|---|
| `--desk` | `#dfe5ee` | Page ground around the form. |
| `--form` | `#f7f8fa` | The paper. |
| `--cell` | `#ffffff` | Table cells, quote panel, inputs. |
| `--navy` | `#00319e` | Brand (from the logo): form borders, headings, header band, primary buttons, links. |
| `--sky` | `#01a8ff` | Logo accent. Focus rings and the active state only, never text on white (too low contrast). |
| `--rule` | `#9fb2db` | Lines between header fields. |
| `--rule-2` | `#c8d3ea` | Lines between table rows. |
| `--head-fill` | `#eef2fa` | Table head background. |
| `--ink` | `#151b1e` | Body text. |
| `--ink-2` | `#4b5a7d` | Secondary text, field labels. |
| `--label` | `#3d4f7a` | Form labels and table heads. |
| `--stamp` | `#0b74b5` | The sign-off stamp. |

Status (tick boxes and lights, never decoration): green `#1e8e3e` done, amber `#c27c0e` in the pilot or testing, red `#c8372f` open. Status words in text use darker inks: green `#1e6e44`, amber `#7a5300`, red `#a42a23`. Colour is never the only signal: a filled box always has a column heading or a word.

## Type

- **Barlow** 400, 500, 600, 700 for body and UI.
- **Barlow Condensed** 600, 700, 800 for headings, form labels, table heads, the plate, the stamp.
- Load both from Google Fonts with `display=swap`.
- Scale: 14 / 15 / 17 / 20 / 26 / 44 px (page headline up to 52px on wide screens with `clamp`). Body 17px, line height 1.55, measure 62 to 68ch.
- Sentence case everywhere. No all-caps, no letter-spaced small labels, no small label above a heading.
- `font-variant-numeric: tabular-nums` for every number in a table, total or calculator.

## Components

- **Desk and form.** `--desk` ground. The form is `--form`, radius 2px, max width 1040px, padding 32px (16px on phones), shadow `0 18px 36px -20px rgba(0,30,80,.55)`. Left aligned with the nav, not floating centred in a void.
- **Nav strip.** On the desk above the form: logo mark (`assets/img/repairfair-mark.png` on a white 34px tile, radius 7px) plus "RepairFair" in Barlow Condensed 800 navy, then Case study, Product, Research, Go-to-market, Dashboard. Current page: `aria-current="page"` with a 2px navy underline.
- **Form header.** One ruled grid, 2px navy outer border, 1px `--rule` between fields. First cell is a navy band with the form's title in white (for example "Case study inspection report"). Other cells: a small condensed label on top, value below. Collapses to one column on phones.
- **Plate.** White, 2px black border, radius 4px, Barlow Condensed 700, letter spacing 3px. Once per site (case study header).
- **Items table.** 2px navy border, white cells, condensed table head on `--head-fill`. First column: item name plus a one-line finding in `--ink-2` at 14px. Result columns hold tick boxes. On phones, each row stacks into a block (no sideways page scroll).
- **Tick box.** 20px, 2px border `#8ea3cf`, radius 3px. Ticked: filled with the status colour and a white tick drawn in CSS (rotated border), with an `aria-label` naming the result. Never a Unicode tick or emoji.
- **Sign-off strip.** Under a table: a short note (for example the review-coding label) and a stamp on the right.
- **Stamp.** `--stamp` text and 2.5px border, radius 5px, rotated -6deg, Barlow Condensed 800. Only where something really was checked or decided.
- **Quote panel.** Navy header band ("Example quote" plus "Approve each line"), lines with name, a one-line reason, amount (tabular), and an Approve toggle button (`aria-pressed`). A total line that updates. Always labelled "An example quote, not a real job."
- **Buttons.** Primary: navy fill, white text, radius 6px, `:active` scale .97. Secondary: white with a 1.5px navy border. Focus: 3px `--sky` outline, offset 2px.
- **Notes.** Plain paragraphs or a ruled list. No callout boxes with a coloured bar down one side.

## Layout

- Desk fills the window; nav strip then one form per page.
- Sections inside the form are separated by space and a 2px navy rule, not by cards.
- Phones (375px): form full width, header and tables collapse, nothing scrolls sideways.

## Motion

One moment only: on the case study, the tick boxes fill in order when the items table first comes into view (about 60ms apart, 200ms each, ease-out). `prefers-reduced-motion` shows them filled at once. Everything else is still apart from hover, press and focus states.

## Browser surfaces

`::selection` in a light navy tint (`#cfdaf3`), focus rings 3px `--sky`, links navy underlined with a 3px offset, thin scrollbars in `--rule-2`.

## Refused

Gradients, glass, coloured bars down one side of a box, hard offset shadows, centred hero over icon cards, section numbers (01 / 02), all-caps labels, monospace as costume, emoji or Unicode icons, stock car photos, invented metrics, fake testimonials or customer logos.

## Every page

Same nav strip and the same footer on the desk: "RepairFair is a working prototype, not yet available." with links to GitHub (`https://github.com/harsa1905/repairfair`) and LinkedIn (`https://www.linkedin.com/in/harsameep-khurana`). No dashes (em or en) in copy. Australian English. No workshop names, no quoted reviews.
