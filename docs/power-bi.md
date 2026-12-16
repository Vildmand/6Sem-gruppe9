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
| `employees.csv` | 5 testsagsbehandlere med gruppens fornavne: Brian, Mie og Nicklas i Kræft, René og Tobias i Kronisk. Hver har 180 timers kapacitet (10 timer sagsarbejde om ugen i 18 uger). |
| `history.csv` | 80 afsluttede sager fra de sidste 2 år med afdeling, afslutningsdato og kendt timeforbrug. Bruges til at træne ML-modellen. |
| `forecast.csv` | ML-modellens forventede timer pr. sag (lavet af `train_model.py`). |
| `employee_load.csv` | Belastning pr. sagsbehandler de næste 18 uger (lavet af `capacity.py`). |
| `employee_weekly_load.csv` | Timer pr. sagsbehandler pr. uge de næste 18 uger (lavet af `capacity.py`). |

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

Der er én fane pr. afdeling. Hvert visual på fanen har et filter på `cases[department]`, så fanen kun viser den afdeling. Afdelingerne vises **uden timer**: fanen svarer kun på, hvor mange sager hvert fagudvalg har, og hvor mange der har overskredet fristen. Timer og belastning står kun på fanen "Ressourcer pr. person".

| Visual | Viser |
|---|---|
| Kort | Antal sager i afdelingen og antal med overskredet frist (samme målinger som på overblikssiden). |
| Søjler | Sager pr. fagudvalg, med overskredne frister som rød søjle ved siden af. |
| 100 %-søjler | Hvor langt sagerne er pr. fagudvalg: andel i hver status. |

Timerne til personsiden laves af tre scripts, i denne rækkefølge:

```
python analyse/generate_data.py
python analyse/train_model.py
python analyse/capacity.py
```

1. `train_model.py` træner en lineær regression på de 80 afsluttede sager og forudsiger, hvor mange timer hver nuværende sag kræver i alt. Den bruger antal suppleringer, om der kræves en sundhedsøkonomisk model, og om der kræves et ekstra fagudvalgsmøde. Den rammer i gennemsnit cirka 4-5 timer ved siden af (MAE).
2. `capacity.py` laver `employee_load.csv` og `employee_weekly_load.csv`. Hver sags forventede timer fordeles på trinene med webappens egen regel (`app/domain/estimation.py`, gruppens antagelse): processpor 5 %, ansøgning 5 %, teknisk validering 10 %, vurdering 70 % og rådsmøde 10 %. Vurderingen ligger i de sidste 90 dage før rådsmødet, hvor fagudvalget arbejder, og stiger uge for uge frem mod mødet. Hvert trin lægges i sit tidsvindue regnet baglæns fra rådsmødet, så timerne falder i de uger, arbejdet faktisk sker. **Belastning pr. person** = timer der falder i de næste 18 uger ÷ (10 timer om ugen × 18 uger). De 18 uger er Medicinrådets tidsbegrænsning. Sager uden rådsmøde har kun processporet med, fordi resten ligger mere end 18 uger ude.

Tallene er en demonstration på syntetiske data, ikke en dokumenteret forudsigelse. Derfor ligger de på deres egen side og ikke blandt de fire tal på overblikssiden.

### Afdelinger og fagudvalg

Der er 2 afdelinger med 5 af Medicinrådets fagudvalg hver (udvalgt fra medicinraadet.dk/om-os/organisation/fagudvalg). Hver sag har et fagudvalg (`committee`) i sagsbehandlerens afdeling.

| Afdeling | Fagudvalg |
|---|---|
| Kræft | Brystkræft, Lungekræft, Lymfekræft, Myelomatose, Tyk- og endetarmskræft |
| Kronisk | Gigtsygdomme, Inflammatoriske tarmsygdomme, Multipel sklerose, Psoriasis, Type 2-diabetes |

## 5. Siden "Ressourcer pr. person"

Timer der falder i de næste 18 uger på personens åbne sager ÷ 180 timer (10 timer om ugen × 18 uger). Siden viser mest pressede person, antal personer over 100 %, belastningen samlet, en søjle pr. person (rød over 100 %), en linje pr. person med timer pr. uge de næste 18 uger og en tabel med personens sager, fagudvalg, status og frist. Linjen viser, hvornår arbejdet topper (op til personens rådsmøder), så koordinatoren kan se, hvem der snart får travlt, og ikke kun hvem der har mange timer i alt. Klik på en person i søjlerne for kun at se den persons linje.

| Målinger i `employee_load` | DAX |
|---|---|
| Belastning person | `DIVIDE(SUM(employee_load[hours_18_weeks]), SUM(employee_load[available_hours]))` |
| Mest presset person | `FIRSTNONBLANK(TOPN(1, VALUES(employee_load[employee_name]), [Belastning person]), 1)` |
| Timer pr. uge (i `employee_weekly_load`) | `SUM(employee_weekly_load[hours])` |
| Personer over 100 % | `COUNTROWS(FILTER(VALUES(employee_load[employee_name]), [Belastning person] > 1))` |

## 6. Opdatér data

Kør de tre scripts igen og klik **Opdater** i Power BI.

## 7. Forbindelse til den rigtige database (senere)

I stedet for CSV-filer kan Power BI hente direkte fra PostgreSQL (**Hent data → PostgreSQL-database**, server `localhost:5432`, database `medicinraadet`) og bruge tabellerne `cases` og `meetings`. Medarbejder, afdeling og fagudvalg findes ikke i webappen endnu, så ressourcesiderne kræver fortsat CSV-filerne.
