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
| `cases.csv` | 17 sager (1-6 pr. sagsbehandler, referencer EMS001 osv.) med de samme felter som webappen: reference, ansøger, lægemiddel, `status`, næste aktivitet, frist (`deadline`) og `meeting_id`. Desuden sagsbehandler, afdeling, fagudvalg og tre oplysninger til ML. |
| `meetings.csv` | De 24 rådsmøder i 2026 og 2027 med ansøgningsdag (`application_day`, 18 uger før), samme kalender og møde-id som webappen (3. onsdag i måneden, intet i juli, ekstra møde 1. onsdag i september). Anmodningen kommer altid mindst 90 dage før ansøgningsdagen. Sager, der stadig venter på ansøgningen efter ansøgningsdagen, står som overskredne (2 sager). |
| `employees.csv` | 5 testsagsbehandlere (gruppens fornavne) med 360 timers kapacitet. Brian, Mie og Nicklas er i afdeling Kræft, René og Tobias i Kronisk. |
| `history.csv` | 180 afsluttede sager fra de sidste 2 år med afdeling, afslutningsdato og kendt timeforbrug. Bruges til ML og historik. |
| `forecast.csv` | ML-modellens forventede timer pr. sag (lavet af `train_model.py`). |
| `department_load.csv` | Belastning nu pr. afdeling (lavet af `capacity.py`). |
| `department_history.csv` | Belastning pr. kvartal pr. afdeling (lavet af `capacity.py`). |
| `employee_load.csv` | Belastning nu pr. sagsbehandler (lavet af `capacity.py`). |

Status, næste aktivitet og frist beregnes med webappens egne domæneregler (`app/domain/case.py` og `timeline.py`), så tallene i Power BI betyder det samme som i appen. "I dag" er fastsat til 12. december 2026 i scriptet, så filerne altid bliver ens. DAX-målingerne bruger samme dato (`DATE(2026, 12, 12)`) i stedet for `TODAY()`, så tallene i dashboardet ikke ændrer sig efter afleveringen (ellers ville rådsmødet 16. december forsvinde fra grafen, og flere sager blive "overskredet" for hver dag). Ændres datoen i scriptet, skal den også ændres i målingerne.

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
| Klar til mødeplanlægning | Status *Afventer processpor* (trin 2: rådsmøde skal tildeles). | `CALCULATE(COUNTROWS(cases), cases[status] = "awaiting_plan")` |
| Overskredet frist | Fristen er før i dag. Fristen er ansøgningsdagen, mens sagen venter på ansøgningen, og ellers rådsmødet. En frist i dag er stadig rettidig. Tom frist vises som *Ingen frist fastsat*. | `COUNTROWS(FILTER(cases, NOT ISBLANK(cases[deadline]) && cases[deadline] < DATE(2026, 12, 12)))` |

Tallene kan overlappe: en sag kan både afvente ansøgning og have overskredet fristen. Hvert tal svarer på sit eget spørgsmål.

Fire beregnede kolonner i `cases` gør tabellen og filtrene lette at læse: `meeting_label` (mødedato eller *Uden rådsmøde*), `deadline_text` (datoen og evt. dage over frist), `follow_up_priority` (sortering af tabellen) og `meeting_sort`.

### Udseende

Lys grågrøn baggrund (`#F4F7F6`), hvide visuals, mørkegrøn (`#005B50`) til titel og søjler, og dæmpet rød (`#B42318`) kun når en frist er overskredet.

## 4. Fanerne "Kræft" og "Kronisk"

Der er én fane pr. afdeling. Fanen har et sidefilter på afdelingen (tabellen `departments` er forbundet til alle tabeller med en afdeling), så alt på fanen kun viser den afdeling:

- **På kort sigt:** Hvilket fagudvalg og hvilken person har for meget på bordet lige nu? Kan en kollega tage over?
- **På lang sigt:** Er afdelingen altid presset? Så skal Medicinrådet måske give den flere folk.

**Belastning nu** = timer der er tilbage på de åbne sager ÷ timer til rådighed de næste 18 uger. Over 100 % betyder, at der er for lidt tid.

Tre scripts laver tallene, i denne rækkefølge:

```
python analyse/generate_data.py
python analyse/train_model.py
python analyse/capacity.py
```

1. `train_model.py` træner en lineær regression på de 180 afsluttede sager og forudsiger, hvor mange timer hver nuværende sag kræver i alt. Den bruger antal suppleringer, om der kræves en sundhedsøkonomisk model, og om der kræves et ekstra fagudvalgsmøde. Den rammer i gennemsnit cirka 4-5 timer ved siden af (MAE).
2. `capacity.py` laver fire tabeller:
   - `department_load.csv`, **belastning nu**: timer der er tilbage på afdelingens åbne sager ÷ (medarbejdere × 20 timer om ugen × 18 uger). De 18 uger er Medicinrådets tidsbegrænsning. Hvor meget der er tilbage af en sag, afhænger af status (vores antagelse): afventer processpor 100 %, afventer ansøgning 80 %, afventer supplement 70 %, klar til validering 60 %, under vurdering 30 %.
   - `department_history.csv`, **belastning pr. kvartal**: brugte timer på sager afsluttet i kvartalet ÷ (medarbejdere × 20 timer × 13 uger).
   - `committee_load.csv`, **timer tilbage pr. fagudvalg**. I timer, ikke %, fordi et fagudvalg ikke har sin egen kapacitet.
   - `employee_load.csv`, **belastning nu pr. person** (se afsnit 5).

| Visual | Viser |
|---|---|
| Kort | Afdelingens belastning nu, mest pressede person og antal sager. |
| Søjler | Timer tilbage pr. fagudvalg i afdelingen. |
| 100 %-søjler | Hvor langt sagerne er pr. fagudvalg: andel i hver status. |
| Søjler | Belastning nu pr. person i afdelingen. Over 100 % står med rødt. |
| Linje | Afdelingens belastning pr. kvartal de sidste 2 år. Her ses, om afdelingen altid er presset. |

I historikken får Kræft med vilje flere sager end Kronisk, så mønsteret kan ses over tid. Belastningen nu afhænger af, hvilke åbne sager afdelingerne tilfældigvis har.

Tallene er en demonstration på syntetiske data, ikke en dokumenteret forudsigelse. Derfor ligger de på deres egen side og ikke blandt de fire tal på overblikssiden.

### Afdelinger og fagudvalg

Der er 2 afdelinger med 5 af Medicinrådets fagudvalg hver (udvalgt fra medicinraadet.dk/om-os/organisation/fagudvalg). Hver sag har et fagudvalg (`committee`) i sagsbehandlerens afdeling.

| Afdeling | Fagudvalg |
|---|---|
| Kræft | Brystkræft, Lungekræft, Lymfekræft, Myelomatose, Tyk- og endetarmskræft |
| Kronisk | Gigtsygdomme, Inflammatoriske tarmsygdomme, Multipel sklerose, Psoriasis, Type 2-diabetes |

## 5. Siden "Ressourcer pr. person"

Samme beregning som for afdelingerne, men for hver sagsbehandler: timer der er tilbage på personens åbne sager ÷ 360 timer (20 timer om ugen × 18 uger). Siden viser mest pressede person, antal personer over 100 %, belastningen samlet, en søjle pr. person (rød over 100 %) og en tabel med personens sager, fagudvalg, status og frist. Så kan koordinatoren se, hvem der kan tage en sag fra en kollega.

| Målinger i `employee_load` | DAX |
|---|---|
| Belastning person | `DIVIDE(SUM(employee_load[remaining_hours]), SUM(employee_load[available_hours]))` |
| Mest presset person | `FIRSTNONBLANK(TOPN(1, VALUES(employee_load[employee_name]), [Belastning person]), 1)` |
| Personer over 100 % | `COUNTROWS(FILTER(VALUES(employee_load[employee_name]), [Belastning person] > 1))` |

## 6. Opdatér data

Kør de tre scripts igen og klik **Opdater** i Power BI.

## 7. Forbindelse til den rigtige database (senere)

I stedet for CSV-filer kan Power BI hente direkte fra PostgreSQL (**Hent data → PostgreSQL-database**, server `localhost:5432`, database `medicinraadet`) og bruge tabellerne `cases` og `meetings`. Medarbejder, afdeling og fagudvalg findes ikke i webappen endnu, så ressourcesiderne kræver fortsat CSV-filerne.
