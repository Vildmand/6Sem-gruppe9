# Ubiquitous language

Fælles navne for begreber i Medicinrådets sagsforløb. Brug navnene i højre kolonne i kode, database og API.

| Tidligere navn | Navn i koden | Betydning |
|---|---|---|
| `tv` | `technical_validation` | Teknisk validering |
| `expert_commitee` | `expert_committee` | Fagudvalg |
| `expert_commitee_1` | `expert_committee_meeting_1` | Første fagudvalgsmøde |
| `expert_commitee_2` | `expert_committee_meeting_2` | Andet fagudvalgsmøde |
| `rec_meeting` | `recommendation_meeting` | Anbefalingsmøde |
| `rec_date` | `council_meeting_date` | Dato for rådsmøde |
| `am_meeting` | `amgros_meeting` | Møde med Amgros |
| `sok_model` | `health_economic_model` | Sundhedsøkonomisk model |
| `assessment_start` | `application_date` | Dagen ansøgningen blev modtaget (trin 3) |
| - | `request_date` | Anmodningsdato: dagen anmodningen kom ind fra ansøgerportalen (trin 1) |
| Ønsket dag 0 | `requested_day` | Den ansøgningsdag, ansøgeren ønsker i anmodningen. Medicinrådet retter den til nærmeste rådsmøde (trin 2) |
| Sagsbehandler | `caseworker` | Den medarbejder, der tildeles sagen i trin 2 sammen med rådsmødet |
| Vurdering | `assessment` | Trin 5: sagsbehandleren vurderer, om materialet er tilstrækkeligt til rådsmødet (`under_assessment` → `ready_for_meeting`) |
| Dag 0 | `application_day` | Ansøgningsdag: fast dag 18 uger før hvert rådsmøde, hvor ansøgningen skal indsendes |

`application_date` sættes automatisk, når ansøgningen registreres, fordi det er ansøgeren og ikke Medicinrådet, der sender den. Ansøgningsdagen skal ligge mindst 90 dage efter `request_date`, og fra ansøgningsdagen er der 18 uger til rådsmødet.

Koden bruger engelske navne i snake_case, brugerfladen danske tekster, og API'et de danske URL'er fra kontrakten. Case er sagen, request er anmodningen, application er ansøgningen og assessment er vurderingen.
