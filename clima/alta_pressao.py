"""Sinal e probabilidade de alta pressão (crista/bloqueio) sobre o SE/CO.

Um "dia de alta" atende a dois critérios no mesmo dia:
  1. crista em 500 hPa: geopotencial médio na caixa 25S–15S, 55W–40W MENOS a média do cinturão
     25S–15S (todas as longitudes, mesmo instante), acima do percentil 80 do mês (reanálise
     NCEP/DOE R2 1991–2020, data/climatologia_z500.json). Descontar o cinturão evita contar como
     "alta" o aquecimento geral dos trópicos (El Niño, tendência);
  2. chuva média nas cabeceiras do SE (Grande, Paranaíba, Alto SF) abaixo de SECO_MM em 24h.
"Evento" = 5 ou mais dias de alta seguidos. A probabilidade é a fração dos membros do
ECMWF ENS em que isso ocorre nos próximos 14 dias.

Janelas iguais às da chuva: dia k = passos 12+24(k-1) → 12+24k, rotulado R+k. O geopotencial
é o do meio da janela (passo 24k, 00Z de R+k).

Climatologia (rodar uma vez): python -m clima.alta_pressao --climatologia
"""
import datetime as dt
import json
import os
import re
import signal
import sys
import time

import eccodes
import numpy as np
import requests

from . import bacias as B
from .modelos import _baixar, _datas_tentativa, NOMADS, UA

CAIXA = {"norte": -15.0, "sul": -25.0, "oeste": -55.0, "leste": -40.0}
SECO_MM = 2.0
MIN_DIAS = 5
DIAS = list(range(1, 15))
P_Z = [24 * k for k in DIAS]
P_TP = [12 + 24 * k for k in range(0, 15)]
REG = next(r for r in B.REGIOES if r.startswith("SE cabeceiras"))
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CLIM = os.path.join(RAIZ, "data", "climatologia_z500.json")
PASTA = os.path.join(RAIZ, "data", "alta_pressao")


def _ler(caminho, masc):
    """Lê o GRIB em fluxo e guarda só as médias: {membro: {"z": {passo: crista em gpm}, "tp": {passo: mm acumulado}}}."""
    out, grade, pesos = {}, None, None
    with open(caminho, "rb") as fh:
        while True:
            gid = eccodes.codes_grib_new_from_file(fh)
            if gid is None:
                return out
            try:
                sn = eccodes.codes_get(gid, "shortName")
                if sn not in ("gh", "z", "tp"):
                    continue
                if sn != "tp" and eccodes.codes_get(gid, "level") != 500:
                    continue
                v = eccodes.codes_get_values(gid)
                g = (eccodes.codes_get(gid, "md5GridSection"), v.size)
                if g != grade:
                    lats = eccodes.codes_get_array(gid, "latitudes")
                    lons = eccodes.codes_get_array(gid, "longitudes")
                    l180 = np.where(lons > 180, lons - 360, lons)
                    idx = np.nonzero((lats <= CAIXA["norte"]) & (lats >= CAIXA["sul"]) &
                                     (l180 >= CAIXA["oeste"]) & (l180 <= CAIXA["leste"]))[0]
                    if not idx.size:
                        raise ValueError("grade não cobre a caixa do SE/CO")
                    faixa = np.nonzero((lats <= CAIXA["norte"]) & (lats >= CAIXA["sul"]))[0]
                    if sn != "tp" and np.ptp(lons[faixa]) < 350:
                        raise ValueError("o geopotencial precisa vir em grade global")
                    w, wf = np.cos(np.deg2rad(lats[idx])), np.cos(np.deg2rad(lats[faixa]))
                    grade, pesos = g, (lats, lons, idx, w / w.sum(), faixa, wf / wf.sum())
                lats, lons, idx, w, faixa, wf = pesos
                num = eccodes.codes_get(gid, "number") if eccodes.codes_is_defined(gid, "number") else 0
                m = out.setdefault(num or 0, {"z": {}, "tp": {}})
                rng = str(eccodes.codes_get(gid, "stepRange")).split("-")
                if sn == "tp":
                    if eccodes.codes_get(gid, "units") == "m":
                        v = v * 1000.0
                    a, b = (int(rng[0]), int(rng[1])) if len(rng) == 2 else (0, int(rng[0]))
                    m["tp"][b] = B.agregar_regioes(masc.medias(v, lats, lons))[REG]
                else:
                    z = float(np.sum(v[idx] * w) - np.sum(v[faixa] * wf))
                    m["z"][int(rng[-1])] = z / 9.80665 if sn == "z" else z
            finally:
                eccodes.codes_release(gid)


def limiar(data_iso, clim):
    return clim["meses"][str(int(data_iso[5:7]))]


def _datas(rodada):
    r = dt.datetime.strptime(rodada[:8], "%Y%m%d").date()
    return {k: (r + dt.timedelta(days=k)).isoformat() for k in DIAS}


def _sequencia(flags):
    """Maior sequência de dias de alta numa lista [(data, bool)] → (n, início, fim)."""
    melhor, ini, n = (0, None, None), None, 0
    for d, f in flags:
        n, ini = (n + 1, ini if n else d) if f else (0, None)
        if n > melhor[0]:
            melhor = (n, ini, d)
    return melhor


def _dias(z, chuva, rodada, clim):
    """z: {passo: gpm}; chuva: {data: mm}. Lista por dia com desvio e marca de alta."""
    out = []
    for k, d in _datas(rodada).items():
        if 24 * k in z and chuva.get(d) is not None:
            c = limiar(d, clim)
            out.append({"data": d, "crista": round(z[24 * k]), "desvio": round(z[24 * k] - c["media"]),
                        "chuva": round(chuva[d], 1),
                        "alta": bool(z[24 * k] > c["p80"] and chuva[d] < SECO_MM)})
    return out


def _det(z, chuva, rodada, nome, clim):
    dias = _dias(z, chuva, rodada, clim)
    if not dias:
        raise RuntimeError(f"{nome}: sem dias com geopotencial e chuva na mesma rodada")
    n, a, b = _sequencia([(x["data"], x["alta"]) for x in dias])
    return {"modelo": nome, "rodada": rodada, "dias": dias, "n_dias": sum(x["alta"] for x in dias),
            "seq": {"n": n, "ini": a, "fim": b}}


def _chuva_arquivo(rodada, chave):
    """Chuva diária da região, do arquivo que a etapa 'modelos' acabou de gravar."""
    with open(os.path.join(RAIZ, "data", "previsoes", f"{rodada}_{chave}.json"), encoding="utf-8") as fh:
        return {d: B.agregar_regioes(v)[REG] for d, v in json.load(fh)["diario"].items()}


def _ecmwf(tmp, masc, hoje, chave, model, nome, params, clim):
    from ecmwf.opendata import Client
    erro = None
    for d in _datas_tentativa(hoje):
        for par in params:
            try:
                f = os.path.join(tmp, f"alta_{chave}_{d}.grib2")
                passos = [p for p in P_Z if model != "ifs" or p <= 240]
                Client(source="ecmwf", model=model, resol="0p25").retrieve(
                    date=int(d), time=0, type="fc", levtype="pl", levelist=500, param=par, step=passos, target=f)
                return _det(_ler(f, masc)[0]["z"], _chuva_arquivo(d + "00", chave), d + "00", nome, clim)
            except Exception as e:  # noqa
                erro = e
    raise RuntimeError(f"{nome}: {erro}")


def _gfs(tmp, masc, hoje, clim):
    erro = None
    for d in _datas_tentativa(hoje):
        try:
            z = {}
            chuva = _chuva_arquivo(d + "00", "gfs")
            for p in P_Z:
                f = os.path.join(tmp, f"alta_gfs_{d}_{p}.grib2")
                if not _baixar(f"{NOMADS}/filter_gfs_0p25.pl?dir=%2Fgfs.{d}%2F00%2Fatmos&file=gfs.t00z.pgrb2.0p25."
                               f"f{p:03d}&var_HGT=on&lev_500_mb=on", f):
                    break
                z.update(_ler(f, masc)[0]["z"])
                time.sleep(0.4)
            if len(z) < 10:
                raise RuntimeError(f"rodada {d} incompleta ({len(z)} dias)")
            return _det(z, chuva, d + "00", "GFS", clim)
        except Exception as e:  # noqa
            erro = e
    raise RuntimeError(f"GFS: {erro}")


def probabilidades(membros, rodada, clim):
    """membros: {num: {"z": {passo: gpm}, "tp": {passo: mm acumulado}}}."""
    datas = _datas(rodada)
    por_dia, seqs, n_dias, desvios = {d: [] for d in datas.values()}, [], [], {d: [] for d in datas.values()}
    for m in membros.values():
        tp = m["tp"]
        chuva = {datas[k]: max(tp[12 + 24 * k] - tp[12 + 24 * (k - 1)], 0) for k in DIAS
                 if tp.get(12 + 24 * k) is not None and tp.get(12 + 24 * (k - 1)) is not None}
        dias = _dias(m["z"], chuva, rodada, clim)
        if len(dias) < len(DIAS):
            continue
        for x in dias:
            por_dia[x["data"]].append(x["alta"])
            desvios[x["data"]].append(x["desvio"])
        seqs.append(_sequencia([(x["data"], x["alta"]) for x in dias])[0])
        n_dias.append(sum(x["alta"] for x in dias))
    if len(seqs) < 30:
        raise RuntimeError(f"só {len(seqs)} membros completos")

    def pct(v):
        return round(100 * float(np.mean(v)))
    return {"modelo": "ECMWF ENS", "rodada": rodada, "membros": len(seqs),
            "prob_dia": {d: pct(v) for d, v in por_dia.items()},
            "desvio_medio": {d: round(float(np.mean(v))) for d, v in desvios.items()},
            "prob_3dias": pct([s >= 3 for s in seqs]), "prob_evento": pct([s >= MIN_DIAS for s in seqs]),
            "n_dias_medio": round(float(np.mean(n_dias)), 1)}


def _ens(tmp, masc, hoje, clim):
    from ecmwf.opendata import Client
    erro = None
    for d in _datas_tentativa(hoje):
        try:
            c = Client(source="ecmwf", model="ifs", resol="0p25")
            membros = {}
            for rot, req in (("z", dict(levtype="pl", levelist=500, param="gh", step=P_Z)),
                             ("tp", dict(param="tp", step=P_TP))):
                f = os.path.join(tmp, f"alta_ens_{rot}_{d}.grib2")
                c.retrieve(date=int(d), time=0, type="pf", target=f, **req)
                for num, m in _ler(f, masc).items():
                    membros.setdefault(num, {"z": {}, "tp": {}})[rot].update(m[rot])
                os.remove(f)
            return probabilidades(membros, d + "00", clim)
        except Exception as e:  # noqa
            erro = e
    raise RuntimeError(f"ECMWF ENS: {erro}")


class _Tempo(BaseException):
    pass


def _com_limite(f, segundos):
    """O cliente do ECMWF insiste por horas quando o servidor recusa; não pode travar a coleta."""
    def estourou(*_):
        raise _Tempo()
    ant = signal.signal(signal.SIGALRM, estourou)
    signal.alarm(segundos)
    try:
        return f()
    except _Tempo:
        raise RuntimeError(f"tempo esgotado ({segundos // 60} min)") from None
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, ant)


def coletar(tmp, masc, hoje):
    """Retorna (dados, status). Cada modelo falha de forma independente."""
    with open(CLIM, encoding="utf-8") as fh:
        clim = json.load(fh)
    funcs = {"ens": lambda: _ens(tmp, masc, hoje, clim),
             "ecmwf": lambda: _ecmwf(tmp, masc, hoje, "ecmwf", "ifs", "ECMWF IFS", ["gh"], clim),
             "aifs": lambda: _ecmwf(tmp, masc, hoje, "aifs", "aifs-single", "AIFS", ["gh", "z"], clim),
             "gfs": lambda: _gfs(tmp, masc, hoje, clim)}
    out, st = {}, {}
    for k, f in funcs.items():
        try:
            out[k] = _com_limite(f, 1200 if k == "ens" else 240)
            st[f"alta_{k}"] = f"ok (rodada {out[k]['rodada']})"
        except Exception as e:  # noqa
            st[f"alta_{k}"] = f"erro: {str(e)[:300]}"
    if "ens" in out:  # histórico para acompanhar a evolução da probabilidade
        os.makedirs(PASTA, exist_ok=True)
        rod = out["ens"]["rodada"]
        ant = sorted(x[:10] for x in os.listdir(PASTA) if x.endswith(".json") and x[:10] < rod)
        if ant:
            with open(os.path.join(PASTA, ant[-1] + ".json"), encoding="utf-8") as fh:
                a = json.load(fh)["ens"]
            out["ens_anterior"] = {"rodada": a["rodada"], "prob_evento": a["prob_evento"], "prob_3dias": a["prob_3dias"]}
        with open(os.path.join(PASTA, rod + ".json"), "w", encoding="utf-8") as fh:
            json.dump(out, fh, ensure_ascii=False, indent=1)
    out["criterio"] = {"seco_mm": SECO_MM, "min_dias": MIN_DIAS,
                       "freq_clim_crista": clim["meses"][str(hoje.month)]["freq_z"]}
    return out, st


def reanalise(ano, dataset="ncep.reanalysis2.dailyavgs"):
    """Crista diária em 500 hPa (caixa − cinturão) no ano (PSL/NOAA, OPeNDAP): {data: gpm}."""
    w = np.cos(np.deg2rad(np.arange(-15, -25.1, -2.5)))
    w = w / w.sum()
    base = f"https://psl.noaa.gov/thredds/dodsC/Datasets/{dataset}/pressure/hgt.{ano}.nc"

    def pegar(url):
        for i in range(4):
            r = requests.get(url, headers=UA, timeout=180)
            if r.status_code == 200:
                return r.text
            time.sleep(10 * (i + 1))
        r.raise_for_status()

    nd = int(re.search(r"time = (\d+)", pegar(base + ".dds")).group(1))
    # nível 5 = 500 hPa; latitudes 42–46 = 15S–25S; longitudes 122–128 = 55W–40W, 0–143 = todas
    q = f"hgt[0:1:{nd - 1}][5:1:5][42:1:46][0:1:143]".replace("[", "%5B").replace("]", "%5D")
    linhas = re.findall(r"^\[\d+\]\[\d+\]\[\d+\],\s*(.+)$", pegar(f"{base}.ascii?{q}"), re.M)
    v = np.array([[float(x) for x in l.split(",")] for l in linhas]).reshape(nd, 5, 144)
    if v.max() > 6100 or v.min() < 5200:
        raise ValueError(f"{ano}: valores fora do esperado ({v.min()}–{v.max()})")
    return {dt.date(ano, 1, 1) + dt.timedelta(days=i): float(z) for i, z in enumerate((v[:, :, 122:129].mean(axis=2) - v.mean(axis=2)) @ w)}


def climatologia(ini=1991, fim=2020):
    """Média, percentil 80 e frequência de eventos da crista em 500 hPa, por mês (NCEP/DOE R2)."""
    serie = {}
    for ano in range(ini, fim + 1):
        serie.update(reanalise(ano))
    meses = {}
    for m in range(1, 13):
        v = [z for d, z in serie.items() if d.month == m]
        meses[m] = {"media": round(float(np.mean(v)), 1), "p80": round(float(np.percentile(v, 80)), 1)}
    # frequência de janelas de 14 dias (início no mês) com MIN_DIAS+ dias seguidos acima do p80, só pela crista (sem a chuva)
    for m in range(1, 13):
        ev = []
        for d in serie:
            j = [d + dt.timedelta(days=k) for k in DIAS]
            if d.month == m and j[-1] in serie:
                ev.append(_sequencia([(x, serie[x] > meses[x.month]["p80"]) for x in j])[0] >= MIN_DIAS)
        meses[m]["freq_z"] = round(100 * float(np.mean(ev)))
    with open(CLIM, "w", encoding="utf-8") as fh:
        json.dump({"fonte": f"NCEP/DOE Reanalysis 2 (PSL/NOAA), médias diárias {ini}–{fim}", "caixa": CAIXA,
                   "unidade": "gpm", "meses": {str(m): v for m, v in meses.items()}}, fh, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    if "--climatologia" in sys.argv:
        climatologia()
