# Power BI: Sags- og mødeoverblik

Power BI-dashboardet giver Medicinrådets sekretariat et samlet overblik over sagerne i 18-ugers processen. Koordinatoren kan se, hvilke sager der afventer materiale, har overskredet en registreret frist eller er klar til at få tilknyttet et rådsmøde. Ved at vælge et procestrin eller en mødedato kan brugeren gå fra den samlede fordeling til de berørte sager og deres næste aktivitet. Dashboardet understøtter dermed forberedelsen af planlægningsmøder og den daglige opfølgning, mens selve sagsbehandlingen foregår i webapplikationen.

Siden besvarer to spørgsmål før et planlægningsmøde:

1. Hvilke sager skal vi følge op på i dag?
2. Hvilke sager mangler vi at finde et rådsmøde til?

Alle data er syntetiske (fake).

## 1. Åbn dashboardet

1. Dobbeltklik på `powerbi/Medicinraadet.pbip`, så åbner Power BI Desktop det.
2. Klik **Opdater** (eller "Refresh now" i den gule bjælke), så indlæses CSV-filerne.

Ligger projektet et andet sted end på den maskine, det blev lavet på? Stien til CSV-filerne står i parameteren `DataFolder`. Ret den under **Transformér data → Administrer parametre**, så den peger på din `analyse\data\`-mappe (husk `\` til sidst).

`.pbip` er tekstfiler (JSON), så Git kan vise ændringerne. En `.pbix` er én binær fil, som Git ikke kan læse.

## 2. Data (`analyse/generate_data.py`)

```
python analyse/generate_data.py
```

| Fil | Indhold |
|---|---|
| `cases.csv` | 100 sager med de samme felter som webappen: reference, ansøger, lægemiddel, `status`, næste aktivitet, frist (`deadline`) og `meeting_id`. Desuden sagsbehandler, afdeling og tre oplysninger til ML. |
| `meetings.csv` | 9 rådsmøder. Møde 7 (21. maj 2027) er det samme som i webappen. Det sidste møde har ingen sager endnu, så man kan se et møde med 0 sager. |
| `employees.csv` | 12 sagsbehandlere, 3 i hver af 4 afdelinger, med 360 timers kapacitet. |
| `history.csv` | 200 afsluttede sager med kendt timeforbrug. Kun til at træne ML-modellen. |
| `forecast.csv` | ML-modellens forventede timer pr. sag (lavet af `train_model.py`). |

Status, næste aktivitet og frist beregnes med webappens egne domæneregler (`app/domain/case.py` og `timeline.py`), så tallene i Power BI betyder det samme som i appen. "I dag" er fastsat til 12. december 2026 i scriptet, så filerne altid bliver ens.

## 3. Siden "Sags- og mødeoverblik"

| Placering | Indhold |
|---|---|
| Øverst | Titel, hvornår data sidst er opdateret, og to filtre: sagsstatus og rådsmøde (inkl. *Uden rådsmøde*). |
| Første række | Fire tal i samme størrelse (se nedenfor). |
| Midten til venstre | **Sager pr. procestrin**: vandrette søjler i procesrækkefølge. Klik på et trin filtrerer tabellen. |
| Midten til højre | **Sager pr. kommende rådsmøde**: én søjle pr. mødedato, kronologisk. Viser *antal*, ikke om mødet er overbooket, for det kræver mødekapacitet. |
| Nederst | **Sager til opfølgning**: reference, lægemiddel, status, næste aktivitet og frist. De mest overskredne sager står øverst, derefter sager klar til mødeplanlægning. En overskredet frist vises med rødt, f.eks. *10. dec. · 2 dage over frist*. |

### De fire tal (målinger i `cases`)

| Tal | Regel | DAX |
|---|---|---|
| Sager i overblikket | Alle sager efter de valgte filtre. Hedder ikke "aktive sager", fordi MVP'en ikke registrerer, hvornår en sag afsluttes. | `DISTINCTCOUNT(cases[case_id])` |
| Afventer materiale | Status *Afventer ansøgning* eller *Afventer supplement*. | `CALCULATE(COUNTROWS(cases), cases[status] IN {"awaiting_application", "awaiting_supplement"})` |
| Klar til mødeplanlægning | Status *Under vurdering* og intet rådsmøde endnu. | `CALCULATE(COUNTROWS(cases), cases[status] = "under_assessment", ISBLANK(cases[meeting_id]))` |
| Overskredet frist | Frist før i dag. En frist i dag er stadig rettidig. Tom frist vises som *Ingen frist fastsat*. | `COUNTROWS(FILTER(cases, NOT ISBLANK(cases[deadline]) && cases[deadline] < TODAY()))` |

Tallene kan overlappe: en sag kan både afvente ansøgning og have overskredet fristen. Hvert tal svarer på sit eget spørgsmål.

Fire beregnede kolonner i `cases` gør tabellen og filtrene lette at læse: `meeting_label` (mødedato eller *Uden rådsmøde*), `deadline_text` (datoen og evt. dage over frist), `follow_up_priority` (sortering af tabellen) og `meeting_sort`.

### Udseende

Lys grågrøn baggrund (`#F4F7F6`), hvide visuals, mørkegrøn (`#005B50`) til titel og søjler, og dæmpet rød (`#B42318`) kun når en frist er overskredet.

## 4. Siden "Ressourcer" (ML-demo)

`analyse/train_model.py` træner en lineær regression på de 200 afsluttede sager og forudsiger timeforbruget for de 100 nuværende sager ud fra tre oplysninger: antal suppleringer, om der kræves en sundhedsøkonomisk model, og om der kræves et ekstra fagudvalgsmøde. Modellen rammer i gennemsnit cirka 5 timer ved siden af (MAE).

```
python analyse/train_model.py
```

Siden viser forventede timer mod kapacitet pr. medarbejder og afdeling. ML-tallene holdes bevidst ude af overblikssiden: modellen er trænet på syntetiske data, så tallene er en demonstration, ikke en dokumenteret forudsigelse.

## 5. Opdatér data

Kør de to scripts igen og klik **Opdater** i Power BI.

## 6. Forbindelse til den rigtige database (senere)

I stedet for CSV-filer kan Power BI hente direkte fra PostgreSQL (**Hent data → PostgreSQL-database**, server `localhost:5432`, database `medicinraadet`) og bruge tabellerne `cases` og `meetings`. Medarbejder og afdeling findes ikke i webappen endnu, så ressourcesiden kræver fortsat CSV-filerne.
