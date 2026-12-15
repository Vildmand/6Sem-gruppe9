# Medicinrådet · Sagskoordinering (MVP)

En lille løsning, hvor sekretariatet kan følge en sag fra anmodning i ansøgerportalen til et tilknyttet rådsmøde.

**Stack:** Python, FastAPI, SQLAlchemy, PostgreSQL, almindelig HTML/CSS/JavaScript, scikit-learn, Power BI og Docker.

## Kom i gang

```powershell
docker compose up --build
```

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

ML-scriptene til Power BI kræver desuden `pip install -r analyse/requirements.txt` (se [docs/power-bi.md](docs/power-bi.md)).

## Dokumentation

- [docs/arkitektur.md](docs/arkitektur.md): lagene, hver fil, et klik hele vejen igennem og hvordan man tester
- [docs/ubiquitous-language.md](docs/ubiquitous-language.md): fælles navne
- [docs/power-bi.md](docs/power-bi.md): 100 fake sager, ressource-ML og Power BI-dashboard
