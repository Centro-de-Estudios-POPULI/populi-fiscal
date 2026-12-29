# Monitor Fiscal — Centro de Estudios POPULI

Las cuentas del Estado boliviano desde 2017: resultado fiscal, ingresos y gastos, deuda
externa e interna, financiamiento del Banco Central y riesgo país. Los gráficos
(`embed/`) se incrustan en <https://populi.org.bo/monitor-fiscal/>.

## Cómo se actualiza

```
pip install -r scraper/requirements.txt
python scraper/actualizar.py            # todo
python scraper/actualizar.py --diario   # sólo riesgo país + derivados
```

La Action `actualizar.yml` corre el riesgo país los días hábiles y todo lo demás los
lunes y jueves, y commitea `data/` aunque algún scraper falle (el WAF del BCB rechaza
de vez en cuando a los runners de GitHub: esa fuente conserva su último dato bueno).

## Fuentes y salidas

| Script | Fuente | Salida | Frecuencia |
|---|---|---|---|
| `embi.py` | BCRD, serie histórica del spread EMBI | `embi.json` | diaria |
| `pib.py` | INE, PIB nominal trimestral, referencia 2017 | `pib.json` | trimestral |
| `spnf.py` | MEFP, operaciones consolidadas SPNF / GG / EP | `spnf.json` | mensual |
| `bcb_financiamiento.py` | BCB, financiamiento neto al sector público | `bcb_financiamiento.json` | mensual |
| `bcb_osf.py` | BCB, cuentas monetarias de otras sociedades financieras | `bcb_osf.json` | mensual |
| `deuda_externa.py` | BCB, deuda externa pública (8 cuadros) | `deuda_externa.json` | trimestral |
| `deuda_externa_tgn.py` | MEFP, deuda externa del TGN por acreedor | `deuda_externa_tgn.json` | mensual |
| `deuda_interna.py` | MEFP, deuda interna del TGN por tenedor | `deuda_interna.json` | mensual, desde dic-2022 |
| `deuda_interna_anual.py` | UDAPE (Dossier, cuadro 1.3.9.1), con datos del MEFP | `deuda_interna_anual.json` | anual, desde 2015 |
| `aps_cartera.py` | APS, cartera de los Fondos del SIP (PDF mensual) | `sip_cartera.json` | mensual |
| `conciliar.py` | cruce BCB ↔ MEFP | `conciliacion.json`, `salidas/conciliacion.txt` | — |
| `indicadores.py` | ratios, acumulados, encabezado | `indicadores.json` | — |

`data/_registro.json` guarda, por fuente, la URL, la huella del archivo y hasta qué
período llega.

## Que una serie no se quede sin meses

- **El listado del MEFP** se recorre completo: su buscador pagina con empates y perdía archivos
  (así faltaban enero–noviembre de 2025 en la deuda interna). Si una página repite, se pide año
  por año, y siempre se suman los archivos que ya se conocían.
- **La serie no encoge**: si una lectura trae menos períodos que los ya publicados, la corrida
  falla antes de guardar.
- **La APS** publica algunos PDF escaneados o con la letra diminuta: `aps_cartera.py` los lee
  (el escaneado, con Tesseract) y exige que cada mes sume su propio total. Para volver a leer
  un mes: `python aps_cartera.py 2026-07`, o la Action con `meses_aps`.
- **El BCB** a veces deja una celda en `#REF!`: se recupera por diferencia contra el subtotal
  sólo si falta una parte, y queda anotado en `meta.celdas_recuperadas`.

## Decisiones metodológicas

- **Desde 2017**: el PIB nominal con año de referencia 2017 empieza ahí; mezclar bases
  cambiaría cualquier ratio sin que la política fiscal cambie.
- **Resultado primario** = resultado global + intereses (externos e internos).
- **Deuda en dólares → bolivianos**: Bs 6,86 por dólar (oficial de compra) hasta el
  26-jun-2026; desde entonces, el tipo de cambio oficial vigente (repositorio Dolar_Bolivia).
- **Deuda bruta del TGN** = externa (MEFP) + interna (MEFP), incluida la deuda con el BCB. Antes de
  las series mensuales del MEFP: interna de UDAPE y externa del Gobierno Central según el BCB.
- **Deuda interna, cierres de UDAPE**: el cuadro está en dólares; se vuelve a bolivianos a Bs 6,86,
  el tipo de cambio con que se convirtió. Coincide con los boletines del MEFP y con la mensual.
- **Fondos de pensiones en bolivianos**: la APS publica en dólares y desde junio de 2026 convierte
  al tipo de cambio nuevo; se usa ese mismo tipo de cambio, medido con un bono testigo.
- **Riesgo país**: los saltos del promedio regional que produce un solo país se detectan y se
  explican junto al gráfico (`saltos_de_un_pais`); la serie no se corrige.
- El año en curso se compara en bolivianos hasta que el INE publique su PIB.

## Lo que las fuentes no permiten (declarado en el monitor)

- Deuda interna del TGN **mes a mes** antes de diciembre de 2022: sólo hay cierres de año.
- Deuda externa del TGN por acreedor (con China aparte) antes de diciembre de 2020.
- Cuánto de la deuda del TGN tienen los fondos de pensiones: el MEFP la registra dentro
  de «Mercado financiero (subasta)». Se aproxima con la cartera del SIP que publica la APS
  (valor de mercado: la columna nominal cambió de definición con el traspaso a la Gestora).
- La moneda de los recursos de alta liquidez de los fondos y, de mayo a agosto de 2023, el
  detalle de sus inversiones en el exterior (el PDF trae sólo el total).
- La brecha entre el crédito bruto del BCB al Gobierno Central y la deuda del TGN con el BCB
  que informa el MEFP: creció de Bs 645 millones (2015) a 6.414 (2020) y desde entonces es
  estable (6.100–7.900).
