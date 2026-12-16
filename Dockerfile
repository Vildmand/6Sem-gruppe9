# Kort fortalt: Opskriften på den programpakke (et container-image), som både API'et og
# baggrundsprogrammet kører i.
#
# Ét image til både API og worker (compose.yaml vælger hvilken kommando der køres).
FROM python:3.12-slim
WORKDIR /code

# Hent sikkerhedsrettelser til styresystemets pakker (fx glibc og OpenSSL), som basis-imaget
# endnu ikke har med. Ellers stopper Trivy-scanningen i CI på kendte HIGH-sårbarheder.
RUN apt-get update && apt-get upgrade -y --no-install-recommends && rm -rf /var/lib/apt/lists/*

# Installér pakkerne først, så Docker kan genbruge laget når kun koden ændres.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Kun applikationskoden kommer med. analyse/ (ML til Power BI), tests og docs
# køres lokalt eller i CI og hører ikke hjemme i det kørende image.
COPY app/ app/

# Kør ikke som root: en ny bruger uden rettigheder ud over /code (least privilege).
RUN useradd --create-home --uid 10001 appuser
USER appuser

# Standard: start API'et på port 8000.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
