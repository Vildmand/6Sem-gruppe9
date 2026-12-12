# Planlagte udvidelser (ikke en del af v1-kontrakten endnu)

Skal aftales, før de implementeres.

## Risikovurdering (ML)

- `analyse/generate_data.py` genererer syntetiske sager.
- `analyse/train_model.py` træner modellen og gemmer den som `analyse/model.joblib` (holdes ude af git).
- `app/domain/risk.py` forudsiger, om en sag risikerer at misse sit rådsmøde, og falder tilbage til en simpel regel, hvis modellen mangler. Kaldes fra `service.py`.

| HTTP-kald | Funktion i service.py | Svar |
|---|---|---|
| GET /sager/{id}/risiko | get_risk(case_id) | `{"case_id", "risk_score", "at_risk", "method"}` |

Eksempel: `{"case_id": 1, "risk_score": 0.12, "at_risk": false, "method": "model"}`. `method` er `"rule"`, hvis modellen ikke er trænet. Har sagen ingen frist, er svaret `{"case_id": 1, "risk_score": null, "at_risk": null, "method": "none"}` (kan ikke vurderes).

## Dashboard

- `frontend/dashboard.html` viser tre nøgletal: belægning pr. rådsmøde, antal sager i risiko og antal overskredne frister.

| HTTP-kald | Funktion i service.py | Svar |
|---|---|---|
| GET /dashboard | get_dashboard() | De tre nøgletal (se eksempel) |

```json
{
  "meeting_load": [{"meeting_id": 7, "council_meeting_date": "2027-05-21", "cases": 1}],
  "cases_at_risk": 0,
  "overdue_deadlines": 0
}
```

- `meeting_load`: antal sager pr. rådsmøde (belægning)
- `cases_at_risk`: antal sager hvor `get_risk` giver `at_risk = true` (sager der ikke kan vurderes tæller ikke med)
- `overdue_deadlines`: antal sager hvor fristen er passeret (status ændres ikke)
