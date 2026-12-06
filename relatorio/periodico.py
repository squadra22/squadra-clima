"""Esqueleto dos relatórios SEMANAL e MENSAL de Clima & Hidrologia.

Uso:
  python -m relatorio.periodico semanal saida.json [--ref AAAA-MM-DD] [--ini AAAA-MM-DD --fim AAAA-MM-DD]
  python -m relatorio.periodico mensal  saida.json [--ref AAAA-MM-DD] [--ini ... --fim ...]

Período padrão (a partir de --ref, padrão = hoje):
  semanal  segunda a domingo da semana anterior (dias rotulados pela data final da janela 12Z→12Z)
  mensal   mês anterior completo

Como no diário, TABELAS, KPIs e GRÁFICOS saem direto dos dados do repositório (sem
transcrição manual): chuva observada (data/observado, data/observado_imerg), previsões
arquivadas (data/previsoes), séries do ONS (data/series/ons_diario.json + histórico do
git de data/latest.json) e a última coleta (data/latest.json) para a perspectiva.
Os campos [PREENCHER: ...] são completados pela pesquisa da semana/mês. Seções com
"interno": true, imagens com "cliente": false, os bullets técnicos (substituídos por
"bullets_cliente", se houver) e a leitura para o trading ficam fora da versão para clientes
(python -m relatorio.gerar_relatorio base.json saida.pdf --cliente).
"""
import argparse
import calendar
import datetime as dt
import json
import os

from clima.bacias import GRUPOS, REGIOES
from . import graficos_periodo as G
from . import historico as H
from .base import _tab_semana, br, n, rodada_txt, sec_enos

SUBS = ("SE/CO", "Sul", "Nordeste", "Norte")
MODS = ("gfs", "gefs", "ecmwf", "aifs")
NOME = {"gfs": "GFS", "gefs": "GEFS", "ecmwf": "ECMWF IFS", "ecmwf_ens": "ECMWF ENS", "aifs": "AIFS"}
MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
MESES_NOME = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro",
              "outubro", "novembro", "dezembro"]
CABECEIRAS = REGIOES["SE cabeceiras (Grande/Paranaíba/Alto SF)"]


# ---------------- período ----------------
def periodo(tipo, ref):
    if tipo == "semanal":
        fim = ref - dt.timedelta(days=ref.weekday() + 1)  # domingo anterior
        ini = fim - dt.timedelta(days=6)
        ant_fim, ant_ini = ini - dt.timedelta(days=1), ini - dt.timedelta(days=7)
    else:
        fim = ref.replace(day=1) - dt.timedelta(days=1)
        ini = fim.replace(day=1)
        ant_fim = ini - dt.timedelta(days=1)
        ant_ini = ant_fim.replace(day=1)
    return ini, fim, ant_ini, ant_fim


def dias_entre(ini, fim):
    return [(ini + dt.timedelta(days=i)).isoformat() for i in range((fim - ini).days + 1)]


def media(vals):
    vals = [v for v in vals if v is not None]
    return sum(vals) / len(vals) if vals else None


def pct(v, sinal=True):
    return f"{n(v, 1, sinal)}%" if v is not None else "n/d"


# ---------------- chuva realizada ----------------
def climatologia():
    """mm/mês por bacia (data/climatologia_bacias.csv: bacia;jan;...;dez)."""
    import csv
    out, p = {}, os.path.join(H.DATA, "climatologia_bacias.csv")
    if os.path.exists(p):
        with open(p, encoding="utf-8") as fh:
            for row in csv.DictReader(fh, delimiter=";"):
                out[row["bacia"]] = {k: float(v) for k, v in row.items() if k != "bacia" and v}
    return out


def clima_periodo(clim, bacia, ini, fim):
    """Climatologia (mm) proporcional aos dias do período; None se faltar algum mês."""
    tot = 0.0
    for d in dias_entre(ini, fim):
        d = dt.date.fromisoformat(d)
        c = clim.get(bacia, {}).get(MESES[d.month - 1])
        if c is None:
            return None
        tot += c / calendar.monthrange(d.year, d.month)[1]
    return tot


def soma_obs(obs, bacias, dias):
    """Soma por bacia no período e número de dias com dado (por bacia)."""
    out = {}
    for b in bacias:
        vals = [obs[d].get(b) for d in dias if d in obs and obs[d].get(b) is not None]
        out[b] = (sum(vals), len(vals)) if vals else (None, 0)
    return out


def sec_chuva(obs, imerg, clim, ini, fim, ant_ini, ant_fim, tipo):
    dias, dias_ant = dias_entre(ini, fim), dias_entre(ant_ini, ant_fim)
    bacias = [b for g in GRUPOS.values() for b in g]
    S, Si, Sa = soma_obs(obs, bacias, dias), soma_obs(imerg, bacias, dias), soma_obs(obs, bacias, dias_ant)
    n_dias = len(dias)
    faltam = sorted({d for d in dias if d not in obs})
    linhas = []
    for grupo, bs in GRUPOS.items():
        linhas.append([grupo])
        for b in bs:
            v, k = S[b]
            vi, ki = Si[b]
            c = clima_periodo(clim, b, ini, fim)
            va, ka = Sa[b]
            ca = clima_periodo(clim, b, ant_ini, ant_fim)
            maior = max(((obs[d].get(b) or 0, d) for d in dias if d in obs), default=(None, None))
            linhas.append([b, n(v, 1), n(vi, 1) if ki == k and ki else "n/d",
                           n(c, 0) if c is not None else "n/d",
                           f"{n(100 * v / c)}%" if (v is not None and c) else "n/d",
                           f"{n(100 * va / ca)}%" if (va is not None and ca and ka == len(dias_ant)) else "n/d",
                           f"{n(maior[0], 1)} ({br(maior[1])})" if maior[1] else "n/d"])
    rot_ant = "Semana anterior" if tipo == "semanal" else "Mês anterior"
    nota = (f"Chuva em mm, média na bacia, soma das janelas diárias 12Z→12Z rotuladas de {br(ini.isoformat())} a "
            f"{br(fim.isoformat())} ({n_dias} dias). Realizado: MERGE/CPTEC; IMERG (NASA GPM) só quando cobre todos os "
            "dias. Climatologia do período: normal mensal de data/climatologia_bacias.csv proporcional aos dias; "
            f"'n/d' quando o mês não tem normal cadastrada. {rot_ant} em % da climatologia.")
    if faltam:
        nota += f" Dias sem MERGE no período: {', '.join(br(d) for d in faltam)}."
    return {"titulo": "Chuva realizada no período", "tabela": {
        "colunas": ["Bacia", "MERGE (mm)", "IMERG (mm)", "Clima do período", "% clima", f"{rot_ant} % clima",
                    "Maior dia (mm)"],
        "larguras": [2.0, 1.0, 1.0, 1.1, 0.9, 1.2, 1.3], "linhas": linhas, "nota": nota},
        "bullets": ["[PREENCHER: onde choveu acima/abaixo do normal; cabeceiras com reservatório (Grande, Paranaíba, "
                    "Alto SF, Alto Tocantins) x fio d'água (Iguaçu, Paraná, Paranapanema); divergências MERGE x IMERG]"]}


def tab_semanas_mes(obs, ini, fim):
    """Mensal: chuva por região em cada bloco de 7 dias do mês."""
    blocos, d = [], ini
    while d <= fim:
        f = min(d + dt.timedelta(days=6), fim)
        blocos.append((d, f)); d = f + dt.timedelta(days=1)
    cols = ["Região"] + [f"{br(a.isoformat())}–{br(b.isoformat())}" for a, b in blocos] + ["Mês"]
    linhas = []
    for reg, bs in REGIOES.items():
        row = [reg]
        tot = []
        for a, b in blocos + [(ini, fim)]:
            s = soma_obs(obs, bs, dias_entre(a, b))
            v = media([x for x, _ in s.values()])
            row.append(n(v)); tot.append(v)
        linhas.append(row)
    return {"titulo": "Chuva por semana do mês (mm, média das bacias da região)", "colunas": cols, "linhas": linhas,
            "larguras": [2.6] + [1] * (len(cols) - 1)}


# ---------------- acerto dos modelos ----------------
def verificar(obs, ini, fim, leads=range(1, 8)):
    """Erro diário por modelo e antecedência (dias) contra o MERGE, todas as bacias."""
    cache, pares = {}, []
    for d in dias_entre(ini, fim):
        if d not in obs:
            continue
        dd = dt.date.fromisoformat(d)
        for L in leads:
            rod = (dd - dt.timedelta(days=L)).strftime("%Y%m%d") + "00"
            for m in MODS:
                k = (rod, m)
                if k not in cache:
                    cache[k] = H.previsao(rod, m)
                P = cache[k]
                prev = (P or {}).get("diario", {}).get(d) or {}
                for b, o in obs[d].items():
                    if o is not None and prev.get(b) is not None:
                        pares.append((m, L, b, o, prev[b]))
    mae, vies = {}, {}
    for m in MODS:
        for L in leads:
            ps = [(o, p) for mm, l, _, o, p in pares if mm == m and l == L]
            if ps:
                mae.setdefault(m, {})[L] = sum(abs(p - o) for o, p in ps) / len(ps)
                vies.setdefault(m, {})[L] = sum(p - o for o, p in ps) / len(ps)
    reg = {}
    for r, bs in REGIOES.items():
        for m in MODS:
            ps = [(o, p) for mm, l, b, o, p in pares if mm == m and b in bs and l <= 5]
            if ps:
                reg.setdefault(r, {})[m] = (sum(abs(p - o) for o, p in ps) / len(ps), sum(p - o for o, p in ps) / len(ps))
    return mae, vies, reg, len(pares)


def acumulado_previsto(obs, ini, fim):
    """Chuva prevista em blocos de 7 dias (semana 1 da rodada da véspera de cada bloco) x realizada, por região."""
    blocos, d = [], ini
    while d + dt.timedelta(days=6) <= fim:
        blocos.append(d); d += dt.timedelta(days=7)
    if not blocos:
        return None, []
    real = {r: 0.0 for r in REGIOES}
    prev = {m: {r: 0.0 for r in REGIOES} for m in MODS + ("ecmwf_ens",)}
    p10 = {r: 0.0 for r in REGIOES}
    p90 = {r: 0.0 for r in REGIOES}
    falta, rodadas = set(), []
    for b0 in blocos:
        rod = (b0 - dt.timedelta(days=1)).strftime("%Y%m%d") + "00"
        rodadas.append(rod)
        s = soma_obs(obs, [x for bs in REGIOES.values() for x in bs], dias_entre(b0, b0 + dt.timedelta(days=6)))
        for r, bs in REGIOES.items():
            real[r] += media([s[x][0] for x in bs if s[x][1] == 7]) or 0
        for m in prev:
            P = H.previsao(rod, m)
            if not P or not P.get("semana1"):
                falta.add(m); continue
            for r, bs in REGIOES.items():
                prev[m][r] += media([P["semana1"].get(x) for x in bs]) or 0
                if m == "ecmwf_ens":
                    p10[r] += media([P.get("semana1_p10", {}).get(x) for x in bs]) or 0
                    p90[r] += media([P.get("semana1_p90", {}).get(x) for x in bs]) or 0
    ordem = [m for m in ("gfs", "gefs", "ecmwf", "ecmwf_ens", "aifs") if m not in falta]
    linhas = []
    for r in REGIOES:
        row = [r, n(real[r])]
        for m in ordem:
            v = prev[m][r]
            erro = (f" ({n(100 * (v / real[r] - 1), 0, True)}%)" if real[r] >= 5 else "")
            row.append(n(v) + (f" [{n(p10[r])}–{n(p90[r])}]" if m == "ecmwf_ens" else "") + erro)
        linhas.append(row)
    tit = ("Previsto na véspera da semana x realizado (mm, semana 1 da rodada 00z)" if len(blocos) == 1 else
           f"Previsto x realizado em {len(blocos)} semanas encadeadas (mm; cada semana com a rodada da véspera)")
    return {"titulo": tit, "colunas": ["Região", "Realizado"] + [NOME[m] + (" [p10–p90]" if m == "ecmwf_ens" else "")
                                                                  for m in ordem],
            "linhas": linhas, "larguras": [2.4, 0.9] + [1.5 if m == "ecmwf_ens" else 1.05 for m in ordem],
            "nota": (f"Rodadas: {', '.join(rodada_txt(x) for x in rodadas)}. Entre parênteses, erro do total previsto "
                     "em % do realizado (omitido quando choveu menos de 5 mm). Faltaram arquivos de: "
                     f"{', '.join(NOME[m] for m in sorted(falta)) or 'nenhum'}.")}, rodadas


def sec_modelos(obs, ini, fim, pasta, tipo):
    mae, vies, reg, _ = verificar(obs, ini, fim)
    tabs, imgs = [], []
    if mae:
        leads = sorted({l for s in mae.values() for l in s})
        linhas = []
        for m in MODS:
            if m in mae:
                linhas.append([NOME[m]] + [f"{n(mae[m].get(L), 1)} ({n(vies[m].get(L), 1, True)})" for L in leads])
        tabs.append({"titulo": "Erro absoluto médio por antecedência, mm/dia por bacia (entre parênteses, viés)",
                     "colunas": ["Modelo"] + [f"D+{L}" for L in leads], "linhas": linhas,
                     "larguras": [1.4] + [1] * len(leads),
                     "nota": "D+1 = rodada 00z da véspera (antecedência de 12 a 36 h); D+7 = rodada de 7 dias antes. "
                             "Viés > 0: o modelo previu mais chuva do que o MERGE registrou. Todas as bacias e dias do período."})
        f = G.erro_por_antecedencia(mae, os.path.join(pasta, f"{tipo}_erro_modelos.png")) if tipo == "mensal" else None
        if f:
            imgs.append({"caminho": f, "legenda": "Erro absoluto médio (mm/dia por bacia) por antecedência, no período."})
    if reg:
        linhas = []
        for r, x in reg.items():
            melhor = min(x, key=lambda m: x[m][0])
            linhas.append([r] + [f"{n(x[m][0], 1)} ({n(x[m][1], 1, True)})" if m in x else "n/d" for m in MODS] + [NOME[melhor]])
        tabs.append({"titulo": "Erro por região, antecedências de 1 a 5 dias: mm/dia (viés)",
                     "colunas": ["Região"] + [NOME[m] for m in MODS] + ["Melhor"], "linhas": linhas,
                     "larguras": [2.6, 1, 1, 1, 1, 1]})
    acum, _ = acumulado_previsto(obs, ini, fim)
    if acum:
        tabs.append(acum)
    if not tabs:
        return {"titulo": "Acerto dos modelos", "interno": True,
                "paragrafos": ["Sem previsões arquivadas para verificar este período."]}
    return {"titulo": "Acerto dos modelos", "interno": True, "tabelas": tabs, "imagens": imgs,
            "bullets": ["[PREENCHER: qual modelo acertou mais e em que antecedência; vieses por região (úmido/seco); "
                        "em qual modelo confiar para a próxima semana — marcar interpretação]"]}


# ---------------- ONS: hidrologia, carga, preço, eólica ----------------
def _serie(dias, campo, sub, ini, fim, chave=None):
    out = []
    for d in dias_entre(ini, fim):
        v = (dias.get(d, {}).get(campo) or {}).get(sub)
        if isinstance(v, dict):
            v = v.get(chave)
        if v is not None:
            out.append((d, v))
    return out


def _cob(serie, ini, fim):
    k = len(serie); tot = (fim - ini).days + 1
    return "" if k == tot else f" ({k}/{tot} dias)"


def sec_hidro(D, ini, fim, ant_ini, ant_fim, pasta, tipo):
    linhas, cobertura = [], []
    for s in SUBS:
        ena = _serie(D, "ena", s, ini, fim, "pct_mlt")
        ena_a = _serie(D, "ena", s, ant_ini, ant_fim, "pct_mlt")
        mw = _serie(D, "ena", s, ini, fim, "mwmed")
        ear = _serie(D, "ear", s, ini - dt.timedelta(days=1), fim)
        e0 = ear[0][1] if ear else None
        e1 = ear[-1][1] if ear else None
        linhas.append([s, f"{n(media([v for _, v in ena]))}%" if ena else "n/d",
                       n(media([v for _, v in mw])) if mw else "n/d",
                       f"{n(media([v for _, v in ena_a]))}%" if ena_a else "n/d",
                       f"{n(e0, 1)}% ({br(ear[0][0])})" if ear else "n/d",
                       f"{n(e1, 1)}% ({br(ear[-1][0])})" if ear else "n/d",
                       n(e1 - e0, 1, True) if ear and len(ear) > 1 else "n/d"])
        if ena:
            cobertura.append(f"{s}{_cob(ena, ini, fim)}")
    rot_ant = "semana anterior" if tipo == "semanal" else "mês anterior"
    sec = {"titulo": "Hidrologia e armazenamento", "tabela": {
        "colunas": ["Subsistema", "ENA média (% MLT)", "ENA média (MWmed)", f"ENA {rot_ant} (% MLT)", "EAR início",
                    "EAR fim", "Variação (p.p.)"],
        "larguras": [1.2, 1.1, 1.1, 1.2, 1.3, 1.3, 1.0], "linhas": linhas,
        "nota": "Fonte: ONS, Dados Abertos (ENA bruta e EAR diárias). EAR início = último dado até a véspera do período. "
                + ("Dias com dado: " + "; ".join(c for c in cobertura if "(" in c) + "." if any("(" in c for c in cobertura) else "")},
        "imagens": [], "bullets": ["[PREENCHER: tendência do EAR por subsistema; chuva em cabeceiras com reservatório x fio "
                                   "d'água; vertimentos; comparação com a ENA prevista no PMO]"]}
    f = G.hidrologia(D, ini, fim, os.path.join(pasta, f"{tipo}_hidrologia.png"))
    if f:
        sec["imagens"].append({"caminho": f, "legenda": "ENA bruta (% MLT) e EAR diárias por subsistema, ONS. "
                               "Faixa sombreada: período do relatório; antes dela, o período anterior para comparação."})
    return sec


def sec_carga(D, ini, fim, ant_ini, ant_fim, pasta, tipo):
    linhas, tem_prog = [], False
    for s in SUBS:
        real_api = dict(_serie(D, "carga_verif", s, ini, fim))
        real_ons = dict(_serie(D, "carga", s, ini, fim))
        prog = dict(_serie(D, "carga_prog", s, ini, fim))
        tem_prog = tem_prog or bool(prog)
        base_real = real_api or real_ons
        comuns = [d for d in prog if d in base_real]
        erro = (100 * (sum(prog[d] for d in comuns) / sum(base_real[d] for d in comuns) - 1)) if comuns else None
        ant = media([v for _, v in _serie(D, "carga", s, ant_ini, ant_fim)])
        r = media(list(real_ons.values()) or list(real_api.values()))
        pior = "n/d"
        if comuns:
            dp = max(comuns, key=lambda d: abs(prog[d] / base_real[d] - 1))
            pior = f"{br(dp)} ({pct(100 * (prog[dp] / base_real[dp] - 1))})"
        linhas.append([s, n(media(list(prog.values()))) if prog else "n/d", n(r) if r else "n/d",
                       pct(erro) if erro is not None else "n/d", pior,
                       n(ant) if ant else "n/d", pct(100 * (r / ant - 1)) if (r and ant) else "n/d"])
    rot_ant = "semana anterior" if tipo == "semanal" else "mês anterior"
    nota = ("Fonte: ONS. Carga verificada: base diária do ONS (carga_energia_di). Programada: API de Carga Programada do "
            "ONS (a que entra na programação diária/DESSEM), média do dia; o erro compara com a carga verificada da mesma "
            "API quando disponível. Erro > 0: o ONS programou mais carga do que a realizada.")
    if not tem_prog:
        nota += (" Carga programada ainda sem histórico no repositório: a série passa a ser gravada pela coleta diária "
                 "(data/series/ons_diario.json) a partir da próxima execução.")
    sec = {"titulo": "Carga: programada x realizada", "tabela": {
        "colunas": ["Subsistema", "Programada (MWmed)", "Realizada (MWmed)", "Erro da programação", "Dia de maior erro",
                    f"Realizada {rot_ant}", "Variação"],
        "larguras": [1.2, 1.2, 1.2, 1.1, 1.4, 1.2, 0.9], "linhas": linhas, "nota": nota},
        "imagens": [], "bullets": ["[PREENCHER: onde a carga surpreendeu (calor/frio, feriados) e o efeito no despacho e no "
                                   "CMO; tendência de carga para as próximas semanas (PMO)]"]}
    f = G.carga(D, ini, fim, os.path.join(pasta, f"{tipo}_carga.png")) if tem_prog else None
    if f:
        sec["imagens"].append({"caminho": f, "cliente": False, "legenda": "Carga diária por subsistema (GWmed): "
                               "verificada (azul) e programada pelo ONS (laranja tracejada)."})
    return sec


def sec_preco(D, ini, fim, ant_ini, ant_fim, tipo):
    linhas = []
    se = {d: v for d, v in _serie(D, "cmo", "SE/CO", ini, fim, "media")}
    for s in SUBS:
        c = _serie(D, "cmo", s, ini, fim, "media")
        ca = _serie(D, "cmo", s, ant_ini, ant_fim, "media")
        mx = _serie(D, "cmo", s, ini, fim, "max")
        pld = _serie(D, "pld", s.title() if s != "SE/CO" else "Sudeste", ini, fim)
        spread = media([v - se[d] for d, v in c if d in se]) if s != "SE/CO" else None
        vals = [v for _, v in c]
        linhas.append([s, n(media(vals), 2) if vals else "n/d",
                       f"{n(min(vals), 2)} / {n(max(vals), 2)}" if vals else "n/d",
                       n(max(v for _, v in mx), 2) if mx else "n/d",
                       n(spread, 2, True) if spread is not None else "—",
                       n(media([v for _, v in ca]), 2) if ca else "n/d",
                       n(media([v for _, v in pld]), 2) if pld else "n/d"])
    rot_ant = "semana anterior" if tipo == "semanal" else "mês anterior"
    return {"titulo": "Preço: CMO e PLD", "tabela": {
        "colunas": ["Submercado", "CMO médio", "Mín / máx diário", "Máx semi-horário", "Spread x SE/CO",
                    f"CMO {rot_ant}", "PLD médio (CCEE)"],
        "larguras": [1.2, 1.0, 1.4, 1.1, 1.1, 1.2, 1.1], "linhas": linhas,
        "nota": "R$/MWh. CMO: ONS, semi-horário (média do dia, e médias dos dias do período). Spread = CMO do "
                "submercado − CMO do SE/CO, média diária. PLD: CCEE (dados abertos), quando a coleta conseguiu."},
        "bullets": ["[PREENCHER: PLD da CCEE por submercado no período (média, dias no piso/teto) e spreads, com data; "
                    "o que moveu o preço; PLD de referência para a próxima semana/mês]"]}


def sec_eolica(D, ini, fim, ant_ini, ant_fim, pasta, tipo):
    linhas = []
    for s in ("Nordeste", "Sul"):
        v = dict(_serie(D, "eolica", s, ini, fim))
        p = dict(_serie(D, "eolica_prog", s, ini, fim))
        a = media([x for _, x in _serie(D, "eolica", s, ant_ini, ant_fim)])
        comuns = [d for d in p if d in v]
        erro = 100 * (sum(p[d] for d in comuns) / sum(v[d] for d in comuns) - 1) if comuns else None
        mv = media(list(v.values()))
        linhas.append([s, n(mv) if v else "n/d", n(media(list(p.values()))) if p else "n/d",
                       pct(erro) if erro is not None else "n/d", f"{len(comuns)}",
                       n(a) if a else "n/d", pct(100 * (mv / a - 1)) if (mv and a) else "n/d"])
    rot_ant = "semana anterior" if tipo == "semanal" else "mês anterior"
    sec = {"titulo": "Eólica: verificada x programada pelo ONS", "tabela": {
        "colunas": ["Subsistema", "Verificada (MWmed)", "Programada ONS (MWmed)", "Erro da programação", "Dias comparados",
                    f"Verificada {rot_ant}", "Variação"],
        "larguras": [1.1, 1.1, 1.3, 1.1, 1.0, 1.2, 0.9], "linhas": linhas,
        "nota": "Verificada: balanço de energia horário do ONS (todas as usinas). Programada: soma da geração eólica na "
                "programação diária do ONS (usinas despachadas centralizadamente), então parte do erro é diferença de cobertura."},
        "imagens": [], "bullets": ["[PREENCHER: regime de vento no período (NE e Sul), acerto da programação do ONS, "
                                   "cortes de geração (constrained-off) e efeito no PLD do NE/spreads]"]}
    f = G.eolica(D, ini, fim, os.path.join(pasta, f"{tipo}_eolica.png"))
    if f:
        sec["imagens"].append({"caminho": f, "cliente": False, "legenda": "Eólica diária (GWmed): verificada pelo ONS (azul) e programada "
                               "na programação diária do ONS (laranja tracejada)."})
    return sec


# ---------------- perspectiva ----------------
def sec_perspectiva(L, tipo):
    P = (L or {}).get("previsoes") or {}
    tabs = []
    if P:
        t1 = _tab_semana(P, "semana1", "Próximos 7 dias (semana 1), chuva acumulada em mm")
        t2 = _tab_semana(P, "semana2", "Dias 8 a 14 (semana 2), chuva acumulada em mm")
        rod = "; ".join(f"{v['modelo']} {rodada_txt(v['rodada'])}" for v in P.values())
        t2["nota"] = f"Última coleta disponível ({br(L.get('data_ref'))}); rodadas: {rod}. ECMWF ENS com p10–p90."
        tabs = [t1, t2]
    if tipo == "semanal":
        bullets = ["[PREENCHER: próximas 2 semanas — frentes, ZCAS, calor/frio, vento NE e Sul (INMET, CPTEC, Climatempo, MetSul)]",
                   "[PREENCHER: PMO/revisão da semana: ENA prevista por subsistema, carga e CMO; o que mudou x revisão anterior]"]
    else:
        bullets = ["[PREENCHER: PMO do mês seguinte (ENA % MLT, carga, CMO, EAR projetada no fim do mês)]",
                   "[PREENCHER: prognóstico sazonal para M+1 a M+3 (INMET, CPTEC, C3S/ECMWF SEAS5) — chuva e temperatura por região]",
                   "[PREENCHER: eólica e carga esperadas para o próximo mês]"]
    return {"titulo": "Perspectiva: próximas semanas" if tipo == "semanal" else "Perspectiva: próximo mês e trimestre",
            "tabelas": tabs, "bullets": bullets}


# ---------------- KPIs ----------------
def kpis(D, obs, clim, ini, fim, ant_ini, ant_fim):
    dias = dias_entre(ini, fim)
    s = soma_obs(obs, CABECEIRAS, dias)
    chuva = media([s[b][0] for b in CABECEIRAS if s[b][1] == len(dias)])
    clima = media([clima_periodo(clim, b, ini, fim) for b in CABECEIRAS]) if all(
        clima_periodo(clim, b, ini, fim) is not None for b in CABECEIRAS) else None
    ena = media([v for _, v in _serie(D, "ena", "SE/CO", ini, fim, "pct_mlt")])
    ena_a = media([v for _, v in _serie(D, "ena", "SE/CO", ant_ini, ant_fim, "pct_mlt")])
    ear = _serie(D, "ear", "SE/CO", ini - dt.timedelta(days=1), fim)
    k = [
        {"rotulo": "Chuva cabeceiras SE", "valor": f"{n(chuva)} mm" if chuva is not None else "n/d",
         "nota": f"{n(100 * chuva / clima)}% da climatologia" if (chuva is not None and clima) else "climatologia do período n/d",
         "tom": "positivo"},
        {"rotulo": "ENA SE/CO no período", "valor": f"{n(ena)}% MLT" if ena is not None else "n/d",
         "nota": f"Período anterior: {n(ena_a)}% MLT" if ena_a is not None else "", "tom": "positivo"},
        {"rotulo": "EAR SE/CO", "valor": f"{n(ear[-1][1], 1)}%" if ear else "n/d",
         "nota": f"{n(ear[-1][1] - ear[0][1], 1, True)} p.p. no período" if len(ear) > 1 else "", "tom": "neutro"},
    ]
    prog, real = [], []
    for d in dias:
        p = (D.get(d, {}).get("carga_prog") or {})
        r = (D.get(d, {}).get("carga_verif") or D.get(d, {}).get("carga") or {})
        if all(x in p for x in SUBS) and all(x in r for x in SUBS):
            prog.append(sum(p[x] for x in SUBS)); real.append(sum(r[x] for x in SUBS))
    if prog:
        k.append({"rotulo": "Carga SIN: programada x real", "valor": pct(100 * (sum(prog) / sum(real) - 1)),
                  "nota": f"Realizada {n(sum(real) / len(real) / 1000, 1)} GWmed", "tom": "neutro"})
    else:
        c = [sum(D[d]["carga"][x] for x in SUBS) for d in dias if d in D and all(x in (D[d].get("carga") or {}) for x in SUBS)]
        ca = [sum(D[d]["carga"][x] for x in SUBS) for d in dias_entre(ant_ini, ant_fim)
              if d in D and all(x in (D[d].get("carga") or {}) for x in SUBS)]
        k.append({"rotulo": "Carga SIN realizada", "valor": f"{n(media(c) / 1000, 1)} GWmed" if c else "n/d",
                  "nota": f"{pct(100 * (media(c) / media(ca) - 1))} x período anterior" if (c and ca) else "", "tom": "neutro"})
    return k


# ---------------- montagem ----------------
def montar(tipo, ref, pasta, ini=None, fim=None):
    i0, f0, ai, af = periodo(tipo, ref)
    if ini and fim:
        i0, f0 = ini, fim
        n_d = (f0 - i0).days + 1
        af = i0 - dt.timedelta(days=1)
        ai = af - dt.timedelta(days=n_d - 1) if tipo == "semanal" else af.replace(day=1)
    ini, fim, ant_ini, ant_fim = i0, f0, ai, af
    D, status_series = H.carregar()
    obs, imerg = H.observado("observado"), H.observado("observado_imerg")
    clim = climatologia()
    L = H.latest_em(ref)

    secoes = [sec_chuva(obs, imerg, clim, ini, fim, ant_ini, ant_fim, tipo)]
    if tipo == "mensal":
        secoes[0]["tabelas"] = [secoes[0].pop("tabela"), tab_semanas_mes(obs, ini, fim)]
    secoes = [sec_hidro(D, ini, fim, ant_ini, ant_fim, pasta, tipo)] + secoes
    secoes += [sec_modelos(obs, ini, fim, pasta, tipo),
               sec_carga(D, ini, fim, ant_ini, ant_fim, pasta, tipo), sec_preco(D, ini, fim, ant_ini, ant_fim, tipo),
               sec_eolica(D, ini, fim, ant_ini, ant_fim, pasta, tipo)]
    if tipo == "mensal":
        e = sec_enos(L)
        e["titulo"] = "ENOS e sazonal"
        secoes.append(e)
    secoes.append(sec_perspectiva(L, tipo))

    if tipo == "semanal":
        rotulo = f"Semana de {ini:%d/%m} a {fim:%d/%m/%Y}"
        titulo = "Relatório Semanal · Clima & Hidrologia"
    else:
        rotulo = f"{MESES_NOME[ini.month - 1].capitalize()} de {ini.year}"
        titulo = "Relatório Mensal · Clima & Hidrologia"
    return {
        "tipo": tipo, "periodo": {"ini": ini.isoformat(), "fim": fim.isoformat(),
                                  "ant_ini": ant_ini.isoformat(), "ant_fim": ant_fim.isoformat()},
        "titulo_capa": titulo, "data": rotulo, "dia_semana": f"Emitido em {ref:%d/%m/%Y}", "edicao": "",
        "status_series": status_series,
        "manchete": "[PREENCHER: 2–3 frases — o balanço do período e o que muda para preço e hidrologia]",
        "manchete_cliente": "[PREENCHER: 1–2 frases sem jargão para clientes]",
        "resumo_cliente": ["[PREENCHER: 4–5 frases curtas, sem jargão, para clientes: chuva x normal, reservatórios, "
                           "carga, preço e o que esperar; sem recomendação de compra ou venda]"],
        "kpis": kpis(D, obs, clim, ini, fim, ant_ini, ant_fim),
        "secoes": secoes,
        "leitura_trading": ["[PREENCHER: 3–5 itens por submercado (" + ("semana seguinte, mês corrente, M+1" if tipo == "semanal"
                            else "M+1, M+2, M+3, 1º tri do ano seguinte") + "); separar fato de interpretação]"],
        "fontes": [{"titulo": "Coleta squadra-clima: MERGE/CPTEC, NASA GPM IMERG, GFS/GEFS (NOAA), ECMWF IFS/ENS/AIFS "
                              "(ECMWF Open Data, CC BY 4.0), ONS Dados Abertos e API de Carga, NOAA CPC", "url": ""}],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("tipo", choices=["semanal", "mensal"])
    ap.add_argument("saida")
    ap.add_argument("--ref", help="data de emissão (AAAA-MM-DD), padrão hoje")
    ap.add_argument("--ini")
    ap.add_argument("--fim")
    a = ap.parse_args()
    ref = dt.date.fromisoformat(a.ref) if a.ref else dt.date.today()
    ini = dt.date.fromisoformat(a.ini) if a.ini else None
    fim = dt.date.fromisoformat(a.fim) if a.fim else None
    pasta = os.path.dirname(os.path.abspath(a.saida))
    with open(a.saida, "w", encoding="utf-8") as fh:
        json.dump(montar(a.tipo, ref, pasta, ini, fim), fh, ensure_ascii=False, indent=1)
    print("ok:", a.saida)


if __name__ == "__main__":
    main()
