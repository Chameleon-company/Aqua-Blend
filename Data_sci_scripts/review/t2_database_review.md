# Task 27 · Review of the T2 monitoring data and MILP inputs

**AquaBlend · Sprint 1 · Jahan Ahmed · 29 November 2026**  
Individual review complete. Team feedback and backlog acceptance are pending.

I reviewed the T2 Supabase exports to see what we could reuse for the MILP. T2 gave us readings from 46 monitoring locations and three sources configured for the model. I could see the values assigned to each source, but the exports didn’t show how the stations were linked to those sources or where each cost and withdrawal limit came from.

## 1. What T2 left for the team to reuse

| Dataset | What I found | How we can use it |
| --- | --- | --- |
| `Final_Data` | 32,339 observations across 46 station IDs. | Keep as the monitoring archive. Map a station to a modelled intake using an agreed ID and location. |
| `legacy_milp_model_input` | 46 station summaries. All IDs match the monitoring export. Every row has `model_ready = false` and both withdrawal bounds are blank. | Keep for reference and join by ID. Barwon River at Geelong (233217) has two name spellings across the exports. |
| `WaterSources` and `public.source_model_inputs` | Three configured sources: Silvan Reservoir, Yarra River at Kew and Bore Well 1. All are marked active and model-ready in the view. | Keep the interface for repeatable test scenarios and verify the input values field by field. |
| `milp_model_input` | The T2 export I reviewed contained 20 input snapshots across 12 scenarios. The live table can change over time. Input preparation was marked `resolved` for 19 snapshots and failed for one. All 20 selected the Supabase view and allowed estimates. | Use a snapshot to trace the prepared inputs. Check the matching run and solver output to confirm the result. |

## 2. Which stations can we compare over the same period?

![Monitoring dates for 44 daily stations and two reservoirs with intermittent records](images/final_data_coverage.png)

*Figure 1. The blue block shows the period shared by 44 stations. Each orange mark is a recorded reservoir date.*

The 44 stations each have 731 daily rows covering 2023 and 2024. That gives us the same dates to compare water quality across sites or look for seasonal differences within those two years. The long horizontal scale can be misleading at first glance. Thomson has just 46 rows from 1991–1994, and O’Shannassy has 129 from 2007–2025. Neither series covers the proposed 2003–04 pilot period.

## 3. What the missing values mean for the MILP

![Percentage of monitoring rows missing each field, from zero for pH and turbidity to 100 percent for colour](images/final_data_missing_values.png)

*Figure 2. Each bar counts blank cells across 32,339 rows. A recorded zero counts as present.*

- **Water quality.** Every row has a pH and turbidity entry, which makes them a useful starting point for screening. I checked every pH reading below 5. All 664 were exactly zero, and the lowest positive pH was 5.4. In 663 rows, temperature and turbidity are also zero (315 at Avoca River at Quambatook and 348 at Lake Lookout at Bael Bael). The other zero pH is at Thomson. Their cause needs checking against the original records. Temperature is blank in 3,830 rows, alkalinity in 29,240 and colour in all 32,339.
- **Cost and capacity.** Cost and capacity were each blank in 31,433 of the 32,339 rows. In the remaining 906 rows, each of the three stations had the same cost and capacity values on every recorded date. I could not trace those figures to an original source in the export. For Task 24, I’ll check where each figure came from, what units the cost uses and whether capacity means stored volume (ML) or a daily withdrawal limit (ML/day). Once verified, we can compare each figure with the corresponding MILP input.
- **Duplicates.** I found no repeated station-and-timestamp pairs. Four copies of the water-source export were identical, as were two copies of the source-view export. Four execution keys also recur across nine distinct runs. I would keep the run records until the team confirms whether these were retries or separate uses of the same input.

## 4. Where the MILP gets its source and demand values

The Supabase loader fetches enabled sources from a view of `WaterSources`. For each source it reads withdrawal bounds, unit cost and three quality values. Storage capacity and reference flow are empty in the reviewed view. The loader can also accept source rows supplied in the scenario itself.

The scenario adds the plant, network links, zone demand and quality limits. It can override the default withdrawal bounds. This explains why demand is absent from the source-view CSV but appears in the fuller input snapshots. One example contains 21 ML/day for North Zone and 23.2 ML/day for South Zone. I could trace those numbers into the prepared inputs. Their origin still needs confirmation. The loader checks for missing required inputs. A *resolved* snapshot records successful input preparation only.

| Configured source | pH | Turbidity (NTU) | Alkalinity (mg/L as CaCO₃) | Max withdrawal (ML/day) | Cost (AUD/ML) | Export label |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Silvan Reservoir | 7.2 | 1.2 | 45 | 250 | 400 | Measured |
| Yarra River at Kew | 7.5 | 3.5 | 52 | 320 | 350 | Measured |
| Bore Well 1 | 6.9 | 0.5 | 110 | 80 | 520 | Estimated |

All three sources have a minimum withdrawal of 0 ML/day. The view copies one evidence label and one estimate flag across each source’s cost, withdrawal and quality fields. Bore Well 1 shows why this matters. It is marked ready for the model even though its values are estimated. For Silvan and Kew, the export says “measured”, but I could not find a supporting record for each figure.

## 5. Proposed pilot for Task 24: Yering Gorge and Maroondah Reservoir

Figure 1 shows when readings were recorded. Thomson Reservoir and O’Shannassy Reservoir appear as monitoring locations in `Final_Data`. Silvan Reservoir is the only reservoir among the three sources configured for the MILP in the `WaterSources` export I reviewed. For Task 24, I chose Yering Gorge and Maroondah Reservoir to test a two-source blend over 2003–04. The Thomson and O’Shannassy records in this export fall outside that period. I used screened Yering river-gauge readings as a proxy for intake quality and labelled Maroondah’s water quality as an assumption. Before using either source for an operating decision, I would check the Yering gauge against the intake location and obtain Maroondah intake measurements for the same dates.

| What I found in Task 27 | How the pilot responds | What still needs checking |
| --- | --- | --- |
| The exports do not show how the 46 monitoring locations relate to the three sources in the T2 demo. | The pilot inventory records where each reading came from, so the team can distinguish a river gauge, a reservoir record and a plant intake. | How well each monitoring location represents water at the relevant intake. |
| Some water-quality fields contain questionable values even when the field is filled in. | I kept the original Yering readings. All 1,753 zero-turbidity readings had WMIS quality code 161 (“debris affecting sensor”). I excluded those readings from the daily calculations. The provisional median across the 548 screened daily medians was 19.60 NTU. | Approval of the Yering turbidity figure, historical Maroondah intake quality and alkalinity for both sources. |
| The source export lists costs and withdrawal limits with little supporting evidence. Zone demand comes from the scenario. | The workbook records published capacity figures as references and labels the costs, daily limits and demand used in the test as assumptions. | Source costs, daily withdrawal and transfer limits, actual volumes and metered zone demand for 2003–04. |

**Task 24 handover.** I have already tested the pilot data with the existing AquaBlend MILP. I’ll share the pilot data and Python script so the Optimisation team can repeat the test and see how the blend changes when they change an assumption.

**Review scope and credit.** I reviewed the T2 Supabase exports, the SQL definition of `public.source_model_inputs` and the AquaBlend loader and pipeline code. My pilot test ran locally. The live Supabase worker was outside this review. The T2 team provided the original data and code. A sample scenario and a discussion with the Optimisation team helped me confirm that the MILP processes one scenario per run.
