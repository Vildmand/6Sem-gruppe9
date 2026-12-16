# Ubiquitous language

Fælles sprog for Medicinrådets sagsforløb i MVP'en. Tabellen er den samme som Tabel 5 i rapporten: hvert domænebegreb, dets betydning, den bounded context det hører til, og navnet i kode, database og API. Ny kode skal bruge navnene i højre kolonne.

| Begreb | Betydning | Bounded context | Navn i koden |
|---|---|---|---|
| Sag | Forløbet for vurdering af ét lægemiddel fra anmodning til rådsmøde, identificeret ved en unik reference. | Sagsstyring | `Case` (tabel `cases`), `case_id`, `reference`; `/sager` |
| Ansøger | Lægemiddelvirksomheden, der ønsker lægemidlet vurderet som mulig standardbehandling. | Ansøgningshåndtering | `applicant` |
| Anmodning (trin 1) | Ansøgerens indledende henvendelse fra ansøgerportalen, som opretter sagen. | Ansøgningshåndtering | `POST /sager`; hændelse `request_received`; `request_date` |
| Ønsket dag 0 | Den ansøgningsdag, ansøgeren ønsker i anmodningen. Skal ligge mindst tre måneder efter anmodningen. | Ansøgningshåndtering | `requested_day` |
| Processpor (trin 2) | Planlægning af sagen, hvor rådsmøde og sagsbehandler tildeles. | Mødebooking | status `awaiting_plan`; `POST /sager/{id}/raadsmoede`; hændelse `meeting_assigned` |
| Rådsmøde | Mødet, hvor sagen afgøres. Afholdes tredje onsdag i måneden, dog ikke i juli, samt første onsdag i september. | Mødebooking | `Meeting` (tabel `meetings`), `council_meeting_date`; `GET /raadsmoeder` |
| Ansøgningsdag (dag 0) | Fast dag 18 uger før hvert rådsmøde, hvor ansøgningen skal være indsendt. | Mødebooking | `application_day()`, `ASSESSMENT_WEEKS` |
| 90-dages-reglen | Anmodningen skal modtages mindst 90 dage før ansøgningsdagen. Reglen bestemmer det tidligste mulige rådsmøde. | Mødebooking | `MIN_DAYS_BEFORE_APPLICATION`, `earliest_meeting_date()`, `meeting_choices()` |
| Sagsbehandler | Medarbejderen, der er ansvarlig for sagen. Foreslås ud fra den laveste resterende estimerede belastning. | Sagsstyring | `caseworker`, `suggest_caseworker()`; `GET /sagsbehandlere` |
| Ansøgning (trin 3) | Ansøgerens materiale til vurdering. Modtagelsesdatoen registreres automatisk. | Ansøgningshåndtering | status `awaiting_application`; `POST /sager/{id}/ansoegning`; hændelse `application_received`; `application_date` |
| Teknisk validering (trin 4) | Kontrol af, om materialet opfylder de formelle krav, før den faglige vurdering. | Sagsstyring | status `ready_for_validation`; `POST /sager/{id}/validering`; hændelse `validation_approved` |
| Supplering | Anmodning om manglende materiale, som sender sagen tilbage til ansøgningstrinnet. Fristen løber fortsat. | Sagsstyring | status `awaiting_supplement`; hændelse `supplement_requested` |
| Vurdering (trin 5) | Sagsbehandlerens vurdering af, om materialet er tilstrækkeligt til rådsmødet. | Sagsstyring | status `under_assessment`; `POST /sager/{id}/vurdering`; hændelse `assessment_approved` |
| Klar til rådsmøde (trin 6) | Sagen er færdigbehandlet i sekretariatet og afventer rådsmødet. | Sagsstyring | status `ready_for_meeting` |
| Status | Sagens aktuelle tilstand. Kun foruddefinerede overgange er tilladt. | Sagsstyring | `status`, `TRANSITIONS`, `next_status()` |
| Næste aktivitet og frist | Den handling, sagen afventer, og datoen for den. Fristen er ansøgningsdagen, indtil ansøgningen er modtaget, og derefter rådsmødet. En passeret frist markeres som overskredet uden at ændre status. | Sagsstyring | `next_activity`, `deadline`, `overdue` |
| Hændelse | Registrering af en forretningsmæssig begivenhed i sagens historik. | Sagsstyring | `Event` (tabel `events`), `event_type`; `GET /sager/{id}/historik` |
| Outbox | Kø af hændelser, der afventer journalisering. Gemmes i samme transaktion som sagen. | Journalisering | `Outbox` (tabel `outbox`), `delivery_status`, `attempts` |
| Journalisering | Arkivering af sagens hændelser i GetOrganized. Opgives efter tre mislykkede forsøg. | Journalisering | `process_outbox()`, `journalize()`, `journal_reference` |
| Ressourceestimat | Skøn over sagens samlede og resterende sagsbehandlertimer, fordelt på uger. | Sagsprognose | `ResourceEstimationService`; `estimated_hours`, `remaining_hours`, `weekly_hours`; `GET /sager/{id}/estimat` |
| Fase | Trinnets andel af sagens timer, som bestemmer, hvor meget arbejde der resterer. | Sagsprognose | `PHASES`, `CURRENT_PHASE`, `phase` |
| Foreløbigt estimat | Estimat, hvor sundhedsøkonomisk model og andet fagudvalgsmøde endnu ikke er registreret og erstattes af gennemsnit fra træningsdata. | Sagsprognose | `preliminary`; `health_economic_model`, `expert_committee_meeting_2` |

## Konventioner

- Koden bruger engelske navne i snake_case, brugerfladen danske tekster, og API'et danske URL'er fra kontrakten (`/sager`, `/raadsmoeder`, `/sagsbehandlere`).
- Case er sagen, request er anmodningen, application er ansøgningen og assessment er vurderingen.
- `application_date` sættes automatisk, når ansøgningen registreres, fordi det er ansøgeren og ikke Medicinrådet, der sender den. `application_day` er derimod den faste ansøgningsdag (dag 0) 18 uger før rådsmødet.
- Supplering stopper ikke uret: fristen er fortsat rådsmødet, og hver supplering tæller med i ressourceestimatet.

## Navne uden for MVP'en

Begreberne nedenfor er en del af Medicinrådets proces, men ligger uden for MVP'ens afgrænsning. Navnene er reserveret, så en senere udvidelse bruger samme sprog.

| Begreb | Reserveret navn |
|---|---|
| Fagudvalg | `expert_committee` |
| 1. og 2. fagudvalgsmøde | `expert_committee_meeting_1`, `expert_committee_meeting_2` (det andet bruges allerede som forklarende variabel i estimatet) |
| Sundhedsøkonomisk model | `health_economic_model` (bruges allerede som forklarende variabel i estimatet) |
| Anbefalingsmøde | `recommendation_meeting` |
| Møde med Amgros | `amgros_meeting` |
