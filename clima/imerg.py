"""Chuva observada por satélite: NASA GPM IMERG (Late, com reserva no Early), por bacia.

Usa os GeoTIFFs "1day" do servidor de tempo quase real da PPS/NASA: cada arquivo é o
acumulado das 24h que terminam no fim da meia hora indicada no nome. O arquivo da meia
hora 11:30–11:59:59 UTC fecha, portanto, a janela 12Z→12Z, a mesma do MERGE.

  Late  (~14h de latência): https://jsimpsonhttps.pps.eosdis.nasa.gov/imerg/gis/AAAA/MM/
  Early (~4h de latência):  https://jsimpsonhttps.pps.eosdis.nasa.gov/imerg/gis/early/AAAA/MM/

Grade 0,1° global (3600 x 1800, canto NW em 180W/90N), inteiro de 16 bits em 0,1 mm,
29999 = sem dado (IMERG GIS GeoTIFF ReadMe, PPS/NASA).

Acesso: e-mail cadastrado na PPS (https://registration.pps.eosdis.nasa.gov), usado como
usuário e senha. A coleta lê o e-mail da variável de ambiente IMERG_EMAIL (secret no
GitHub Actions); sem ela, a etapa é pulada e o status registra o motivo.
"""
import io
import os
import re

import numpy as np
import requests

from .bacias import BBOX

BASE = "https://jsimpsonhttps.pps.eosdis.nasa.gov/imerg/gis/"
PRODUTOS = (("late", "L", BASE + "{y}/{m}/"), ("early", "E", BASE + "early/{y}/{m}/"))
SEM_DADO = 29999
UA = {"User-Agent": "squadra-clima/1.0 (github actions)"}


def credencial():
    email = os.environ.get("IMERG_EMAIL", "").strip()
    return (email, email) if email else None


def _listar(url, auth):
    r = requests.get(url, auth=auth, headers=UA, timeout=90)
    r.raise_for_status()
    return set(re.findall(r'href="([^"]+\.1day\.tif)"', r.text))


def nome_arquivo(arquivos, dia, letra):
    """Arquivo 1day que termina às 11:59:59 UTC do dia (janela 12Z→12Z), última versão."""
    pad = re.compile(rf"3B-HHR-{letra}\.MS\.MRG\.3IMERG\.{dia:%Y%m%d}-S113000-E115959\.0690\.(V\w+)\.1day\.tif$")
    achados = sorted((m.group(1), a) for a in arquivos for m in [pad.search(os.path.basename(a))] if m)
    return achados[-1][1] if achados else None


def ler_geotiff(conteudo):
    """Bytes do GeoTIFF -> campo em mm (1800 x 3600, linha 0 = 89,95N), NaN onde não há dado."""
    try:
        import tifffile
        arr = tifffile.imread(io.BytesIO(conteudo))
    except ImportError:  # reserva: Pillow lê TIFF de 16 bits
        from PIL import Image
        arr = np.array(Image.open(io.BytesIO(conteudo)))
    arr = np.asarray(arr).astype("float64")
    if arr.shape != (1800, 3600):
        raise ValueError(f"grade inesperada {arr.shape}, esperado (1800, 3600)")
    return np.where((arr >= SEM_DADO) | (arr < 0), np.nan, arr / 10.0)


def recorte(campo):
    """Recorta a área das bacias (com folga de 1°) e devolve valores/lats/lons 1D."""
    lat = 89.95 - 0.1 * np.arange(1800)
    lon = -179.95 + 0.1 * np.arange(3600)
    li = np.nonzero((lat <= BBOX["norte"] + 1) & (lat >= BBOX["sul"] - 1))[0]
    lj = np.nonzero((lon >= BBOX["oeste"] - 1) & (lon <= BBOX["leste"] + 1))[0]
    sub = campo[li[0]:li[-1] + 1, lj[0]:lj[-1] + 1]
    LON, LAT = np.meshgrid(lon[lj[0]:lj[-1] + 1], lat[li[0]:li[-1] + 1])
    return sub.ravel(), LAT.ravel(), LON.ravel()


def imerg(dia, masc, auth=None):
    """Chuva IMERG por bacia na janela 12Z de dia-1 a 12Z de dia. Prefere o Late; senão, o Early."""
    auth = auth or credencial()
    if not auth:
        raise RuntimeError("sem credencial (defina o secret IMERG_EMAIL)")
    for produto, letra, molde in PRODUTOS:
        url_dir = molde.format(y=dia.year, m=f"{dia.month:02d}")
        try:
            nome = nome_arquivo(_listar(url_dir, auth), dia, letra)
        except requests.RequestException:
            continue
        if not nome:
            continue
        r = requests.get(url_dir + os.path.basename(nome), auth=auth, headers=UA, timeout=180)
        if r.status_code != 200:
            continue
        v, lats, lons = recorte(ler_geotiff(r.content))
        return {"fonte": f"IMERG {produto.capitalize()} (NASA GPM)", "produto": produto,
                "arquivo": os.path.basename(nome), "dia": dia.isoformat(),
                "bacias": masc.medias(v, lats, lons)}
    return None


def dias_para_coletar(hoje, pasta, max_dias=40):
    """Dias do mês (e o último do mês anterior) até ontem sem arquivo IMERG Late."""
    import datetime as dt
    import json
    inicio = hoje.replace(day=1) - dt.timedelta(days=1)
    out, d = [], hoje - dt.timedelta(days=1)
    while d > inicio - dt.timedelta(days=1) and len(out) < max_dias:
        f = os.path.join(pasta, f"{d.isoformat()}.json")
        if not os.path.exists(f):
            out.append(d)
        else:
            with open(f, encoding="utf-8") as fh:
                if json.load(fh).get("produto") != "late":  # troca o Early pelo Late quando sair
                    out.append(d)
        d -= dt.timedelta(days=1)
    return out
