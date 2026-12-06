"""Séries diárias para os relatórios semanal e mensal.

Fonte principal: data/series/ons_diario.json (gravado pela coleta, clima/series.py).
Complemento: as versões antigas de data/latest.json no histórico do git (cada coleta
guardou o último dia de ENA, EAR, carga, CMO, eólica e previsão eólica do ONS). Assim os
relatórios funcionam mesmo para períodos anteriores à criação do arquivo de séries.
Precisa de um clone com histórico (sem --depth 1) para usar o complemento.
"""
import json
import os
import subprocess

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(RAIZ, "data")

CAMPOS = ("ena", "ear", "carga", "carga_prog", "carga_verif", "cmo", "pld", "eolica", "eolica_prog")


def _snapshots():
    """Gera os latest.json do histórico do git, do mais antigo para o mais recente."""
    try:
        hs = subprocess.run(["git", "-C", RAIZ, "log", "--reverse", "--format=%H", "--", "data/latest.json"],
                            capture_output=True, text=True, timeout=60).stdout.split()
    except Exception:  # noqa
        return
    for h in hs:
        try:
            txt = subprocess.run(["git", "-C", RAIZ, "show", f"{h}:data/latest.json"],
                                 capture_output=True, text=True, timeout=60).stdout
            yield json.loads(txt)
        except Exception:  # noqa
            continue


def _de_snapshot(L, dias):
    def put(d, campo, sub, v):
        if d and v is not None:
            dias.setdefault(d, {}).setdefault(campo, {})[sub] = v

    for sub, x in (L.get("ena") or {}).items():
        if isinstance(x, dict) and x.get("data"):
            put(x["data"], "ena", sub, {"mwmed": x.get("mwmed"), "pct_mlt": x.get("pct_mlt")})
    for sub, x in (L.get("ear") or {}).items():
        if isinstance(x, dict):
            put(x.get("data"), "ear", sub, x.get("pct"))
    for sub, x in (L.get("carga") or {}).items():
        if isinstance(x, dict):
            put(x.get("data"), "carga", sub, x.get("mwmed"))
    cmo = L.get("cmo") or {}
    if isinstance(cmo, dict):
        for sub, x in (cmo.get("submercados") or {}).items():
            put(cmo.get("data"), "cmo", sub, {"media": x.get("media"), "max": x.get("max")})
    pld = L.get("pld") or {}
    if isinstance(pld, dict) and pld.get("referencia") and len(str(pld["referencia"])) >= 10:
        for sub, x in (pld.get("submercados") or {}).items():
            put(str(pld["referencia"])[:10], "pld", sub, x.get("media"))
    eol = L.get("eolica") or {}
    if isinstance(eol, dict):
        ult = max((eol.get("diario") or {}).keys(), default=None)
        for d, subs in (eol.get("diario") or {}).items():
            if d == ult:  # último dia pode estar incompleto
                continue
            for sub, v in subs.items():
                put(d, "eolica", sub, v)
    P = (L.get("eolica_prev_ons") or {})
    prev = P.get("previsao") if isinstance(P, dict) else None
    if prev:
        for sub, x in (prev.get("subsistemas") or {}).items():
            put(prev.get("dia"), "eolica_prog", sub, x.get("mwmed"))


def carregar(usar_git=True):
    """{AAAA-MM-DD: {campo: {sub: valor}}} combinando histórico do git e o arquivo de séries."""
    dias = {}
    if usar_git:
        for L in _snapshots():
            _de_snapshot(L, dias)
    p = os.path.join(DATA, "series", "ons_diario.json")
    status = None
    if os.path.exists(p):
        with open(p, encoding="utf-8") as fh:
            S = json.load(fh)
        status = S.get("status")
        for d, campos in S.get("dias", {}).items():
            for campo, v in campos.items():
                dias.setdefault(d, {})[campo] = v  # o arquivo de séries prevalece
    return dict(sorted(dias.items())), status


def observado(pasta="observado"):
    """{AAAA-MM-DD: {bacia: mm}} do MERGE (ou do IMERG com pasta='observado_imerg')."""
    out = {}
    p = os.path.join(DATA, pasta)
    if os.path.isdir(p):
        for f in sorted(os.listdir(p)):
            if f.endswith(".json"):
                with open(os.path.join(p, f), encoding="utf-8") as fh:
                    out[f[:10]] = json.load(fh).get("bacias", {})
    return out


def previsao(rodada, modelo):
    f = os.path.join(DATA, "previsoes", f"{rodada}_{modelo}.json")
    if not os.path.exists(f):
        return None
    with open(f, encoding="utf-8") as fh:
        return json.load(fh)


def latest_em(ref):
    """latest.json vigente na data de emissão: o atual, ou (para reemitir um período passado)
    a última versão do git gravada até as 12:00 UTC de `ref`."""
    import datetime as dt
    lp = os.path.join(DATA, "latest.json")
    atual = json.load(open(lp, encoding="utf-8")) if os.path.exists(lp) else {}
    if not atual.get("data_ref") or ref >= dt.date.fromisoformat(atual["data_ref"]):
        return atual
    try:
        h = subprocess.run(["git", "-C", RAIZ, "log", "-1", f"--before={ref.isoformat()}T12:00:00Z", "--format=%H",
                            "--", "data/latest.json"], capture_output=True, text=True, timeout=60).stdout.strip()
        if h:
            return json.loads(subprocess.run(["git", "-C", RAIZ, "show", f"{h}:data/latest.json"],
                                             capture_output=True, text=True, timeout=60).stdout)
    except Exception:  # noqa
        pass
    return atual
