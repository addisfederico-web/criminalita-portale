# criminalita-portale-immobiliare

Delitti denunciati dalle forze di polizia all'autorità giudiziaria (Istat su dati del Ministero dell'Interno), per tipo di delitto.

## File

| File | Contenuto |
|---|---|
| `dati/delitti_tasso_province.csv` | Delitti ogni 100.000 abitanti, per provincia, regione e Italia |
| `dati/delitti_tasso_grandi_comuni.csv` | Delitti ogni 100.000 abitanti nei grandi comuni |
| `dati/delitti_autore_noto_province.csv` | Quota di delitti di cui si è scoperto l'autore (%), per provincia |
| `dati/territori.csv` | Codici dei territori (NUTS/Istat) con nome e sigla della provincia |

Colonne: `codice_territorio, territorio, sigla_provincia, codice_reato, reato, tipo_dato, anno, valore`. I tipi di delitto comprendono furti in abitazione, furti con destrezza, rapine, truffe e frodi informatiche, danneggiamenti, totale dei delitti e altri.

Il dato è provinciale: per i comuni si usa quello della provincia di appartenenza (o del grande comune, se disponibile).

## Aggiornamento

Ogni mese il giorno 6 il workflow riscarica le serie complete dal servizio SDMX di Istat (gli ultimi anni vengono rivisti). Fonte: Istat, licenza CC-BY 4.0.
