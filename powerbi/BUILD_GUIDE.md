# RepairFair review model in Power BI: build guide

What this is: a Power BI model of 1,754 negative Google reviews of 174 Sydney car workshops, coded for surprise bills and unneeded work, plus the market around them. Python did the coding checks and the confidence ranges. Power BI holds the star schema, the DAX measures and four report pages.

Label every page: **AI-coded; spot-checked by a person on 60 reviews.** RepairFair is a working prototype, not yet available. The revenue page is illustrative, not a forecast.

Data: `powerbi/data/*.csv`, made by `python model/powerbi_export.py`. The tables hold no review text, workshop names, suburbs or exact dates. Workshop keys are random, and listing rating and size are banded.

## 1. Tables

| Table | Grain | Rows | Notes |
|---|---|---|---|
| fact_review | one coded review | 1,754 | code flags, stars, year, job type, owner reply, Gemini's code |
| bridge_review_topic | review × topic | 2,043 | a review can have several topics |
| fact_disputed_item | A or D review × item | 402 | what the complaint was about (331 reviews) |
| dim_workshop | workshop | 175 | region, chain flag, rating band, size band (one workshop has no text reviews) |
| dim_region | region | 6 | listings found, independents, registered light vehicles, density, bootstrap range |
| dim_code | code | 6 | 0, A, A+D, B, B+D, D |
| dim_topic | topic | 4 | Workmanship, Staff, Time, Price |
| dim_job_type | job type | 6 | with the app feature each one points to |
| dim_item | item | 15 | with `photo_provable` (1 if a photo could show the fault) |
| dim_year | year | 15 | `from_2022_on` flag |
| ranges | scope | 10 | 95% ranges from the workshop bootstrap (not computable in DAX) |

## 2. Power Query

1. Get data > Text/CSV, load all 11 files from `powerbi/data/`.
2. Check the types. Keys and counts should be Whole number, `point`, `low_95` and `high_95` should be Decimal, and labels should be Text. `code` must stay Text. Otherwise "0" turns into a number and the relationship to dim_code breaks.
3. In fact_review, hide `region` and `sample_half` (they come from dim_workshop). Keep `sample_half` in dim_workshop for the halves check.
4. Create a parameter so the source folder can be changed: Manage parameters > New `DataFolder`, then replace the hard-coded path in each query with `DataFolder & "fact_review.csv"`. This is a small thing that reviewers notice.

## 3. Relationships (Model view)

All one to many, single direction, from the dimension to the fact.

| From (one) | To (many) |
|---|---|
| dim_region[region] | dim_workshop[region] |
| dim_workshop[workshop_key] | fact_review[workshop_key] |
| dim_code[code] | fact_review[code] |
| dim_job_type[job_type] | fact_review[job_type] |
| dim_year[year] | fact_review[year] |
| fact_review[review_key] | bridge_review_topic[review_key] |
| dim_topic[topic_code] | bridge_review_topic[topic_code] |
| fact_review[review_key] | fact_disputed_item[review_key] |
| dim_item[item_code] | fact_disputed_item[item_code] |

`ranges` stands alone. Region filters reach the facts through dim_workshop, which is a small snowflake and is fine at this size. Leave bidirectional filtering off: the topic and item measures below don't need it.

Sort `rating_band` by `rating_band_order`, `size_band` by `size_band_order`, `job_type` by `job_order` (Column tools > Sort by column).

## 4. DAX measures

Put them in an empty table called `_Measures` (Enter data, one blank column, then hide the column).

```dax
Reviews = COUNTROWS ( fact_review )
Workshops = DISTINCTCOUNT ( fact_review[workshop_key] )

A or D reviews = SUM ( fact_review[is_a_or_d] )
A or D share = DIVIDE ( [A or D reviews], [Reviews] )
A share = DIVIDE ( SUM ( fact_review[is_a] ), [Reviews] )
D share = DIVIDE ( SUM ( fact_review[is_d] ), [Reviews] )
B share = DIVIDE ( SUM ( fact_review[is_b] ), [Reviews] )

-- the stricter count: Claude and Gemini both coded A or D
Both coders share = DIVIDE ( SUM ( fact_review[both_coders_a_or_d] ), [Reviews] )
Coder agreement =
DIVIDE (
    COUNTROWS ( FILTER ( fact_review, fact_review[gemini_a_or_d] = fact_review[is_a_or_d] ) ),
    [Reviews]
)

-- each workshop counts once, however many reviews it has
Workshop average share =
AVERAGEX (
    FILTER ( VALUES ( dim_workshop[workshop_key] ), [Reviews] > 0 ),
    [A or D share]
)

Workshops with A or D =
CALCULATE ( [Workshops], fact_review[is_a_or_d] = 1 )

Top rated with A or D =
VAR TopRated = CALCULATETABLE ( VALUES ( dim_workshop[workshop_key] ), dim_workshop[rating_band] = "4.5 and above" )
RETURN
    FORMAT ( CALCULATE ( [Workshops with A or D], TopRated ), "0" ) & " of "
        & FORMAT ( COUNTROWS ( TopRated ), "0" )

-- share of reviews that mention the topic (several topics per review, so shares add to more than 100%)
Topic share =
DIVIDE (
    DISTINCTCOUNT ( bridge_review_topic[review_key] ),
    CALCULATE ( [Reviews], REMOVEFILTERS ( dim_topic ) )
)

-- disputed items: denominator is A or D reviews
Item share of A or D =
DIVIDE (
    DISTINCTCOUNT ( fact_disputed_item[review_key] ),
    CALCULATE ( [A or D reviews], REMOVEFILTERS ( dim_item ) )
)
Photo provable share =
CALCULATE ( [Item share of A or D], dim_item[photo_provable] = 1 )

-- share of "not needed" complaints that came from inspections
D from inspections =
DIVIDE (
    CALCULATE ( SUM ( fact_review[is_d] ), dim_job_type[job_type] = "inspection" ),
    CALCULATE ( SUM ( fact_review[is_d] ), REMOVEFILTERS ( dim_job_type ) )
)

Owner reply rate = AVERAGE ( fact_review[owner_replied] )
Owner disputes = SUM ( fact_review[owner_disputes] )

-- range text for cards, read from the Python bootstrap
Headline range =
VAR lo = LOOKUPVALUE ( ranges[low_95], ranges[scope], "All reviews" )
VAR hi = LOOKUPVALUE ( ranges[high_95], ranges[scope], "All reviews" )
RETURN FORMAT ( lo, "0.0%" ) & " to " & FORMAT ( hi, "0.0%" )

Region range low = MAX ( dim_region[a_or_d_low] )
Region range high = MAX ( dim_region[a_or_d_high] )
```

Illustrative revenue: Modeling > New parameter > Numeric range, name `Adoption`, 0.01 to 0.15, step 0.01, default 0.05. Then:

```dax
Workshops found = SUM ( dim_region[workshops_found] )
Paying workshops = ROUND ( [Workshops found] * [Adoption Value], 0 )
Illustrative annual revenue = [Paying workshops] * 49 * 12
```

Format the share measures as Percentage with 1 decimal.

### Check the build against these numbers

With no filters, the measures must show:

| Measure | Expected |
|---|---|
| Reviews | 1,754 |
| Workshops | 174 |
| A or D share | 18.9% |
| A share / D share / B share | 6.4% / 13.6% / 2.9% |
| Both coders share | 18.1% |
| Coder agreement | 97.0% |
| Workshop average share | 16.8% |
| Top rated with A or D | 65 of 109 |
| Topic share: Staff, Workmanship, Price, Time | 40.8%, 34.5%, 27.9%, 13.3% |
| A or D share, East | 32.7% |
| A or D share, West | 12.5% |
| D from inspections | 45.4% |
| Photo provable share | 46.5% |
| Paying workshops at 5% | 30 (annual $17,640) |

Owner reply rate shows 43.6% here and Owner disputes shows 57. The written figures (41.1%, 70 disputing replies) also count 1 and 2 star reviews with no text, which are not in this table. Say so if both appear.

## 5. Report pages

Theme: plain, one accent colour, no gauges, no 3D. Put the label in the footer of every page: "AI-coded; spot-checked by a person on 60 reviews. Sydney, 1,754 negative reviews of 174 workshops."

### Page 1: Overview
- Title: "About 1 in 5 negative reviews were about bills above the quote, work done without approval, or work the driver felt wasn't needed."
- Cards: Reviews, Workshops, A or D share with `Headline range` underneath, Coder agreement.
- Clustered bar: A share, D share, B share.
- Bar: Topic share by dim_topic[topic].
- Slicers: dim_workshop[sample_half], dim_region[region], dim_year[from_2022_on]. The share should hold steady across halves and years. That is the robustness check, shown live.

### Page 2: Where it goes wrong
- Stacked bar: A or D reviews by dim_job_type[job_type], split by dim_code[code_label]. Inspections lead.
- Bar: Item share of A or D by dim_item[item], sorted descending, with "Not said" last. Add a job type slicer and select inspection: tyres, lights and wipers rise to the top.
- Card: Photo provable share ("Almost half of these complaints are about something a photo could show").
- Matrix: job type rows, item columns, Item share of A or D, with conditional formatting.

### Page 3: Workshops and market
- Bar with error bars: A or D share by region. Analytics pane > Error bars, upper `Region range high`, lower `Region range low`. East stands out, and the ranges show how far to trust it.
- Table: region, Workshops found, independents, vehicles per listed workshop, median others within 2 km.
- Card: Top rated with A or D ("Even 4.5 star workshops get these reviews").
- Column: A or D share by dim_workshop[rating_band].
- Card: Owner reply rate, Owner disputes.

### Page 4: What it means for RepairFair
Three boxes, each a finding, a number from the model and the product idea it points to. These are ideas for the prototype, not features it has.
1. **Inspection mode.** Inspections produce about 45% of "not needed" complaints, mostly over tyres, lights and wipers. Idea: a pass/fail checklist with a photo for each failed item, sent before any work.
2. **Approve the variation.** A share (above quote or no approval) is 6.4%. Idea: any change to the price needs the driver's tap to approve before work goes on.
3. **Evidence for replies.** Owners reply to about 4 in 10 reviews, and some dispute the customer. Idea: the approval record and photos can back up a reply.
- What-if: Adoption slicer, Paying workshops and Illustrative annual revenue cards. Title the visual "Illustrative, not a forecast: $49 a month, Sydney listings found only".

## 6. Built with the Microsoft MCP (done 4 Dec 2026)

The model in sections 1 to 4 was built in Power BI Desktop through the Power BI Modeling MCP and checked with DAX queries against the table above: every value matched. The model definition is exported as text in `powerbi/model-tmdl/` (TMDL), so changes can be diffed. The data path is the `DataFolder` parameter in `expressions.tmdl`.

### Original note

Microsoft's Power BI Modeling MCP (`@microsoft/powerbi-modeling-mcp`) can create the tables, relationships and measures above in an open Power BI Desktop file from a chat prompt. It needs Node.js and must be added to Claude Code's MCP config. It changes the model only, not report visuals, so pages 1 to 4 are built by hand either way.

## 7. What to say about it

"Built a Power BI star-schema model (2 fact tables, a topic bridge, 7 dimensions) over 1,754 AI-coded customer reviews, with DAX measures checked against a Python analysis, bootstrap confidence ranges and a what-if revenue parameter, to size a B2B product's market and set its first features."

Keep it to what was done. Don't claim users, pilots or revenue.
