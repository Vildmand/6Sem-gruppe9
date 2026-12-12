# Planlagte udvidelser (ikke en del af v1-kontrakten endnu)

Skal aftales, før de implementeres.

## Risikovurdering (ML)

- `analyse/generate_data.py` genererer syntetiske sager.
- `analyse/train_model.py` træner modellen og gemmer den som `analyse/model.joblib` (holdes ude af git).
- `app/domain/risk.py` forudsiger, om en sag risikerer at misse sit rådsmøde, og falder tilbage til en simpel regel, hvis modellen mangler. Kaldes fra `service.py`.

| HTTP-kald | Funktion i service.py | Svar |
|---|---|---|
| GET /sager/{id}/risiko | get_risk(case_id) | `{"case_id", "risk_score", "at_risk", "method"}` |

## Dashboard

- `frontend/dashboard.html` viser tre nøgletal: belægning pr. rådsmøde, antal sager i risiko og antal overskredne frister.

| HTTP-kald | Funktion i service.py | Svar |
|---|---|---|
| GET /dashboard | get_dashboard() | De tre nøgletal |
