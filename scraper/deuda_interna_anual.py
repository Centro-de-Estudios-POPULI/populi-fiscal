"""
Deuda interna del TGN por tenedor, CIERRES DE AÑO — UDAPE (con datos del MEFP).

Por qué está: el Ministerio publica la serie mensual sólo desde diciembre de 2022
(`deuda_interna.py`). UDAPE, en su Dossier de Estadísticas, conserva el saldo del Ministerio
a fin de cada año desde 1993: con él, la composición de la deuda interna llega a 2017, el
primer año del monitor.

Fuente: Dossier de Estadísticas › Sector fiscal › cuadro 1.3.9.1, «Stock de la deuda pública
interna del Tesoro General de la Nación» (Excel, un año por columna).

Qué se cuida:
- El cuadro está en DÓLARES. Se vuelve a bolivianos al tipo de cambio con que lo pasó UDAPE:
  Bs 6,86 (oficial de compra), fijo desde noviembre de 2011. Comprobado el 29-dic-2026: da, al
  decimal, los saldos en bolivianos de los boletines de deuda del Ministerio (2016: 29.645,3;
  2017: 31.142,8; 2018: 37.422,3) y del Excel mensual de enero de 2021 (dic-2020: 71.038,9).
- Cada diciembre que esté también en la serie mensual del Ministerio tiene que coincidir.
- Se lee desde 2015: hasta 2014 el total de la fuente incluye la «deuda garantizada del TGN»,
  que no es deuda del Tesoro por tenedor y que los boletines del Ministerio no cuentan.
- Nombres: lo que UDAPE llama «Créditos de Liquidez» son los bonos negociables en poder del
  BCB, y «Bonos», los no negociables (así los rotula el Ministerio).
- Sólo se muestran los cierres que el Ministerio no publica mes a mes (hasta 2021): es historia
  cerrada. Si UDAPE no responde o cambia el cuadro, queda lo publicado y la corrida avisa, sin
  marcarse en rojo.
Salida: data/deuda_interna_anual.json — mismas claves que la serie mensual.
"""
from __future__ import annotations

import json
import re
import sys

import xlrd

from comun import DATA, FUENTES, FuenteError, descargar, guardar_json, huella, norm, registrar

PAGINA = "https://dossier.udape.gob.bo/"
URL = "https://dossier.udape.gob.bo/assets/files/c01030901.xls"
TC, DESDE = 6.86, 2015
TOL = 1.0      # millones de bolivianos

# Rótulo de la fuente, en el orden del cuadro → clave. «Bonos» y «Otros» se repiten: valen por
# el bloque (público o privado) en que están.
FILAS = {
    "publico": {"SECTOR PUBLICO": "publico", "BANCO CENTRAL DE BOLIVIA": "publico_financiero.bcb",
                "LETRAS Y PAGARES": "publico_financiero.bcb.historica_y_titulos",
                "CREDITOS DE LIQUIDEZ": "publico_financiero.bcb.bt_negociables",
                "BONOS": "publico_financiero.bcb.bt_no_negociables",
                "CREDITOS DE EMERGENCIA": "publico_financiero.bcb.bt_credito_emergencia"},
    "privado": {"SECTOR PRIVADO": "privado", "AFP": "privado.afps", 'BONOS "C"': "privado.bonos_c",
                'LETRAS "C"': "privado.letras_c", "FONDOS": "privado.fondos"},
}


def leer(ruta) -> tuple[list[int], dict]:
    hoja = xlrd.open_workbook(str(ruta)).sheet_by_index(0)
    filas = [[c.value for c in hoja.row(i)] for i in range(hoja.nrows)]
    if not any("DEUDA PUBLICA INTERNA DEL TESORO" in norm(str(v)) for f in filas[:8] for v in f):
        raise FuenteError("el cuadro no es el de la deuda interna del TGN (¿UDAPE renumeró el Dossier?)")
    h = next((i for i, f in enumerate(filas) if any(norm(str(v)) == "DETALLE" for v in f)), None)
    if h is None:
        raise FuenteError("no encuentro la fila de los años («DETALLE»)")
    cols = {}
    for j, v in enumerate(filas[h]):
        m = re.match(r"^(\d{4})(?:\.0)?(?:\s*\(p\))?$", str(v).strip())
        if m and int(m.group(1)) >= DESDE:
            cols[int(m.group(1))] = j
    if not cols or sorted(cols) != list(range(DESDE, max(cols) + 1)):
        raise FuenteError(f"los años del cuadro no son consecutivos: {sorted(cols)}")
    anios, serie, bloque = sorted(cols), {}, None
    for f in filas[h + 1:]:
        r = norm(next((str(v) for v in f if isinstance(v, str) and v.strip()), ""))
        if r in ("SECTOR PUBLICO", "SECTOR PRIVADO"):
            bloque = "publico" if r == "SECTOR PUBLICO" else "privado"
        clave = "total" if r == "TOTAL" else FILAS.get(bloque, {}).get(r)
        if not clave or clave in serie:      # la primera vez que aparece en su bloque es la buena
            continue
        valores = [f[cols[a]] for a in anios]
        if any(not isinstance(v, (int, float)) for v in valores):
            raise FuenteError(f"«{r}» trae celdas sin número: {valores}")
        serie[clave] = [v * TC for v in valores]
    faltan = {"total", *FILAS["publico"].values(), *FILAS["privado"].values()} - set(serie)
    if faltan:
        raise FuenteError(f"faltan filas del cuadro: {sorted(faltan)}")
    return anios, serie


def main() -> int:
    ruta = FUENTES / "udape" / "c01030901.xls"
    crudo = descargar(URL, ruta, referer=PAGINA)
    anios, s = leer(ruta)
    s["privado.mercado_financiero"] = [a + b for a, b in zip(s.pop("privado.bonos_c"), s.pop("privado.letras_c"))]

    errores = []
    for i, a in enumerate(anios):
        bcb = sum(v[i] for k, v in s.items() if k.startswith("publico_financiero.bcb."))
        if abs(s["publico"][i] + s["privado"][i] - s["total"][i]) > TOL:
            errores.append(f"{a}: público + privado no da el total")
        if abs(bcb - s["publico_financiero.bcb"][i]) > TOL:
            errores.append(f"{a}: los papeles del BCB suman {bcb:,.1f} y el cuadro dice {s['publico_financiero.bcb'][i]:,.1f}")
        partes = s["privado.afps"][i] + s["privado.mercado_financiero"][i] + s["privado.fondos"][i]
        if not -TOL < s["privado"][i] - partes < 60:       # queda el Tesoro Directo (Bs 41 MM en 2015 y bajando)
            errores.append(f"{a}: el sector privado no cierra con sus partes")
    mensual, comunes, peor = json.loads((DATA / "deuda_interna.json").read_text(encoding="utf-8")), [], 0.0
    for i, a in enumerate(anios):
        if f"{a}-12" in mensual["meses"]:
            j = mensual["meses"].index(f"{a}-12")
            comunes.append(a)
            for k, v in (("total", mensual["total"][j]), ("publico_financiero.bcb", mensual["series"]["publico_financiero.bcb"][j]),
                         ("privado", mensual["series"]["privado"][j])):
                peor = max(peor, abs(s[k][i] - v))
                if abs(s[k][i] - v) > TOL:
                    errores.append(f"{a}: {k} da {s[k][i]:,.1f} y la serie mensual del Ministerio {v:,.1f}")
    if errores:
        raise FuenteError(" · ".join(errores[:4]))

    guardar_json("deuda_interna_anual.json", {
        "meta": {"indicador": "Deuda interna del TGN por tenedor, saldo a fin de año",
                 "unidad": "millones de bolivianos",
                 "fuente": "UDAPE, Dossier de Estadísticas, con datos del Ministerio de Economía y Finanzas Públicas",
                 "url": URL, "pagina": PAGINA, "ultimo_anio": anios[-1],
                 "tipo_de_cambio": TC, "coincide_con_la_mensual": comunes,
                 "nota": "La fuente publica en dólares; se vuelve a bolivianos al mismo tipo de cambio con que se convirtió "
                         "(Bs 6,86, fijo desde noviembre de 2011)."},
        "anios": anios, "total": [round(v, 1) for v in s.pop("total")],
        "series": {k: [round(x, 1) for x in v] for k, v in s.items()},
    })
    registrar("deuda_interna_anual", url=URL, huella=huella(crudo), ultimo_dato=str(anios[-1]))
    print(f"   deuda interna TGN, cierres {anios[0]}–{anios[-1]}; coincide con la mensual en {comunes} (peor diferencia: Bs {peor:.1f} MM)")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (FuenteError, OSError, xlrd.XLRDError) as e:
        publicado = (DATA / "deuda_interna_anual.json").exists()
        print(f"{'::warning::queda lo publicado' if publicado else 'ERROR'} — deuda interna anual (UDAPE): {e}")
        sys.exit(0 if publicado else 1)
