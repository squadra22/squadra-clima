# Coleta squadra-clima — 2027-01-01
Gerado em 2027-01-01T17:40 UTC

## Status das fontes
- **gfs**: ok (rodada 2027010100)
- **gefs**: ok (rodada 2027010100)
- **ecmwf**: ok (rodada 2027010100)
- **ecmwf_ens**: ok (rodada 2027010100)
- **aifs**: ok (rodada 2027010100)
- **observado**: ok (0 dia(s) novo(s))
- **ear**: erro: 404 Client Error: Not Found for url: https://ons-aws-prod-opendata.s3.amazonaws.com/dataset/ear_subsistema_di/EAR_DIARIO_SUBSISTEMA_2027.csv
- **ena**: erro: 404 Client Error: Not Found for url: https://ons-aws-prod-opendata.s3.amazonaws.com/dataset/ena_subsistema_di/ENA_DIARIO_SUBSISTEMA_2027.csv
- **carga**: erro: 404 Client Error: Not Found for url: https://ons-aws-prod-opendata.s3.amazonaws.com/dataset/carga_energia_di/CARGA_ENERGIA_2027.csv
- **pld**: erro: HTTP 403 sem JSON em https://dadosabertos.ccee.org.br/api/3/action/package_show?id=pld_horario: '<meta charset="UTF-8"><title>Acesso bloqueado</title><link rel=icon href=data:,>\n<style>body{font:13px Arial;color:#555;max-width:580px;margin:12px auto;padding:10px}b{color:#0d0a6e}i{color:#888;font-'
- **enso**: ok
- **cmo**: ok
- **vento_gfs**: ok (rodada 2026101400)
- **vento_ecmwf**: ok (rodada 2026101400)
- **vento_aifs**: ok (rodada 2026101400)
- **eolica**: erro: 404 Client Error: Not Found for url: https://ons-aws-prod-opendata.s3.amazonaws.com/dataset/balanco_energia_subsistema_ho/BALANCO_ENERGIA_SUBSISTEMA_2027.csv
- **eolica_prev_ons**: ok
- **imerg**: ok (1 dia(s) novo(s))
- **series**: parcial (erro em ena, ear, carga, eolica)
- **alta_ens**: ok (rodada 2027010100)
- **alta_ecmwf**: ok (rodada 2027010100)
- **alta_aifs**: ok (rodada 2027010100)
- **alta_gfs**: ok (rodada 2027010100)

## ENOS (CPC, semana 23DEC2026)
Niño 1+2 +5.2 · Niño 3 +4.9 · Niño 3.4 +3.6 (+0.0 na semana) · Niño 4 +1.4 °C

## Chuva observada 2026-12-31 x prevista (rodada 2026123000) — mm
| Bacia | MERGE | IMERG | GFS | GEFS | ECMWF | AIFS | Desvio |
|---|---|---|---|---|---|---|---|
| Jacuí | 22.5 | 14 | 12.2 | 19.8 | 22.6 | 20.1 | 3.8 |
| Uruguai | 17.3 | 15.7 | 7.8 | 12.9 | 13.9 | 19.1 | 3.9 |
| Iguaçu | 9.9 | 6.9 | 2.2 | 2.8 | 3.8 | 8.2 | 5.7 |
| Baixo Paraná | 24.8 | 10.9 | 4.9 | 7.7 | 13.5 | 16.6 | 14.1 |
| Alto Paraná | 6.6 | 6.1 | 0 | 0 | 1.1 | 2.4 | 5.7 |
| Paranapanema | 0.1 | 0 | 0 | 0 | 0.1 | 0 | 0.1 |
| Tietê | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Baixo Grande | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Alto Grande | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| Baixo Paranaíba | 0.1 | 0 | 0 | 0 | 0 | 0 | 0.1 |
| Alto Paranaíba | 0 | 0.1 | 0 | 0 | 0.1 | 0.1 | -0.1 |
| Alto São Francisco | 0 | 0 | 0 | 0 | 0.1 | 0 | 0 |
| Alto Tocantins | 0.1 | 1.2 | 0 | 0.1 | 0.3 | 0.3 | -0.1 |
| Madeira | 4.7 | 6.4 | 6 | 6.6 | 8.2 | 9.8 | -2.9 |
| Médio São Francisco | 0 | 3.4 | 0 | 0.1 | 0.5 | 0.1 | -0.2 |
| Baixo São Francisco | 0.1 | 0.2 | 0 | 0.1 | 0.5 | 0.1 | -0.1 |
| Baixo Tocantins | 36.4 | 20.5 | 2.3 | 4.6 | 10.8 | 12 | 29 |
| Araguaia | 5 | 6.1 | 1.5 | 1.4 | 3.7 | 4.6 | 2.2 |
| Xingu | 5.3 | 5.7 | 4.4 | 4.8 | 5.4 | 5.1 | 0.4 |

## Previsão por região — semana 1 (dias 1–7) / semana 2 (dias 8–14), mm
| Região | GFS | GEFS (média) | ECMWF IFS | ECMWF ENS | ECMWF AIFS |
|---|---|---|---|---|---|
| Sul (Iguaçu/Uruguai/Jacuí) | 45.4 / 31.9 | 53.2 / 50.3 | 41.4 / n/d | 38.3 / 42.5 | 41 / 28 |
| SE fio d'água (Paraná/Paranapanema/Tietê) | 41.5 / 40.4 | 40.8 / 55 | 49.5 / n/d | 44.2 / 59.1 | 42.4 / 35 |
| SE cabeceiras (Grande/Paranaíba/Alto SF) | 57.5 / 112 | 39.5 / 82 | 69.3 / n/d | 55.6 / 95.9 | 51.9 / 78.4 |
| Alto Tocantins | 37.3 / 57.5 | 24.5 / 45.5 | 53.7 / n/d | 44.4 / 84.7 | 50.1 / 88.1 |
| Madeira | 42.2 / 59.9 | 38.2 / 44.4 | 61.7 / n/d | 57.3 / 64.8 | 51.9 / 80.9 |
| Norte (Tocantins/Xingu) | 36.5 / 59.3 | 32.3 / 37.6 | 59.7 / n/d | 50.2 / 69.1 | 56.9 / 67.6 |
| Nordeste (São Francisco) | 22.6 / 31.1 | 16.6 / 21.5 | 26.9 / n/d | 26.1 / 50.2 | 23 / 42.1 |

## Alta pressão no SE/CO (ECMWF ENS, rodada 2027010100)
Probabilidade de 5+ dias seguidos em 14 dias: 0% (3+ dias: 0%)
Por dia: 02/01 0% · 03/01 0% · 04/01 0% · 05/01 0% · 06/01 0% · 07/01 0% · 08/01 0% · 09/01 0% · 10/01 0% · 11/01 0% · 12/01 0% · 13/01 0% · 14/01 0% · 15/01 0%

## EAR (%)
- Nordeste: {"data": "2026-12-30", "pct": 56.6, "var_7d": -2.0}
- Norte: {"data": "2026-12-30", "pct": 40.9, "var_7d": -1.4}
- SE/CO: {"data": "2026-12-30", "pct": 61.2, "var_7d": -0.2}
- Sul: {"data": "2026-12-30", "pct": 88.1, "var_7d": 1.6}

## ENA (% MLT)
- Norte: {"data": "2026-12-30", "mwmed": 4231.0, "pct_mlt": 50.0, "pct_mlt_mes": 44.8}
- Nordeste: {"data": "2026-12-30", "mwmed": 4048.0, "pct_mlt": 44.2, "pct_mlt_mes": 47.0}
- Sul: {"data": "2026-12-30", "mwmed": 20278.0, "pct_mlt": 264.8, "pct_mlt_mes": 209.2}
- SE/CO: {"data": "2026-12-30", "mwmed": 46659.0, "pct_mlt": 98.2, "pct_mlt_mes": 133.5}

## CMO ONS (2027-01-01)
- Norte: média 23.27 R$/MWh
- Nordeste: média 0.04 R$/MWh
- Sul: média 0.04 R$/MWh
- SE/CO: média 0.05 R$/MWh
