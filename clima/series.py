"""Séries diárias do ONS para os relatórios semanal e mensal.

Grava data/series/ons_diario.json com um registro por dia:
  ena          {sub: {"mwmed", "pct_mlt"}}   ENA bruta (ONS, ena_subsistema_di)
  ear          {sub: pct}                    EAR % (ONS, ear_subsistema_di)
  carga        {sub: mwmed}                  carga verificada (ONS, carga_energia_di)
  carga_prog   {sub: mwmed}                  carga programada (API de carga do ONS, média do dia)
  carga_verif  {sub: mwmed}                  carga verificada pela mesma API (mesma base da programada)
  cmo          {sub: {"media", "max"}}       CMO semi-horário (ONS)
  eolica       {sub: mwmed}                  eólica verificada (balanço de energia horário)
  eolica_prog  {sub: mwmed}                  eólica programada (programação diária do ONS)

O arquivo é incremental: cada execução regrava o ano corrente (e o anterior em janeiro)
e preserva o que já existia. Cada bloco falha sozinho e registra o erro em "status".
"""
import datetime as dt
import json
import os
import traceback

import pandas as pd
import requests

from . import setor
from .setor import ONS, UA, _col, _csv, _sub

API_CARGA = "https://apicarga.ons.org.br/prd"
# códigos de área aceitos pela API de carga (testados em ordem)
AREAS = {"SE/CO": ["SECO", "SE"], "Sul": ["S"], "Nordeste": ["NE"], "Norte": ["N"]}
JANELA_API = 40  # dias recalculados a cada execução na API de carga
JANELA_PROG = 10  # dias buscados na programação diária (o histórico anterior vem do git de latest.json)


def _anos(hoje):
    return [hoje.year - 1, hoje.year] if hoje.month == 1 else [hoje.year]


def _ler_ano(nome_ds, arq, anos):
    dfs = []
    for a in anos:
        try:
            dfs.append(_csv(f"{ONS}/{nome_ds}/{arq.format(ano=a)}"))
        except Exception:  # noqa
            if a == anos[-1]:
                raise
    return pd.concat(dfs, ignore_index=True)


def _ena(anos):
    df = _ler_ano("ena_subsistema_di", "ENA_DIARIO_SUBSISTEMA_{ano}.csv", anos)
    cd, cs = _col(df, "ena_data"), _col(df, "id_subsistema")
    cmw, cpct = _col(df, "bruta", "mwmed"), _col(df, "bruta", "percentualmlt")
    df[cd] = pd.to_datetime(df[cd]).dt.date
    out = {}
    for _, r in df.iterrows():
        out.setdefault(r[cd].isoformat(), {})[_sub(r[cs])] = {
            "mwmed": round(float(r[cmw]), 0), "pct_mlt": round(float(r[cpct]), 1)}
    return out


def _ear(anos):
    df = _ler_ano("ear_subsistema_di", "EAR_DIARIO_SUBSISTEMA_{ano}.csv", anos)
    cd, cs, cp = _col(df, "ear_data"), _col(df, "id_subsistema"), _col(df, "percentual")
    df[cd] = pd.to_datetime(df[cd]).dt.date
    out = {}
    for _, r in df.iterrows():
        out.setdefault(r[cd].isoformat(), {})[_sub(r[cs])] = round(float(r[cp]), 1)
    return out


def _carga(anos):
    df = _ler_ano("carga_energia_di", "CARGA_ENERGIA_{ano}.csv", anos)
    cd, cs, cv = _col(df, "din_instante"), _col(df, "id_subsistema"), _col(df, "carga")
    df[cd] = pd.to_datetime(df[cd]).dt.date
    out = {}
    for _, r in df.iterrows():
        out.setdefault(r[cd].isoformat(), {})[_sub(r[cs])] = round(float(r[cv]), 0)
    return out


def _cmo(anos):
    try:
        df = _ler_ano("cmo_tm", "CMO_SEMIHORARIO_{ano}.csv", anos)
    except Exception:  # noqa
        df = _ler_ano("cmo_semihorario", "CMO_SEMIHORARIO_{ano}.csv", anos)
    cd, cs, cv = _col(df, "din_instante"), _col(df, "id_subsistema"), _col(df, "cmo")
    df[cd] = pd.to_datetime(df[cd])
    df[cv] = pd.to_numeric(df[cv], errors="coerce")
    g = df.groupby([df[cd].dt.date, cs])[cv].agg(["mean", "max"]).reset_index()
    out = {}
    for _, r in g.iterrows():
        out.setdefault(r[cd].isoformat(), {})[_sub(r[cs])] = {"media": round(float(r["mean"]), 2),
                                                             "max": round(float(r["max"]), 2)}
    return out


def _eolica(anos):
    df = _ler_ano("balanco_energia_subsistema_ho", "BALANCO_ENERGIA_SUBSISTEMA_{ano}.csv", anos)
    cd, cs, cv = _col(df, "din_instante"), _col(df, "id_subsistema"), _col(df, "eolica")
    df[cd] = pd.to_datetime(df[cd])
    df[cv] = pd.to_numeric(df[cv], errors="coerce")
    cont = df.groupby(df[cd].dt.date)[cd].nunique()
    completos = {d for d, k in cont.items() if k >= 24}
    df = df[df[cd].dt.date.isin(completos)]
    g = df.groupby([df[cd].dt.date, cs])[cv].mean().reset_index()
    out = {}
    for _, r in g.iterrows():
        out.setdefault(r[cd].isoformat(), {})[_sub(r[cs])] = round(float(r[cv]), 0)
    return out


def _eolica_prog(dias_existentes, hoje):
    """Programação diária do ONS (eólica) dos últimos JANELA_PROG dias que ainda não estão no arquivo."""
    out = {}
    for i in range(JANELA_PROG, -2, -1):  # inclui D+1
        d = hoje - dt.timedelta(days=i)
        if d.isoformat() in dias_existentes and i > 2:
            continue
        p = setor._prog_eolica_dia(d)
        if p:
            out[d.isoformat()] = {s: x["mwmed"] for s, x in p["subsistemas"].items()}
    return out


def _api_carga(tipo, d0, d1):
    """Média diária por subsistema da API de carga do ONS (tipo = cargaprogramada | cargaverificada)."""
    out, erros = {}, []
    for sub, codigos in AREAS.items():
        for cod in codigos:
            try:
                r = requests.get(f"{API_CARGA}/{tipo}", headers={**UA, "Accept": "application/json"}, timeout=120,
                                 params={"dat_inicio": d0.isoformat(), "dat_fim": d1.isoformat(), "cod_areacarga": cod})
                r.raise_for_status()
                js = r.json()
                if isinstance(js, dict):  # alguns endpoints embrulham a lista
                    js = next((v for v in js.values() if isinstance(v, list)), [])
                df = pd.DataFrame(js)
                if df.empty:
                    raise RuntimeError("resposta vazia")
                ct = next((c for c in df.columns if c.lower().startswith("din")), None) or \
                    next(c for c in df.columns if c.lower().startswith("dat"))
                num = [c for c in df.columns if "carga" in c.lower() and pd.to_numeric(df[c], errors="coerce").notna().any()]
                cv = next((c for c in num if "global" in c.lower()), num[0])
                t = pd.to_datetime(df[ct], utc="utc" in ct.lower())
                if "utc" in ct.lower():
                    t = t.dt.tz_convert("America/Sao_Paulo").dt.tz_localize(None)
                df["_d"] = t.dt.date
                df["_v"] = pd.to_numeric(df[cv], errors="coerce")
                for d, v in df.groupby("_d")["_v"].mean().items():
                    if pd.notna(v):
                        out.setdefault(d.isoformat(), {})[sub] = round(float(v), 0)
                break
            except Exception as e:  # noqa
                erros.append(f"{sub}/{cod}: {str(e)[:120]}")
    if not out:
        raise RuntimeError("; ".join(erros) or "sem dados")
    return out, erros


def atualizar(raiz, hoje):
    p = os.path.join(raiz, "data", "series", "ons_diario.json")
    base = {"dias": {}}
    if os.path.exists(p):
        with open(p, encoding="utf-8") as fh:
            base = json.load(fh)
    dias = base.setdefault("dias", {})
    status = {}
    anos = _anos(hoje)

    def junta(campo, dados):
        for d, v in dados.items():
            dias.setdefault(d, {})[campo] = v

    for campo, func in (("ena", _ena), ("ear", _ear), ("carga", _carga), ("cmo", _cmo), ("eolica", _eolica)):
        try:
            junta(campo, func(anos))
            status[campo] = "ok"
        except Exception as e:  # noqa
            status[campo] = f"erro: {str(e)[:200]}"
            traceback.print_exc()
    try:
        ja = {d for d, v in dias.items() if "eolica_prog" in v}
        junta("eolica_prog", _eolica_prog(ja, hoje))
        status["eolica_prog"] = "ok"
    except Exception as e:  # noqa
        status["eolica_prog"] = f"erro: {str(e)[:200]}"
    d0, d1 = hoje - dt.timedelta(days=JANELA_API), hoje + dt.timedelta(days=1)
    for campo, tipo, fim in (("carga_prog", "cargaprogramada", d1),
                             ("carga_verif", "cargaverificada", hoje - dt.timedelta(days=1))):  # sem o dia corrente, incompleto
        try:
            dados, avisos = _api_carga(tipo, d0, fim)
            junta(campo, dados)
            status[campo] = "ok" + (f" (avisos: {'; '.join(avisos)[:200]})" if avisos else "")
        except Exception as e:  # noqa
            status[campo] = f"erro: {str(e)[:300]}"
    base["atualizado_em_utc"] = dt.datetime.utcnow().isoformat(timespec="minutes")
    base["status"] = status
    base["dias"] = dict(sorted(dias.items()))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(base, fh, ensure_ascii=False, separators=(",", ":"))
    erros = [k for k, v in status.items() if not v.startswith("ok")]
    return "ok" if not erros else f"parcial (erro em {', '.join(erros)})"
