import os

import httpx

# API'ets adresse hentes fra en miljøvariabel.
# Hvis variablen ikke er defineret, anvendes localhost.
# Dette understøtter Externalized Configuration.
API_URL = os.getenv("API_URL", "http://localhost:8000")


# Simulerer, at MAP sender en anmodning om
# lægemiddelvurdering til sagskoordineringsløsningen.
def create_case(reference, applicant, medicine, application_date=None):

    # Payload indeholder de oplysninger, der skal sendes
    # til API'et i henhold til vores fælles API-kontrakt.
    payload = {
        "reference": reference,
        "applicant": applicant,
        "medicine": medicine,
        "application_date": application_date
    }

    # Sender en HTTP POST-forespørgsel med JSON-data.
    # Timeout forhindrer klienten i at vente ubegrænset.
    response = httpx.post(
        f"{API_URL}/sager",
        json=payload,
        timeout=10.0
    )

    # Rejser en exception, hvis API'et returnerer en fejlstatus.
    response.raise_for_status()

    # Konverterer API'ets JSON-svar til en Python-dictionary.
    return response.json()

# Simulerer, at MAP registrerer modtagelsen af en
# ansøgning eller supplerende ansøgningsmateriale.
def receive_application(case_id: int):

    # Sender en POST-forespørgsel til den pågældende sag.
    # Sagens ID indgår i URL'en som en path parameter.
    # Endpointet kræver ingen request body.
    response = httpx.post(
        f"{API_URL}/sager/{case_id}/ansoegning",
        timeout=10.0
    )

    # Rejser en exception ved et fejlsvar fra API'et.
    response.raise_for_status()

    # Returnerer den opdaterede sag som en Python-dictionary.
    return response.json()

# Styrer rækkefølgen af handlingerne i MAP-simuleringen.
def main():

    # Simulerer, at MAP sender en ny anmodning
    # om lægemiddelvurdering med fiktive testdata.
    case = create_case(
        reference="MAP-002",
        applicant="Demo Pharma",
        medicine="Test B",
        application_date="2027-01-15"
    )

    print("Anmodning oprettet:")
    print(case)

    # Udtrækker det interne sags-ID fra API'ets svar.
    # ID'et anvendes til efterfølgende kommunikation.
    case_id = case["case_id"]

    # Simulerer, at virksomheden indsender sin ansøgning.
    updated_case = receive_application(case_id)

    print("Ansøgning modtaget:")
    print(updated_case)


# Starter kun simuleringen, hvis filen afvikles direkte.
# Ved import fra andre Python-filer køres main() ikke.
if __name__ == "__main__":
    main()
