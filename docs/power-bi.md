# Power BI: dashboard over ressourcer

Dashboardet viser, hvor mange timer de åbne sager forventes at kræve, og sammenligner det med kapaciteten for hver medarbejder og afdeling. Så kan sekretariatet se, hvem der bliver overbelastet, før det sker.

Dashboardet ligger i Power BI og ikke i webappen. Webappen bruges til at behandle én sag ad gangen. Power BI bruges til overblik og planlægning.

---

## 1. Data: 100 fake sager

Alle data er opdigtede og laves af to scripts. Filerne ligger allerede i `analyse/data/`, så man kan gå direkte til trin 2.

```powershell
python analyse/generate_data.py
python analyse/train_model.py
```

| Fil | Indhold | Rækker |
|---|---|---|
| `employees.csv` | `employee_id`, `employee_name`, `department`, `capacity_hours` | 12 (3 i hver af 4 afdelinger) |
| `cases.csv` | `case_id`, `reference`, `applicant`, `medicine`, `department`, `employee_id`, `status`, `application_date`, `council_meeting_date`, `supplements`, `health_economic_model`, `expert_committee_meeting_2`, `actual_hours` | 100 |
| `forecast.csv` | `case_id`, `predicted_hours` | 65 (kun åbne sager) |

- **Afsluttede sager** (rådsmødet er overstået) har et kendt timeforbrug i `actual_hours`.
- **Åbne sager** har tom `actual_hours`. Deres timer forudsiges af modellen og står i `forecast.csv`.
- `capacity_hours` = 360 timer pr. medarbejder, svarende til 20 timer om ugen i en 18-ugers periode.
- Feltnavnene følger vores ubiquitous language, fx `health_economic_model` og `expert_committee_meeting_2`.

---

## 2. ML: forudsig ressourcebehov (`analyse/train_model.py`)

**Spørgsmål:** Hvor mange timer vil en åben sag kræve?

**Features (input)** er tre ting, man kender tidligt i sagen:

| Feature | Betydning |
|---|---|
| `supplements` | Antal gange ansøgningen er sendt retur til supplering |
| `health_economic_model` | Kræver sagen en sundhedsøkonomisk model (0/1) |
| `expert_committee_meeting_2` | Kræver sagen et andet fagudvalgsmøde (0/1) |

**Label (svar):** `actual_hours` = timeforbrug på de afsluttede sager.

**Model:** Lineær regression. Den finder et grundtal plus et antal timer pr. feature. Det er let at forklare:

```text
Grundtimer: 39
  +15 timer pr. supplements
  +37 timer pr. health_economic_model
  +27 timer pr. expert_committee_meeting_2
```

En sag med én supplering og sundhedsøkonomisk model forventes altså at tage ca. 39 + 15 + 37 = 91 timer.

**Evaluering:** Modellen trænes på 80 % af de afsluttede sager og testes på de sidste 20 %. Den gennemsnitlige fejl (MAE) er cirka 5 timer pr. sag.

**Ærlig begrænsning:** Data er opdigtet ud fra vores egne antagelser, så modellen finder bare vores egen formel igen. Pointen er at vise hele kæden fra data til model, forudsigelse og dashboard. Med rigtige timeregistreringer fra Medicinrådet kunne samme script trænes på virkelige data.

---

## 3. Åbn det færdige dashboard

Dashboardet ligger klar som et Power BI-projekt i `powerbi/`.

1. Dobbeltklik på `powerbi/Medicinraadet.pbip`, så åbner Power BI Desktop det.
2. Klik **Opdater** (eller "Refresh now" i den gule bjælke), så hentes de tre CSV-filer.

Projektet indeholder datamodellen (tabeller, relationer og målinger) og rapportsiden "Ressourcer" med fire nøgletal, to søjlediagrammer, en afdelingsfilter og en tabel over åbne sager.

**Ligger projektet et andet sted?** Stien til CSV-filerne står i parameteren `DataFolder`. Ret den under **Transformér data → Administrer parametre**, så den peger på din `analyse\data\`-mappe (husk `\` til sidst).

**Hvorfor .pbip og ikke .pbix?** En `.pbip` er tekstfiler (JSON), så Git kan vise ændringerne. En `.pbix` er én binær fil, som Git ikke kan læse.

Afsnit 4 forklarer, hvordan man bygger det samme selv fra bunden, hvis man vil vise det til eksamen.

## 4. Byg dashboardet selv i Power BI Desktop

### 4.1 Hent data
1. **Hent data → Tekst/CSV** og vælg `analyse/data/employees.csv`. Klik **Indlæs**.
2. Gentag for `cases.csv` og `forecast.csv`.
3. Tjek datatyper under **Transformér data**: `application_date` og `council_meeting_date` skal være *Dato*, og alle tal skal være *Heltal*. Tomme `actual_hours` er normale.

### 4.2 Relationer (Modelvisning)
| Fra | Til | Type |
|---|---|---|
| `cases[employee_id]` | `employees[employee_id]` | Mange-til-én |
| `forecast[case_id]` | `cases[case_id]` | Én-til-én |

Brug altid `employees[department]` og `employees[employee_name]` til at gruppere. Så passer kapaciteten, fordi den ligger i employees-tabellen.

### 4.3 Målinger (DAX)
Opret dem med **Ny måling**:

```DAX
Forventede timer = SUM(forecast[predicted_hours])
Kapacitet = SUM(employees[capacity_hours])
Belastning = DIVIDE([Forventede timer], [Kapacitet])
Åbne sager = COUNTROWS(forecast)
Brugte timer = SUM(cases[actual_hours])
```

Formatér `Belastning` som procent.

### 4.4 Visuals
1. **Fire kort** øverst: Åbne sager, Forventede timer, Kapacitet og Belastning.
2. **Grupperet søjlediagram pr. medarbejder:** akse `employees[employee_name]`, værdier `Forventede timer` og `Kapacitet`.
3. **Grupperet søjlediagram pr. afdeling:** akse `employees[department]`, værdier `Forventede timer` og `Kapacitet`.
4. **Tabel med åbne sager:** `cases[reference]`, `cases[status]`, `employees[employee_name]` og `forecast[predicted_hours]`.
5. **Udsnitsværktøj (slicer):** `employees[department]`.
6. **Betinget formatering:** farv `Belastning` rød over 100 %.

### 4.5 Det burde du se
| Tal | Værdi |
|---|---|
| Åbne sager | 65 |
| Forventede timer | 5.110 |
| Kapacitet | 4.320 |
| Belastning | ca. 118 % |
| Mest belastede afdeling | Neurologi: 1.750 timer mod 1.080 i kapacitet (ca. 162 %) |

Konklusionen til eksamen kunne være, at Neurologi bør have flere medarbejdere eller have sager flyttet, før fristerne skrider.

---

## 5. Opdatér data
Kør de to scripts igen, og tryk **Opdater** i Power BI. Da `random.seed(42)` og en fast dato bruges, giver scripts altid de samme filer.

## 6. Forbindelse til den rigtige database (senere)
I dag bruger Power BI de fake CSV-filer. Webappens PostgreSQL har endnu ingen medarbejder eller timer på sagerne. Vil man koble Power BI på den rigtige database, skal sagen have en tildelt medarbejder, og det kræver en udvidelse af den fælles kontrakt.
