# squadra-clima

Coleta diária automática (GitHub Actions) que alimenta o **Relatório Diário · Clima & Hidrologia** da Squadra Energia.

## O que é coletado (todo dia, ~06:40 BRT)

| Bloco | Fonte | Saída |
|---|---|---|
| Previsão de chuva por bacia (rodada 00z) | GFS 0,25° e GEFS média (NOAA/NOMADS), ECMWF IFS, ECMWF ENS (51 membros) e ECMWF AIFS (ECMWF Open Data) | `data/previsoes/<rodada>_<modelo>.json` |
| Alta pressão no SE/CO (crista em 500 hPa + tempo seco nas cabeceiras): dias por modelo e probabilidade de 5+ dias seguidos | ECMWF ENS (50 membros), IFS, AIFS e GFS; referência NCEP/DOE R2 1991–2020 | `latest.json → alta_pressao`, `data/alta_pressao/<rodada>.json` |
| Chuva observada por bacia | MERGE/CPTEC (reserva: CPC Unified Gauge/NOAA) | `data/observado/<dia>.json` |
| Chuva observada por bacia, 2ª fonte | NASA GPM IMERG Late (reserva: Early), GeoTIFF "1day" 0,1° da PPS, mesma janela 12Z→12Z; precisa do secret `IMERG_EMAIL` | `data/observado_imerg/<dia>.json` |
| Realizado D-1 x previsto | observado do último dia x rodada 00z do dia anterior (lead 12–36h) | `latest.json → verificacao_d1` |
| Acumulado do mês e % da climatologia | soma do observado + `data/climatologia_bacias.csv` | `latest.json → acumulado_mes` |
| EAR, ENA e carga | ONS – Dados Abertos | `latest.json → ear / ena / carga` |
| PLD horário (média diária) | CCEE – Dados Abertos | `latest.json → pld` |
| ENOS (Niño 1+2, 3, 3.4, 4) | NOAA CPC (semanal, base 1991-2020) | `latest.json → enso` |
| Séries diárias para o semanal e o mensal: ENA, EAR, carga verificada, **carga programada** (API de Carga do ONS), CMO, eólica verificada e programada | ONS – Dados Abertos e API de Carga | `data/series/ons_diario.json` |

Consolidado: `data/latest.json` (máquina) e `data/latest.md` (leitura rápida). Log da última execução: `data/ultimo_log.txt`.

## Convenções
- Janelas diárias 12Z→12Z, rotuladas pela data final (mesma convenção do MERGE).
- Semana 1 = dias 1–7; semana 2 = dias 8–14 a partir da rodada 00z.
- Bacias: contornos **aproximados** (`clima/bacias.py`). Para usar contornos oficiais, grave `data/bacias.geojson` (properties.nome igual aos nomes das bacias).
- Climatologia mensal: preencher `data/climatologia_bacias.csv` (out e nov já preenchidos).

## IMERG (segunda fonte de realizado)
1. Cadastre um e-mail na PPS/NASA: https://registration.pps.eosdis.nasa.gov (gratuito; o e-mail é usuário e senha).
2. No GitHub: Settings → Secrets and variables → Actions → **New repository secret** `IMERG_EMAIL` com esse e-mail.
3. A coleta grava `data/observado_imerg/<dia>.json`, prefere o Late (~14h de latência) e troca o Early pelo Late quando ele sair.
O desvio e o erro dos modelos continuam calculados contra o MERGE; o IMERG entra como coluna de comparação na tabela D-1.

## Rodar manualmente
GitHub → **Actions** → *Coleta diária de clima* → **Run workflow** (opcionalmente com uma data).

## Relatório em PDF
```
python -m relatorio.base data/latest.json base.json        # tabelas e números a partir da coleta
# (completar os campos [PREENCHER] com a pesquisa do dia)
python -m relatorio.gerar_relatorio base.json Squadra_Clima_Hidrologia_AAAA-MM-DD.pdf
```

## Relatórios semanal e mensal
Saem do mesmo gerador de PDF, com dados do repositório: chuva observada (MERGE e IMERG),
previsões arquivadas (acerto dos modelos por antecedência e por região), séries do ONS
(`data/series/ons_diario.json`, complementadas pelo histórico do git de `data/latest.json`)
e a última coleta para a perspectiva. Precisa de clone **com histórico** (sem `--depth 1`).

```
python -m relatorio.periodico semanal base_semanal.json   # semana anterior (seg–dom)
python -m relatorio.periodico mensal  base_mensal.json    # mês anterior
#   opções: --ref AAAA-MM-DD (data de emissão) ou --ini/--fim para um período qualquer
# (completar os campos [PREENCHER], inclusive "resumo_cliente")
python -m relatorio.gerar_relatorio base_semanal.json Squadra_Clima_Semanal_AAAA-MM-DD.pdf
python -m relatorio.gerar_relatorio base_semanal.json Squadra_Clima_Semanal_AAAA-MM-DD_cliente.pdf --cliente
```
A versão `--cliente` tira as seções marcadas como internas (acerto dos modelos) e a leitura para o trading.
