"""Delitti denunciati dalle forze di polizia (Istat, fonte Ministero dell'Interno).

Dati per provincia, per i comuni capoluogo con più di 250.000 abitanti ("grandi
comuni"), per regione e per l'Italia, per tipo di delitto, dal primo anno
disponibile. Si scaricano dal servizio SDMX di Istat (esploradati.istat.it):

  73_67_DF_DCCV_DELITTIPS_9  tasso di delittuosità (delitti ogni 100.000 abitanti) - province
  73_67_DF_DCCV_DELITTIPS_8  tasso di delittuosità - grandi comuni
  73_67_DF_DCCV_DELITTIPS_7  quota di delitti di cui si è scoperto l'autore (%) - province

Ogni giro riscarica le serie complete (Istat rivede gli ultimi anni) e riscrive i
file solo se cambiano. Istat limita le richieste SDMX a 5 al minuto per indirizzo:
tra una richiesta e l'altra si aspetta 15 secondi.

Uscita:
  dati/delitti_tasso_province.csv, dati/delitti_tasso_grandi_comuni.csv, dati/delitti_autore_noto_province.csv
  colonne: codice_territorio, territorio, sigla_provincia, codice_reato, reato, tipo_dato, anno, valore
  dati/territori.csv  codici NUTS/Istat delle aree con nome e sigla della provincia
"""
from __future__ import annotations

import csv
import io
import re
import sys
import time
from pathlib import Path

import requests

SDMX = "https://esploradati.istat.it/SDMXWS/rest"
ACCEPT_CSV = {"Accept": "application/vnd.sdmx.data+csv;version=1.0.0"}
ISTAT_COMUNI = "https://www.istat.it/storage/codici-unita-amministrative/Elenco-comuni-italiani.csv"
FLUSSI = {
    "delitti_tasso_province": "73_67_DF_DCCV_DELITTIPS_9",
    "delitti_tasso_grandi_comuni": "73_67_DF_DCCV_DELITTIPS_8",
    "delitti_autore_noto_province": "73_67_DF_DCCV_DELITTIPS_7",
}
DATI = Path("dati")
S = requests.Session()
S.headers["User-Agent"] = "Mozilla/5.0 (X11; Linux x86_64) dati-comuni/1.0"
_ultima = [0.0]


def get(url: str, **kw) -> requests.Response | None:
    for n in range(3):
        attesa = 15 - (time.time() - _ultima[0])
        if attesa > 0:
            time.sleep(attesa)
        _ultima[0] = time.time()
        try:
            r = S.get(url, timeout=900, **kw)
            if r.status_code == 200:
                return r
            print(f"  HTTP {r.status_code} {url}")
            if r.status_code in (400, 404, 422):
                return None
        except requests.RequestException as e:
            print(f"  errore {e}")
        time.sleep(60 * (n + 1))
    return None


def etichette(flusso: str) -> dict[str, dict[str, str]]:
    """Nomi italiani dei codici (territori, reati) dalla struttura del flusso."""
    out: dict[str, dict[str, str]] = {}
    r = get(f"{SDMX}/dataflow/IT1/{flusso}/latest?references=datastructure")
    dsd = re.search(r'<structure:DataStructure id="([^"]+)"', r.text) if r is not None else None
    if not dsd:
        return out
    r = get(f"{SDMX}/datastructure/IT1/{dsd.group(1)}/latest?references=children")
    if r is None:
        return out
    for cl in re.finditer(r'<structure:Codelist id="([^"]+)".*?</structure:Codelist>', r.text, re.S):
        voci = {}
        for c in re.finditer(r'<structure:Code id="([^"]+)"[^>]*>(.*?)</structure:Code>', cl.group(0), re.S):
            nome = re.search(r'<common:Name xml:lang="it">([^<]*)', c.group(2))
            if nome:
                voci[c.group(1)] = nome.group(1).strip()
        out[cl.group(1)] = voci
    return out


def nuts_a_sigla() -> dict[str, str]:
    """Codice NUTS3 (es. ITG2D), codice Istat del comune e della provincia -> sigla automobilistica."""
    r = S.get(ISTAT_COMUNI, timeout=120)
    righe = list(csv.reader(io.StringIO(r.content.decode("cp1252")), delimiter=";"))
    h = [x.replace("\n", " ").lower() for x in righe[0]]
    i_sigla = next(i for i, x in enumerate(h) if "sigla automobilistica" in x)
    i_ist = next(i for i, x in enumerate(h) if "formato alfanumerico" in x)
    out = {}
    for r in righe[1:]:
        if len(r) <= i_sigla:
            continue
        sigla = r[i_sigla]
        out[r[i_ist]] = sigla
        for v in r:
            if re.fullmatch(r"IT[A-Z]\w{2}", v):  # codici NUTS3 (vecchi e nuovi)
                out[v] = sigla
    return out


def main() -> int:
    DATI.mkdir(exist_ok=True)
    sigle = nuts_a_sigla()
    territori = {}
    errori = 0
    for nome, flusso in FLUSSI.items():
        lab = etichette(flusso)
        nomi_terr = next((v for k, v in lab.items() if "ITTER" in k), {})
        nomi_reato = next((v for k, v in lab.items() if "REATI" in k), {})
        r = get(f"{SDMX}/data/{flusso}", headers=ACCEPT_CSV)
        if r is None:
            print(f"{nome}: non disponibile")
            errori += 1
            continue
        righe = []
        for x in csv.DictReader(io.StringIO(r.text)):
            if not x.get("OBS_VALUE"):
                continue
            t = x["REF_AREA"]
            territori[t] = nomi_terr.get(t, "")
            righe.append([t, nomi_terr.get(t, ""), sigle.get(t, ""), x["TYPE_CRIME"],
                          nomi_reato.get(x["TYPE_CRIME"], ""), x.get("DATA_TYPE", ""), x["TIME_PERIOD"], x["OBS_VALUE"]])
        righe.sort(key=lambda z: (z[0], z[3], z[5], z[6]))
        if len(righe) < 100:
            print(f"{nome}: solo {len(righe)} righe, file non sovrascritto")
            errori += 1
            continue
        with (DATI / f"{nome}.csv").open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["codice_territorio", "territorio", "sigla_provincia", "codice_reato", "reato", "tipo_dato", "anno", "valore"])
            w.writerows(righe)
        anni = sorted({z[6] for z in righe})
        print(f"{nome}: {len(righe)} righe, anni {anni[0]}-{anni[-1]}, territori {len({z[0] for z in righe})}")
    with (DATI / "territori.csv").open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["codice_territorio", "territorio", "sigla_provincia"])
        for k in sorted(territori):
            w.writerow([k, territori[k], sigle.get(k, "")])
    return 1 if errori == len(FLUSSI) else 0


if __name__ == "__main__":
    sys.exit(main())
