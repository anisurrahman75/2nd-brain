# Naming the rightsizing system

**First choice — Sukat.** The Filipino word for *measure* or *size* gives the project a five-letter name with a concrete connection to its job. The paper title can then explain what gets sized and which evidence guides the decision.

## Candidates

Collision notes reflect offline knowledge. Repository, package and trademark availability remain unverified.

| Name | Meaning or etymology | Why it fits | Known collision or ambiguity |
| --- | --- | --- | --- |
| Sukat | Filipino for *measure* or *size*, pronounced roughly “SOO-kaht” | Captures both halves of rightsizing. The system measures past demand and chooses the size of a future request. | Ordinary Filipino word, including in poetry, where it can refer to meter. |
| Fitment | English term for how well a part fits its intended application | Gives operators a familiar way to ask whether a reservation fits the workload it serves. | Strong association with automotive parts catalogs. |
| Mensor | Latin for a surveyor or measurer | Names the system for the work it performs. Its recommendations rest on measured outcomes. | Mensor is a pressure-calibration instrument brand. |
| Sakto | Filipino for *just right* or *exact* | Names the outcome an operator wants when excess capacity and shortfalls both matter. | Ordinary Filipino word. Its sense of exactness is stronger than the statistical guarantee. |
| Allot | To assign a share of a resource | Works as a one-word command and describes a decision common to every cloud. | Allot is also a network technology company. |
| Fitmark | Coined from *fit* and *benchmark* | A workload’s past results provide a reference mark for judging the fit of its next request. | Fitmark has been used for fitness bags. |
| Kadar | Indonesian for an amount, level or degree | Suggests choosing a suitable resource level. The name still works if the operator later sizes memory. | Also a personal name, with additional meanings in other languages. |
| Modicum | A modest quantity | Evokes economy in a single recognizable word. | Common dictionary term. It can imply that the chosen amount is always small. |
| Passung | German engineering term for the fit between mating parts | Engineers specify a fit with tolerances, much as an operator specifies acceptable shortfall. | Mechanical engineering usage dominates. English speakers may need a pronunciation cue. |
| Takaran | Indonesian for a measure, dose or portion | Conveys choosing how much capacity to assign to each workload. | Broad cooking and dosage usage in Indonesian. |
| Stint | An allotted amount or limit, also a period of service | Connects a resource allowance to the interval for which it applies. | Common English word. The verb can suggest excessive restraint. |
| Misura | Italian for *measure* or *size* | Makes sense for both measurement in the paper and sizing in the controller. | Misura is an Italian food brand and a common word. |
| Duefit | Coined from *due*, in the sense of a proper share, and *fit* | Suggests giving a workload the capacity its observed demand justifies. | Can sound like “do fit” when spoken. |
| Ration | A measured allowance | Gives a CPU request a concrete interpretation as a planned allowance for a workload. | Common word with strong scarcity associations. |
| Sobrio | Italian and Spanish for *restrained* or *sober* | Suggests restraint in both reservations and the frequency of request changes. | The everyday sobriety meaning may come to mind first. |
| Tallyfit | Coined from *tally* and *fit* | The system keeps score of past schedules and uses those scores to choose a better fit. | Could be read as a fitness-tracking app. |
| Plumb | To measure depth or examine closely | Evokes looking into a workload’s history before deciding how much to reserve. | Plumbing and surveying dominate ordinary usage. |
| Ajuste | Spanish and Portuguese for an adjustment or fit | Covers the initial recommendation and the operator’s later adjustment of a running workload. | Common settings and accounting term. Pronunciation differs by language. |
| Fitpoint | Coined from *fit* and *operating point* | Each recommendation selects an operating point defined by reservation cost and shortfall risk. | Plausible gym or wellness brand, with generic components. |
| Trimtab | A small control surface used to adjust trim | Suggests measured corrections as new workload evidence arrives. | Established aviation and marine term, also used in business names. |

## Ranked top five

1. **Sukat** has the best combination of meaning, sound and usable form. “Measure” describes the evidence behind each report, and “size” describes the decision the planned controller would enact. The two syllables are easy to say in a talk, and the spelling carries directly into `sukat` and `SukatPolicy`. The name also leaves room for a workload whose history calls for *more* CPU.
2. **Fitment** is the strongest English choice. A reviewer can infer the question of fit on first reading, though artifact searches may need the qualifier “CPU” to get past automotive results.
3. **Sakto** gives the clearest spoken pitch. “Just right” captures why the recommender considers both cost and shortfall. The abstract would need to make the risk target explicit.
4. **Tallyfit** is the clearest name for the paper’s history-aware contribution. Both halves are easy to spell after hearing them, though the fitness association makes it a weaker standalone brand.
5. **Passung** is a precise choice for a systems audience. Its engineering sense connects an acceptable fit to a specified tolerance. It takes more explanation in an English-language talk.

## Sukat in use

| Surface | Proposed usage |
| --- | --- |
| Paper title | **Sukat: History-Aware CPU Cost Optimization for Cloud Workloads** |
| Abstract sentence | Sukat combines a workload’s own history with fleet-wide evidence to select a CPU request schedule that minimizes estimated scheduling cost, accounting for reserved CPU-hours and request changes, subject to a shortfall target. |
| Public artifact repo | `sukat` |
| CLI | `sukat report` |
| Weekly Kubernetes CronJob | `sukat-report` |
| Later operator and CRD kind | `sukat-operator` reconciles `SukatPolicy` resources. |
