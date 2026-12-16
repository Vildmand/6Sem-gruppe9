# Data til analyse og Power BI

Kort fortalt: Mappen indeholder opdigtede data, som dashboardet og forudsigelsesmodellen bruger. Der er ingen rigtige sager eller personoplysninger. Filerne laves automatisk af scriptene i `analyse/` og bør ikke rettes i hånden.

- `cases.csv`: de nuværende sager med status, næste aktivitet, frist og rådsmøde (laves af `generate_data.py`).
- `meetings.csv`: rådsmøderne og deres ansøgningsdage (laves af `generate_data.py`).
- `employees.csv`: testsagsbehandlerne, deres afdeling og tid til rådighed (laves af `generate_data.py`).
- `history.csv`: afsluttede sager med kendt timeforbrug, som modellen lærer af (laves af `generate_data.py`).
- `forecast.csv`: modellens forventede timer for de åbne sager (laves af `train_model.py`).
- `employee_load.csv`: hvor travlt hver sagsbehandler har de næste 18 uger (laves af `capacity.py`).
- `employee_weekly_load.csv`: hver sagsbehandlers timer pr. uge de næste 18 uger, med det tunge arbejde op til rådsmødet (laves af `capacity.py`).

Modellens lærte vægte gemmes ikke her, men i `app/domain/estimation_model.json`, så applikationen kan bruge dem. Den fil er også i JSON-format og kan derfor ikke have en kommentar.
