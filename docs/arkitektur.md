# Arkitektur og kodegennemgang

Dette dokument forklarer hele løsningen: hvilke lag der findes, hvad hver fil gør, hvordan et klik bevæger sig gennem systemet, og hvordan man selv tester det. Det er skrevet, så man kan bruge det som forberedelse til den mundtlige eksamen.

Se også:
- [ubiquitous-language.md](ubiquitous-language.md) for de fælles navne
- [power-bi.md](power-bi.md) for de fake sager, ressource-ML og Power BI-dashboardet

---

## 1. Hvad løsningen gør

En koordinator i Medicinrådets sekretariat skal kunne følge en sag fra en anmodning i ansøgerportalen til et tilknyttet rådsmøde. Løsningen viser for hver sag:

- **status**, fx "Afventer ansøgning"
- **næste aktivitet**, fx "Validér materiale"
- **frist**: ansøgningsdagen, mens sagen venter på ansøgningen, og derefter rådsmødet
- **historik**, dvs. alle hændelser på sagen

Hver ændring af en sag bliver også lagt i en **outbox**, så en worker bagefter kan journalisere den i GetOrganized.

Ved siden af webappen ligger et **Power BI-dashboard**. Det bruger en ML-model til at forudsige, hvor mange timer de åbne sager vil kræve, og sammenligner det med kapaciteten pr. person. Afdelingerne vises med antal sager og overskredne frister pr. fagudvalg. Se [power-bi.md](power-bi.md).

---

## 2. Lagene og hvordan de hænger sammen

```mermaid
flowchart TD
    FE[Frontend<br>index.html, opret.html] -->|HTTP + JSON| API[FastAPI<br>main.py, api/routes.py]
    PORTAL[Simuleret ansøgerportal] -->|HTTP + JSON| API
    API -->|kalder funktion| SVC[Service<br>service.py]
    SVC -->|spørger om regler| DOM[Domæne<br>case.py, timeline.py]
    SVC -->|læs og gem| REPO[Repository<br>repository.py]
    REPO --> DB[(PostgreSQL<br>cases, meetings, events, outbox)]
    DB --> OUT[Outbox-rækker]
    OUT -->|fetch_pending_outbox| W[Worker<br>worker.py]
    W -->|journalize| GO[Simuleret GetOrganized]
    CSV[analyse/data/*.csv<br>fake sager + forecast] --> PBI[Power BI-dashboard]
```

**Hvorfor lag?** Hvert lag har ét ansvar, og et lag kalder kun laget under sig:

| Lag | Ansvar | Kender til database? | Kender til HTTP? |
|---|---|---|---|
| Frontend | Viser data og sender klik til API'et | Nej | Ja |
| API (FastAPI) | Modtager HTTP, tjekker input, laver fejl om til statuskoder | Nej | Ja |
| Service | Koordinerer én handling fra start til slut | Via repository | Nej |
| Domæne | Forretningsreglerne: lovlige statusskift og frister | Nej | Nej |
| Repository | Al læsning og skrivning i databasen | Ja | Nej |

Domænet er ren Python. Derfor kan reglerne testes på et splitsekund uden database og API (`tests/test_domain.py`). Det er idéen i **DDD** (Domain-Driven Design): reglerne om sagen ligger samlet ét sted og bruger de samme navne som fagfolkene (ubiquitous language).

**API-first** betyder, at frontend og backend blev bygget parallelt efter samme aftalte kontrakt (URL'er, funktionsnavne og JSON-felter). Derfor kunne hver halvdel udvikles og testes, før den anden var færdig.

---

## 3. Eksempel: ét klik hele vejen igennem

Koordinatoren trykker **"Godkend materiale"** på sag 1.

1. **Frontend** (`app.js`) sender `POST http://localhost:8000/sager/1/validering` med body `{"approved": true}`.
2. **API** (`api/routes.py`) validerer body med Pydantic og kalder `service.validate_application(1, True)`.
3. **Service** (`service.py`) åbner en databaseforbindelse og henter sagen med `repository.get_case(db, 1)`.
4. Service spørger **domænet** (`case.py`): hvilken hændelse er det? `validation_event(True)` giver `"validation_approved"`.
5. Domænet tjekker overgangen: `next_status("ready_for_validation", "validation_approved")` giver `"under_assessment"`. Er sagen i en anden status, rejses `ValueError`, og intet gemmes.
6. Service spørger **timeline.py** om næste aktivitet ("Vurdér materiale") og frist (rådsmødets dato, fordi ansøgningen er modtaget).
7. **Repository** (`save_change`) gemmer sagen, én hændelse og én outbox-række og committer dem samlet.
8. Service returnerer sagen som en dict. API'et sender den som JSON med status 200. Frontend tegner siden igen.
9. Lidt senere henter **workeren** outbox-rækken (`fetch_pending_outbox`), kalder GetOrganized og registrerer resultatet (`record_delivery`).

---

## 4. Filerne én for én

### 4.1 Domæne (`app/domain/`)

#### `case.py`: statusovergange

Forløbet har **6 trin**: 1 Anmodning, 2 Processpor (rådsmøde og sagsbehandler tildeles), 3 Ansøgning, 4 Teknisk validering, 5 Vurdering (sagsbehandleren vurderer, om materialet er tilstrækkeligt til rådsmødet) og 6 Rådsmøde.

- `STATUSES` er listen over de seks statusser i forløbets rækkefølge.
- `START_STATUS` og `START_EVENT` angiver, at en ny sag (trin 1) starter i `awaiting_plan` og får hændelsen `request_received`.
- `TRANSITIONS` er en ordbog med alle **lovlige** overgange: `(nuværende status, hændelse) -> ny status`. Det, der ikke står her, er ulovligt.
- `next_status(status, event_type)` slår op i ordbogen. Findes overgangen ikke, rejses `ValueError`, som API'et laver om til **409 Conflict**.
- `validation_event(approved)` oversætter teknisk validering: `True` giver `validation_approved`, og `False` giver `supplement_requested`.
- `assessment_event(approved)` gør det samme for vurderingen (trin 5): `True` giver `assessment_approved`, og `False` giver `supplement_requested`.
- `CASEWORKERS` er sagsbehandlerne (gruppens navne som testpersoner). `suggest_caseworker(load)` foreslår den med **lavest belastning**, dvs. færrest resterende estimerede timer fra ML-modellen.
- `estimation.py` er **ResourceEstimationService** (domain service): beregner sagens timer ud fra ML-modellens koefficienter i `estimation_model.json` (antal suppleringer, sundhedsøkonomisk model, andet fagudvalgsmøde). Ukendte oplysninger erstattes af deres andel i træningsdata, og estimatet markeres som foreløbigt. `remaining()` giver den del, der er tilbage i sagens status, efter en fast trinfordeling (gruppens antagelse: processpor 5 %, ansøgning 5 %, teknisk validering 10 %, vurdering 70 %, rådsmøde 10 %). `weekly_plan()` lægger de resterende timer i kalenderuger regnet baglæns fra rådsmødet: vurderingen ligger i de sidste 90 dage og stiger frem mod mødet. Fordelingen er et planlægningsgrundlag, ikke en præcis forudsigelse, fordi hver sag afhænger af sagsbehandleren, fagudvalget og sagen selv.

| Fra | Hændelse | Til |
|---|---|---|
| (ny sag, trin 1) | request_received | awaiting_plan |
| awaiting_plan | meeting_assigned (trin 2) | awaiting_application |
| awaiting_application | application_received (trin 3) | ready_for_validation |
| awaiting_supplement | application_received | ready_for_validation |
| ready_for_validation | supplement_requested (trin 4) | awaiting_supplement |
| ready_for_validation | validation_approved (trin 4) | under_assessment (trin 5) |
| under_assessment | assessment_approved (trin 5) | ready_for_meeting (trin 6) |
| under_assessment | supplement_requested (trin 5) | awaiting_supplement |

**Hvorfor en tabel og ikke en masse `if`-sætninger?** Tabellen kan læses som kontraktens tabel. En ny regel er én ny linje, og testen kan automatisk finde alle ulovlige kombinationer.

#### `timeline.py`: næste aktivitet, frist, ansøgningsdag, 90-dages-reglen og kalenderen

- `NEXT_ACTIVITY` er en ordbog fra status til dansk tekst.
- `next_activity(status)` returnerer teksten.
- `application_day(council_meeting_date)`: hvert rådsmøde har en **fast ansøgningsdag (dag 0) 18 uger før**. Man kan ikke ansøge en tilfældig dag. Alle ansøgninger fra ansøgningsdagen tages op på mødet. Fx har mødet 20. januar 2027 ansøgningsdag 16. september 2026.
- `deadline(status, council_meeting_date)`: i `awaiting_plan` er der intet møde og ingen frist (`None`). I `awaiting_application` er fristen ansøgningsdagen. Derefter er fristen rådsmødet.
- **Processen:** I anmodningen skriver ansøgeren en **ønsket dag 0** (`requested_day`). Ansøgeren vælger ikke selv rådsmødet. Medicinrådet retter den ønskede dag til, så den rammer et rådsmøde, og så er ansøgningsdagen (18 uger før) fristen for ansøgningen. Fra dag 0 kører de 18 uger frem til rådsmødet.
- `earliest_meeting_date(request_date)`: anmodningen skal komme **mindst 90 dage (3 måneder) før ansøgningsdagen**, så det tidligste møde er anmodningsdatoen + 90 dage + 18 uger.
- `assign_meeting_date(request_date, requested_day, meeting_dates)` finder det rådsmøde, hvis ansøgningsdag ligger **tættest på den ønskede dag 0**, blandt de møder, der overholder 90-dages-reglen. Fx giver anmodning 15. oktober 2026 og ønsket dag 0 15. januar 2027 mødet 19. maj 2027 (ansøgningsdag 13. januar). Er der intet muligt møde i kalenderen, rejses `ValueError` (409).
- `meeting_choices(request_date, requested_day, meeting_dates)` giver de møder, koordinatoren kan vælge i trin 2: **forslaget** fra `assign_meeting_date` og de **næste 3 møder** efter det (`LATER_CHOICES`). Da alle ligger efter forslaget, overholder de også 90-dages-reglen. Systemet foreslår altså, men koordinatoren bestemmer.
- `default_requested_day(request_date)`: uden ønsket dag 0 bruges den tidligste (anmodning + 90 dage). En ønsket dag 0 tidligere end det afvises ved oprettelsen med `ValueError` (409), og Opret sag-siden tillader ikke at vælge den.
- `council_meetings(year)` laver årets rådsmøder: 3. onsdag i hver måned, intet i juli og et ekstra møde 1. onsdag i september (12 møder om året; 2026 og 2027 indlæses, så demoen også har passerede møder. Det første i 2027 er 20. januar).
- `is_overdue(deadline_date, today)` er `True`, hvis fristen er passeret. Den **ændrer ikke status**. Servicelaget lægger resultatet i feltet `overdue` på sagen, så webappen kan markere en overskreden frist med rødt.

### 4.2 Database (`app/database/`)

#### `models.py`: tabellerne

| Tabel | Kolonner | Bemærkning |
|---|---|---|
| `meetings` | meeting_id (PK), council_meeting_date | Rådsmøder |
| `cases` | case_id (PK), reference (unik), applicant, medicine, request_date, requested_day, application_date, status, next_activity, deadline, meeting_id (FK) | `request_date` = anmodningsdato, `requested_day` = ønsket dag 0, `application_date` = dagen ansøgningen blev modtaget |
| `events` | event_id (PK), case_id (FK), event_type, created_at (UTC) | Historikken |
| `outbox` | event_id (PK og FK), delivery_status, attempts, journal_reference | Det, workeren skal journalisere |

- **PK** (primærnøgle) er rækkens unikke id. **FK** (fremmednøgle) peger på en række i en anden tabel.
- `Base = declarative_base()` er fælles forælder. `Base.metadata.create_all()` opretter alle tabeller.
- Vi gemmer `next_activity` og `deadline` på sagen, så de ikke skal regnes ud ved hver visning.

#### `repository.py`: al kontakt med databasen

**Opsætning**
- `DATABASE_URL` læses fra en miljøvariabel. I Docker peger den på PostgreSQL. Uden variablen bruges en lokal SQLite-fil, så man kan teste i VS Code uden Docker.
- `engine` er forbindelsen til databasen.
- `init_db()` opretter tabellerne og indlæser **rådsmøderne for 2026 og 2027** fra domænets kalender (møde-id 1-12 er 2026, 13-24 er 2027). `GET /raadsmoeder` returnerer også mødets `application_day`. Den skal kaldes én gang ved opstart. Er tabellerne fra en ældre version, så nulstil med `docker compose down -v`.
- `new_session()` åbner en ny "samtale" med databasen. Den bruges med `with`, så den altid lukkes. Lukkes den uden `commit()`, rulles alt tilbage.

**Læsning**
- `get_case`, `get_meeting` henter én række og rejser `KeyError`, hvis den ikke findes. Det giver **404** i API'et.
- `reference_exists` tjekker for dubletter.
- `list_cases`, `list_meetings` (sorteret efter dato) og `list_events` (sorteret efter event_id, ældste først).

**Skrivning: outbox-mønstret**
- `save_change(db, case, event_type)` gemmer **tre ting i én transaktion**: sagen, én hændelse og én outbox-række (`pending`, 0 forsøg, ingen journalreference).
- `flush()` sender ændringerne til databasen, så vi får id'er (case_id, event_id). Først `commit()` gør dem permanente.
- Fejler noget før `commit()`, bliver **alle tre** rullet tilbage. Testen `test_fejl_foer_commit_ruller_alt_tilbage` viser det.
- Kolonnen `reference` er UNIQUE. Hvis to oprettelser med samme reference kommer samtidig og begge når forbi tjekket i service, afviser databasen den ene. `save_change` fanger fejlen (`IntegrityError`) og laver den om til `ValueError("Referencen findes allerede")`, altså 409.

**Hvorfor outbox?** Hvis vi kaldte GetOrganized direkte, mens sagen blev gemt, kunne to ting gå galt. Sagen kunne blive gemt, mens journaliseringen fejlede, eller omvendt. Med outbox gemmes "der skal journaliseres" i samme transaktion som ændringen. Derfor bliver intet glemt, og en worker kan prøve igen, hvis GetOrganized er nede. En gemt sag og en journaliseret hændelse er altså to særskilte ting.

**Til workeren**
- `fetch_pending_outbox()` returnerer alle hændelser, der stadig er `pending`.
- `record_delivery(event_id, journal_reference=None)` registrerer ét forsøg. Med en journalreference sættes `sent`. Uden reference er det en fejl, og efter **tredje** fejl sættes `failed`. Forsøgene tælles altid. Sagens status ændres aldrig. En ukendt hændelse giver `KeyError`, og en levering der allerede er `sent` eller `failed`, giver `ValueError`, så en afsluttet levering ikke kan overskrives.

**Fra række til JSON**
- `case_to_dict`, `meeting_to_dict` og `event_to_dict` laver databaserækker om til dicts med præcis kontraktens feltnavne. Datoer bliver til `"YYYY-MM-DD"`, og tidspunkter bliver til `"YYYY-MM-DDTHH:MM:SSZ"`, hvor Z betyder UTC.

### 4.3 Service (`app/service.py`)

Service er "dirigenten". Hver funktion svarer til ét HTTP-kald i kontrakten.

| HTTP | Funktion | Hvad sker der |
|---|---|---|
| POST /sager | `create_case(reference, applicant, medicine, request_date, requested_day)` | Trin 1. Trimmer tekst, afviser tomme felter og dubletter, opretter sagen i `awaiting_plan`. Uden `request_date` bruges dags dato, uden `requested_day` den tidligste dag 0 |
| GET /sager | `list_cases()` | Alle sager, `[]` hvis der ingen er |
| GET /sager/{id} | `get_case(case_id)` | Én sag |
| POST /sager/{id}/ansoegning | `receive_application(case_id)` | Trin 3. Ansøgning eller supplement modtaget. Første gang sættes `application_date` til dags dato |
| POST /sager/{id}/validering | `validate_application(case_id, approved)` | Trin 4. Godkend eller afvis materialet |
| POST /sager/{id}/vurdering | `assess_application(case_id, approved)` | Trin 5. Sagsbehandleren vurderer, om materialet er tilstrækkeligt til rådsmødet (ellers supplement) |
| GET /sagsbehandlere | `list_caseworkers()` | Hver sagsbehandler med antal sager, resterende estimerede timer og timer de næste 4 uger (`hours_next_weeks`); `suggested` = færrest resterende timer |
| GET /sager/{id}/estimat | `estimate_case(case_id)` | ML-estimatet for sagen: suppleringer, estimerede timer, resterende timer, sagens trin (`phase`), timer pr. uge (`weekly_hours`) og `preliminary` |
| GET /raadsmoeder | `list_meetings()` | Alle rådsmøder |
| GET /sager/{id}/raadsmoeder | `meeting_choices(case_id)` | Trin 2. Forslaget (`suggested: true`) og de næste 3 møder, som koordinatoren kan vælge |
| POST /sager/{id}/raadsmoede | `assign_meeting(case_id, meeting_id=None, caseworker=None)` | Trin 2. Valgfri body `{"meeting_id": 18, "caseworker": "Mie"}`. Uden sagsbehandler vælges den med færrest resterende estimerede timer. Uden den tildeles forslaget (mødet nærmest ønsket dag 0). Et møde uden for valgmulighederne giver 409. Fristen bliver ansøgningsdagen |
| GET /sager/{id}/historik | `get_history(case_id)` | Sagens hændelser, ældste først |

Hjælpefunktioner:
- `_text()` trimmer tekst og kræver, at der er noget tilbage.
- `_out()` gør sagen til et svar og tilføjer `overdue`.
- `_change()` er fælles for alle statusskift. Den tjekker reglen, sætter næste aktivitet og frist ud fra status og gemmer. Fordi alle tre skift går gennem samme funktion, gemmes de altid på samme måde.

**Fejlregel:** `KeyError` betyder ukendt sag eller møde og giver 404. `ValueError` betyder dublet eller ulovlig overgang og giver 409. API'et oversætter dem. Et afvist kald ændrer hverken sagen eller skaber hændelser, fordi fejlen sker før `commit()`.

### 4.4 ML og Power BI (`analyse/`)

ML'en forudsiger **ressourcebehov**: hvor mange timer hver åben sag vil kræve. `capacity.py` lægger timerne sammen pr. person og sammenligner med de timer, der er til rådighed (belastning i %).

- `generate_data.py` laver 5 testsagsbehandlere (gruppens fornavne) med 1-6 fake sager hver, fordelt på afdelingerne Kræft og Kronisk med 5 fagudvalg hver. Afsluttede sager har kendt timeforbrug (`actual_hours`), åbne sager har ikke.
- `train_model.py` træner en **lineær regression** på de afsluttede sager med tre features (`supplements`, `health_economic_model`, `expert_committee_meeting_2`). Den udskriver den gennemsnitlige fejl (MAE, ca. 5 timer) og hvor mange timer hver feature koster. Til sidst skriver den `forecast.csv` med forventede timer for de åbne sager og gemmer koefficienterne i `app/domain/estimation_model.json`, som appen bruger gennem ResourceEstimationService.
- `capacity.py` beregner belastningen nu pr. person (`employee_load.csv`). Afdelingsfanerne i Power BI viser kun antal sager og overskredne frister pr. fagudvalg, ingen timer.
- CSV-filerne i `analyse/data/` indlæses i Power BI.

Hele forklaringen, inklusive hvordan dashboardet bygges, står i [power-bi.md](power-bi.md).

**Hvorfor ikke i webappen?** Webappen er til at behandle én sag. Planlægning af ressourcer på tværs af afdelinger er en analyseopgave, og den passer bedre i Power BI. Webappen bliver samtidig mindre.

### 4.5 Frontend (`frontend/`)

- `index.html` har en **topbar** (Sagsoverblik og Ansøgerportal i midten, API-status og **+** for at oprette en testsag til højre) og **fire nøgletal** øverst (samme regler som de fire tal i Power BI; klik på et tal filtrerer tabellen), tabellen med alle sager og søgefelt, og sagsdetaljer med **procestrin**, næste aktivitet/frist/rådsmøde, knapperne og historikken som tidslinje.
- `opret.html` og `opret.js` (knappen **+** i topbaren) er en side for sig til at oprette testsager (reference, ansøger, lægemiddel, anmodningsdato og ønsket dag 0). Den sender `POST /sager` og går til sagsoverblikket med den nye sag åben (`index.html?sag=7`). Normalt kommer anmodningen fra ansøgerportalen.
- `ansoegerportal.html` er en **mockup uden funktioner** af ansøgerportalen set fra lægemiddelvirksomhedens side: virksomhedens egne sager med de seks trin, opgaver med frist (upload ansøgning, svar på supplement), ny anmodning, beskeder og upload. Siden kalder ikke API'et, data er fiktive, og alle knapper er slået fra. Den viser, hvordan løsningen kan udvides: anmodningen kunne sendes til `POST /sager`, upload til `POST /sager/{id}/ansoegning`, og status kunne hentes fra `GET /sager/{id}` filtreret på virksomheden (kræver login og roller).
- `style.css` er styling uden frameworks i Power BI-dashboardets farver (mørkegrøn, lys grågrøn og rød kun til overskredne frister).
- `app.js`:
  - `api(path, method, body)` er ét sted til alle kald. Ved fejl vises en dansk besked: 404 "findes ikke", 409 serverens egen tekst, 422 "Udfyld felterne korrekt" og "Kan ikke få kontakt til API'et", hvis serveren ikke svarer.
  - `loadCases()` henter `GET /sager`, beregner nøgletallene og tegner tabellen. Overskredne frister (feltet `overdue`) vises med rødt.
  - I trin 2 vises en **liste med rådsmødedatoer** (fra `GET /sager/{id}/raadsmoeder`), en **liste med sagsbehandlere** med antal sager og resterende timer (fra `GET /sagsbehandlere`) og knappen **Tildel rådsmøde**. Forslagene (mødet nærmest ønsket dag 0 og sagsbehandleren med færrest resterende estimerede timer) er valgt på forhånd. Passer de ikke, vælger koordinatoren noget andet.
  - I trin 5 er der knapperne **Tilstrækkeligt til rådsmødet** og **Bed om supplement**.
  - Tabellen og sagsdetaljerne viser sagsbehandleren.
  - `showCase(id)` henter sag og historik, tegner procestrinnene med `renderSteps()` og viser **kun de knapper, som status tillader**. Har brugeren klikket på en anden sag, mens svarene var undervejs, stopper funktionen, så den gamle sag aldrig overskriver den nye.
  - `STATUS_TEXT` og `EVENT_TEXT` oversætter de engelske navne fra koden til danske tekster.
  - `textContent` bruges i stedet for `innerHTML`, så tekst fra brugeren aldrig kan køre som kode (beskyttelse mod XSS).

### 4.6 Tests (`tests/`)

| Fil | Tester | Database? |
|---|---|---|
| `test_domain.py` | Hele forløbet, alle ulovlige overgange (automatisk fundet), næste aktivitet og frist for alle seks statusser, overskredet frist | Nej |
| `test_api.py` | Alle endpoints via HTTP: 201/404/409/422, hele forløbet og workerens retry og `failed` | Ja |
| `test_service.py` | Opret og hent, trimning, dublet (409), ukendt sag (404), rollback, **hele accepttesten** inkl. workerens fejl og genforsøg, tre fejl giver `failed`, afviste leveringer | Ja |

Hver test i `test_service.py` får sin egen midlertidige SQLite-fil (pytests `tmp_path`). Testene kan derfor aldrig slette data i den database, som `DATABASE_URL` peger på, og de påvirker ikke hinanden.

### 4.7 Docker

- `Dockerfile` bygger ét image med Python 3.12. Det installerer pakkerne, og kopierer koden. ML-modellen trænes ikke i imaget. Appen bruger kun de gemte koefficienter, så scikit-learn ikke er med. Som standard starter det API'et på port 8000.
- `compose.yaml` starter fire containere:
  - `db`: PostgreSQL 16 på port 5432 med en healthcheck, så de andre venter, til databasen er klar.
  - `api`: FastAPI på port 8000.
  - `worker`: samme image, men kører `python -m app.worker`.
  - `frontend`: nginx, der serverer mappen `frontend/` på port 3000.
- Brugernavn og adgangskode kan sættes i en lokal `.env`-fil, som ikke committes.
- `.dockerignore` holder `.venv`, `.env`, databaser og genererede filer ude af imaget.
- Databasens filer ligger i det navngivne volumen `pgdata`, så data overlever en genstart. `docker compose down -v` sletter dem.
- Portene er bundet til `127.0.0.1`, så kun ens egen computer kan nå dem.

---

## 5. Accepttesten trin for trin

| Trin | Kald | Forventet |
|---|---|---|
| 1 | Opret EMS001 med anmodningsdato 2026-10-15 og ønsket dag 0 2027-01-15 | 201, status `awaiting_plan` |
| 1 | Opret EMS001 igen | 409 "Referencen findes allerede", stadig én sag |
| 2 | Registrér ansøgning før processpor | 409, intet ændres |
| 2 | Tildel rådsmøde | møde 17 (19. maj 2027), `awaiting_application`, frist = ansøgningsdag 2027-01-13 |
| 3 | Registrér ansøgning | `ready_for_validation`, ansøgningsdato = i dag, frist = rådsmøde 2027-05-19 |
| 4 | Valider med approved=false | `awaiting_supplement` |
| 4 | Valider med approved=true direkte | 409, intet ændres |
| 3-4 | Registrér supplement og valider med approved=true | `under_assessment` (trin 5) |
| 5 | Vurdér materialet tilstrækkeligt | `ready_for_meeting` (trin 6) |
| - | Hent historik | 7 hændelser |
| - | Én leveringsfejl og ét vellykket forsøg | 2 forsøg, `sent`, én journalreference |

Ligger det møde, der er tættest på den ønskede dag 0, under 90 dage efter anmodningen, tildeles det næste møde (`test_raadsmoede_overholder_90_dages_reglen`). En sag med anmodning 1. august 2026 og ønsket dag 0 10. november 2026 får møde 15 (17. marts 2027, ansøgningsdag 11. november 2026) og `overdue = true`, fordi ansøgningen ikke er kommet (`test_passeret_ansoegningsdag_giver_overskredet_frist`).

Alle trin køres automatisk i `test_accepttesten` i `tests/test_service.py`.

---

## 6. Sådan kører og tester man det (Windows, VS Code)

Åbn mappen `medicinraadet` i VS Code og åbn en terminal (PowerShell).

**Første gang:**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

**Kør alle tests** (bruger SQLite, ingen Docker nødvendig):
```powershell
pytest -v
```

**Lav data og træn ML-modellen lokalt (til Power BI):**
```powershell
pip install -r analyse/requirements.txt
python analyse/generate_data.py
python analyse/train_model.py
python analyse/capacity.py
```

**Start hele løsningen:**
```powershell
docker compose up --build
```
Derefter: frontend på http://localhost:3000, API på http://localhost:8000 og Swagger på http://localhost:8000/docs.

**Vis retry under demoen (GetOrganized "nede"):**
```powershell
$env:GETORGANIZED_FAIL=1; docker compose up -d worker
docker compose logs -f worker      # 3 forsøg, derefter status failed
$env:GETORGANIZED_FAIL=0; docker compose up -d worker
```

**Se databasen under demoen:**
```powershell
docker compose exec db psql -U medicinraadet -c "select * from outbox;"
```

---

## 7. Grænsefladen til API- og worker-delen

| Hvad | Hvordan |
|---|---|
| Opstart | `main.py` kalder `repository.init_db()` én gang ved start |
| CORS | API'et skal tillade origin `http://localhost:3000` |
| Fejl | `KeyError` → 404, `ValueError` → 409 |
| Worker henter | `repository.fetch_pending_outbox()` → liste af Event-dicts |
| Worker registrerer | `repository.record_delivery(event_id, journal_reference)` (uden reference = fejl) |

---

## 8. Spørgsmål man kan få til eksamen

**Hvorfor ligger reglerne i domænet og ikke i API'et?** Så de kan testes uden server og database, og så der kun er ét sted at ændre en regel.

**Hvad sker der, hvis databasen fejler midt i en gemning?** Intet bliver gemt. Sag, hændelse og outbox-række committes samlet, så en fejl ruller alle tre tilbage.

**Hvorfor ændrer en leveringsfejl ikke sagens status?** Journalisering er en teknisk opgave, der kan prøves igen. Sagens faglige forløb må ikke blokeres, fordi GetOrganized er nede.

**Hvorfor SQLite lokalt og PostgreSQL i Docker?** SQLAlchemy skjuler forskellen, så den samme kode virker på begge. SQLite gør det let at teste uden Docker. Hele forløbet er afprøvet på begge.

**Hvorfor lineær regression?** Svaret er et antal timer, altså et tal. Lineær regression er den simpleste model til at forudsige tal, og den kan forklares direkte: "hver supplering koster ca. 15 timer". Til en MVP er det vigtigere at vise hele kæden fra data til dashboard end at have den mest avancerede model.

**Er ML-modellen ikke cirkulær, når data er opdigtet?** Jo, delvist: de fake timer er lavet ud fra de samme tre forhold, som modellen lærer, så den genfinder vores egne antagelser. Formålet er at vise hele kæden fra data over model til beslutning. Med rigtige data fra sagssystemet ville samme kode lære de faktiske sammenhænge. Desuden kendes antal suppleringer først undervejs, så prognosen bliver bedre, jo længere sagen er nået.

**Hvorfor ligger dashboardet i Power BI?** Power BI er lavet til overblik på tværs af mange sager og kan filtreres pr. afdeling uden ekstra kode. Webappen holdes til det, den skal: at behandle én sag.

**Hvad sker der, hvis to koordinatorer ændrer samme sag samtidig?** Det håndterer MVP'en ikke. Begge kan læse samme status, før den ene gemmer. I produktion ville man låse rækken (`SELECT ... FOR UPDATE`). Vi har valgt det fra for at holde koden enkel, da demoen kun har én bruger.

**Hvad mangler før produktion?** Rækkelåsning ved samtidige ændringer, rigtige integrationer til ansøgerportalen og GetOrganized, login og roller, fulde 18-ugers frister med helligdage og clock-stop, medarbejder og timeregistrering på sagerne, så Power BI kan bruge rigtige data og automatisk udrulning.

### Demosager

Med `DEMO_DATA=1` (sat i `compose.yaml`) kalder `main.py` ved opstart `service.seed_demo_cases()`, som opretter **6 demosager** (EMS101-EMS106) fordelt på de 5 sagsbehandlere og på forskellige trin. Brian har 2, de andre 1, så man kan se, hvem der har flest. Sagerne oprettes kun, hvis de ikke findes i forvejen. Testene sætter ikke `DEMO_DATA` og starter derfor med en tom database. Den nye kolonne `caseworker` kræver en ny database: `docker compose down -v`.
