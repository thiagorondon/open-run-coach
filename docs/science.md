# Ciência e limites / Science and limits

As referências verificadas, população, desenho, aplicação e limitações estão em
[`bibliography.yaml`](../src/open_run_coach/resources/science/bibliography.yaml).
Os textos são sínteses próprias; os artigos não são redistribuídos.
A checagem de metadados e resumos ocorreu em 7 de dezembro de 2026.
O artigo de intervalados identificado por PMID 30356547 é de **2017**, corrigindo o rótulo de 2019 do plano inicial.

Evidence informs this software; no study validates the fictional coaches or the
complete algorithm. The repository distinguishes:

- **Evidence-informed**: mostly easy training, work/recovery structure, descriptive session RPE and attention to abrupt session-distance increases.
- **Coach heuristic**: all numerical pace offsets; one quality session per rolling 7 days; 48-hour spacing; 30-day baseline expiry; weekly budget of reported weekly distance with 5% rounding tolerance; RPE >=8, sleep <6h, a 20% reduction for 7 days; no automatic progression until a new baseline is entered.
- **Illustrative metadata**: coach intensity percentages describe intent. They are not enforced time-in-physiological-zone ratios. Goals guide conversation; the MVP does not predict race results or schedule a race-specific macrocycle.

## Pace

From a recent 5 km, reference seconds/km = time/5. Offsets in seconds/km:

| Zone label | Faster end | Slower end |
|---|---:|---:|
| Easy | +60 | +120 |
| Recovery | +90 | +150 |
| Steady | +35 | +65 |
| Threshold (heuristic label) | +15 | +35 |
| Interval | -10 | +10 |
| Race (recent 5 km only) | -5 | +5 |

These are starting estimates for flat road running. Heat, hills, wind, fatigue,
medication and individual ability can make them inappropriate. No HRmax, VO2max,
lactate threshold or threshold HR is invented. Without a 5 km result within 90 days,
easy sessions use an open target and conversational effort; quality sessions are refused.
Hill repetitions always use effort, with open pace targets.

## Distance and adaptation

The 2025 cohort concerns **single sessions relative to the preceding 30-day longest run**,
not a universal weekly 10% rule. The engine uses a ceiling as a conservative design
choice, with no guarantee against injury. It estimates time-based distance using
pace bounds; open steps budget 3 m/s, which is an assumption, not a physical limit.
An imported actual run replaces its planned distance reservation. The baseline is
never silently raised from an uncompleted plan or a single unexpectedly long run.
Update weekly km and recent longest run explicitly during periodic review.

RPE load is minutes × RPE in arbitrary units. It is not TRIMP, a diagnosis, or an
injury probability. Repeated debriefs update the current assessment and preserve
separate decision records. Pain blocks generation until a later explicit no-pain
check-in; a profile pain flag also needs an explicit profile update. Recording
no pain is not medical clearance. Current pain or concerning exertional symptoms
should be assessed before continuing; this MVP serves adults and does not provide rehabilitation.

## Primary references

- [Seiler & Kjerland, 2006](https://pubmed.ncbi.nlm.nih.gov/16430681/)
- [García-Pinillos et al., 2017](https://pmc.ncbi.nlm.nih.gov/articles/PMC6188912/)
- [Foster et al., 2001](https://pubmed.ncbi.nlm.nih.gov/11708692/)
- [Frandsen et al., 2025](https://bjsm.bmj.com/content/59/17/1203)
- [Wang et al., 2023](https://journals.plos.org/plosone/article?id=10.1371/journal.pone.0282838)
