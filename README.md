# Medicinrådet · Sagskoordinering (MVP)

En lille løsning, hvor sekretariatet kan følge en sag fra anmodning i ansøgerportalen til et tilknyttet rådsmøde.

**Stack:** Python, FastAPI, SQLAlchemy, PostgreSQL, almindelig HTML/CSS/JavaScript, scikit-learn, Power BI og Docker.

## Kom i gang

```powershell
docker compose up --build
```

Ved opstart oprettes 6 demosager fordelt på de 5 sagsbehandlere (`DEMO_DATA=1` i `compose.yaml`). Efter en ændring i databasemodellen nulstilles databasen med `docker compose down -v`.

CI (`.github/workflows/test.yml`) kører ruff og pytest, bygger Docker-imaget, scanner det med Trivy og publicerer det til GitHub Container Registry (`ghcr.io/vildmand/6sem-gruppe9`), når der pushes til `main`. `docker compose pull` henter det publicerede image (kræver `docker login ghcr.io`, fordi repoet er privat).

- Frontend: http://localhost:3000
- API: http://localhost:8000
- Swagger: http://localhost:8000/docs

## Tests uden Docker

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
ruff check .
pytest -v
```

ML-modellen bruges også i appen: `ResourceEstimationService` (`app/domain/estimation.py`) estimerer timer pr. sag (`GET /sager/{id}/estimat`), og sagsbehandleren med færrest resterende estimerede timer foreslås i trin 2. Efter ny træning (`python analyse/train_model.py`) opdateres `app/domain/estimation_model.json`. ML-scriptene til Power BI kræver desuden `pip install -r analyse/requirements.txt` (se [docs/power-bi.md](docs/power-bi.md)).

## Dokumentation

- [docs/repo-struktur.md](docs/repo-struktur.md): repositoriets mapper og filer, og hvordan de hænger sammen (ikke-teknisk)
- [docs/arkitektur.md](docs/arkitektur.md): lagene, hver fil, et klik hele vejen igennem og hvordan man tester
- [docs/ubiquitous-language.md](docs/ubiquitous-language.md): fælles navne
- [docs/power-bi.md](docs/power-bi.md): fake sager, ressource-ML og Power BI-dashboard
