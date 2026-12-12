# Ét image til både API og worker (compose.yaml vælger hvilken kommando der køres).
FROM python:3.12-slim
WORKDIR /code

# Installér pakkerne først, så Docker kan genbruge laget når kun koden ændres.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Kopiér koden. ML-delen (analyse/) køres lokalt og bruges i Power BI, ikke i appen.
COPY . .

# Standard: start API'et på port 8000.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
