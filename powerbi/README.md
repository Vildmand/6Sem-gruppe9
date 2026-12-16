# Power BI-dashboardet

Kort fortalt: Mappen indeholder dashboardet, som giver sekretariatet et samlet overblik over sager, rådsmøder og hvor travlt hver sagsbehandler har. Filerne er gemt som tekst, så ændringer kan følges i Git.

- `Medicinraadet.pbip` er indgangen. Dobbeltklik på den for at åbne dashboardet i Power BI Desktop.
- `Medicinraadet.SemanticModel/` er datamodellen: hvilke CSV-filer fra `analyse/data/` der indlæses, hvordan tabellerne hænger sammen, og hvordan nøgletallene beregnes (`model.bim`). `diagramLayout.json` husker, hvordan tabellerne er placeret i modelvisningen.
- `Medicinraadet.Report/` er selve rapporten. Under `definition/pages/` ligger én mappe pr. side (Sags- og mødeoverblik, Kræft, Kronisk og Ressourcer pr. person), og under hver side én mappe pr. visualisering (`visual.json`). `pages.json` bestemmer sidernes rækkefølge, og `report.json` rapportens tema.
- `.platform`, `definition.pbir`, `definition.pbism`, `version.json` og `.pbi/` er Power BI's egne tekniske filer, som ikke skal redigeres i hånden.

JSON-filer kan ikke indeholde kommentarer, derfor står forklaringen her. Se [docs/power-bi.md](../docs/power-bi.md) for den fulde beskrivelse.
