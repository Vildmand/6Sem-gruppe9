# Medicinrådet · Sagskoordinering (MVP)

En lille løsning, hvor sekretariatet kan følge en sag fra anmodning i MAP til et tilknyttet rådsmøde.

**Stack:** Python, FastAPI, SQLAlchemy, PostgreSQL, almindelig HTML/CSS/JavaScript, scikit-learn og Docker.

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
pytest -v
```

## Dokumentation

- [docs/arkitektur.md](docs/arkitektur.md): lagene, hver fil, et klik hele vejen igennem og hvordan man tester
- [docs/ubiquitous-language.md](docs/ubiquitous-language.md): fælles navne
- [docs/planned-extensions.md](docs/planned-extensions.md): risikovurdering (ML) og dashboard
