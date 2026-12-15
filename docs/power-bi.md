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
| `meetings.csv` | De 24 rådsmøder i 2026 og 2027, samme kalender og møde-id som webappen (3. onsdag i måneden, intet i juli, ekstra møde 1. onsdag i september). Sager får kun møder, der ligger mindst 90 dage efter anmodningen. Sager med møde i oktober eller november 2026 står derfor som overskredne (7 sager). |
| `employees.csv` | 12 sagsbehandlere, 3 i hver af 4 afdelinger, med 360 timers kapacitet. |
| `history.csv` | 360 afsluttede sager fra de sidste 2 år med afdeling, afslutningsdato og kendt timeforbrug. Bruges til ML og historik. |
| `forecast.csv` | ML-modellens forventede timer pr. sag (lavet af `train_model.py`). |
| `department_load.csv` | Belastning nu pr. afdeling (lavet af `capacity.py`). |
| `department_history.csv` | Belastning pr. kvartal pr. afdeling (lavet af `capacity.py`). |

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
| Klar til mødeplanlægning | Status *Afventer vurderingsplan* (trin 2: rådsmøde skal vælges). | `CALCULATE(COUNTROWS(cases), cases[status] = "awaiting_plan")` |
| Overskredet frist | Fristen (rådsmødedatoen) er før i dag. En frist i dag er stadig rettidig. Tom frist vises som *Ingen frist fastsat*. Med 90-dages-reglen ligger alle frister i de fake data efter 12/12-2026, så tallet er 0. | `COUNTROWS(FILTER(cases, NOT ISBLANK(cases[deadline]) && cases[deadline] < DATE(2026, 12, 12)))` |

Tallene kan overlappe: en sag kan både afvente ansøgning og have overskredet fristen. Hvert tal svarer på sit eget spørgsmål.

Fire beregnede kolonner i `cases` gør tabellen og filtrene lette at læse: `meeting_label` (mødedato eller *Uden rådsmøde*), `deadline_text` (datoen og evt. dage over frist), `follow_up_priority` (sortering af tabellen) og `meeting_sort`.

### Udseende

Lys grågrøn baggrund (`#F4F7F6`), hvide visuals, mørkegrøn (`#005B50`) til titel og søjler, og dæmpet rød (`#B42318`) kun når en frist er overskredet.

## 4. Siden "Ressourcer pr. afdeling"

Siden sammenligner afdelingerne, så alle kan se, hvem der er presset:

- **På kort sigt:** Afdeling A har for meget på bordet lige nu. Kan afdeling B tage over?
- **På lang sigt:** Er afdeling A altid mere presset end B? Så skal Medicinrådet måske give A flere folk, end man troede.

**Belastning** = timer der skal bruges ÷ timer til rådighed. Over 100 % betyder, at afdelingen har for lidt tid.

Tre scripts laver tallene, i denne rækkefølge:

```
python analyse/generate_data.py
python analyse/train_model.py
python analyse/capacity.py
```

1. `train_model.py` træner en lineær regression på de 360 afsluttede sager og forudsiger, hvor mange timer hver nuværende sag kræver i alt. Den bruger antal suppleringer, om der kræves en sundhedsøkonomisk model, og om der kræves et ekstra fagudvalgsmøde. Den rammer i gennemsnit cirka 5 timer ved siden af (MAE).
2. `capacity.py` laver to tabeller:
   - `department_load.csv`, **belastning nu**: timer der er tilbage på afdelingens åbne sager ÷ (medarbejdere × 20 timer om ugen × 18 uger). De 18 uger er Medicinrådets tidsbegrænsning. Hvor meget der er tilbage af en sag, afhænger af status (vores antagelse): afventer vurderingsplan 100 %, afventer ansøgning 80 %, afventer supplement 70 %, klar til validering 60 %, under vurdering 30 %.
   - `department_history.csv`, **belastning pr. kvartal**: brugte timer på sager afsluttet i kvartalet ÷ (medarbejdere × 20 timer × 13 uger).

| Visual | Viser |
|---|---|
| Kort | Mest presset afdeling, antal afdelinger over 100 %, og belastningen samlet. |
| Søjler | Belastning nu pr. afdeling, højest øverst. Over 100 % står med rødt. |
| 100 %-søjler | Hvor langt afdelingens sager er: andel i hver status. |
| Linjer | Belastning pr. kvartal de sidste 2 år, én linje pr. afdeling. Her ses, om en afdeling altid er presset. |

I historikken er Onkologi og Infektionssygdomme med vilje gjort mere pressede end Hæmatologi og Neurologi, så mønsteret kan ses over tid. Belastningen nu afhænger af, hvilke åbne sager afdelingerne tilfældigvis har.

Tallene er en demonstration på syntetiske data, ikke en dokumenteret forudsigelse. Derfor ligger de på deres egen side og ikke blandt de fire tal på overblikssiden.

## 5. Opdatér data

Kør de tre scripts igen og klik **Opdater** i Power BI.

## 6. Forbindelse til den rigtige database (senere)

I stedet for CSV-filer kan Power BI hente direkte fra PostgreSQL (**Hent data → PostgreSQL-database**, server `localhost:5432`, database `medicinraadet`) og bruge tabellerne `cases` og `meetings`. Medarbejder og afdeling findes ikke i webappen endnu, så ressourcesiden kræver fortsat CSV-filerne.
