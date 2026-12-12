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
| `assessment_start` | `application_date` | Aftalt indsendelsesdato for ansøgningen |

`application_date` og `assessment_start` er to forskellige datoer: `application_date` er den aftalte indsendelse, mens `assessment_start` er vurderingens start (Dag 0). `assessment_start` er endnu ikke et felt i v1.

Koden bruger engelske navne i snake_case, brugerfladen danske tekster, og API'et de danske URL'er fra kontrakten. Case er sagen, request er anmodningen, application er ansøgningen og assessment er vurderingen.
