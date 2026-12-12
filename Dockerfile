# Ét image til både API og worker (compose.yaml vælger hvilken kommando der køres).
FROM python:3.12-slim
WORKDIR /code

# Installér pakkerne først, så Docker kan genbruge laget når kun koden ændres.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Kopiér koden. ML-modellen trænes ikke her: uden analyse/model.joblib bruger
# risk.py den simple regel, så kernedemoen altid kan køre.
COPY . .

# Standard: start API'et på port 8000.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
