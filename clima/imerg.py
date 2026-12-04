"""Chuva observada por satélite: NASA GPM IMERG (Late, com reserva no Early), por bacia.

Usa os GeoTIFFs "1day" do servidor de tempo quase real da PPS/NASA: cada arquivo é o
acumulado das 24h que terminam no fim da meia hora indicada no nome. O arquivo da meia
hora 11:30–11:59:59 UTC fecha, portanto, a janela 12Z→12Z, a mesma do MERGE.

  Late  (~14h de latência): https://jsimpsonhttps.pps.eosdis.nasa.gov/imerg/gis/AAAA/MM/
  Early (~4h de latência):  https://jsimpsonhttps.pps.eosdis.nasa.gov/imerg/gis/early/AAAA/MM/

Se o 1day das 11:30 não existir, soma os 48 GeoTIFFs de 30 min da mesma janela.
Se nada der certo, o motivo (HTTP, nomes encontrados na pasta) vai para o status.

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


class FalhaIMERG(RuntimeError):
    pass


def _listar(url, auth):
    r = requests.get(url, auth=auth, headers=UA, timeout=90)
    if r.status_code != 200:
        raise FalhaIMERG(f"HTTP {r.status_code} ao listar {url}")
    return {os.path.basename(h) for h in re.findall(r'href="([^"]+\.tif)"', r.text)}


def _padrao(letra, dia, hora, sufixo):
    """Nome (regex) do arquivo cuja meia hora começa em dia/hora (datetime) com o sufixo dado."""
    mins = hora.hour * 60 + hora.minute
    return re.compile(rf"3B-HHR-{letra}\.MS\.MRG\.3IMERG\.{dia:%Y%m%d}-S{hora:%H%M}00-E\d{{6}}\.{mins:04d}\.(V\w+)\.{sufixo}\.tif$")


def _escolher(arquivos, padrao):
    achados = sorted((m.group(1), a) for a in arquivos for m in [padrao.search(a)] if m)
    return achados[-1][1] if achados else None


def nome_arquivo(arquivos, dia, letra):
    """Arquivo 1day que termina às 11:59:59 UTC do dia (janela 12Z→12Z), última versão."""
    import datetime as dt
    return _escolher(arquivos, _padrao(letra, dia, dt.time(11, 30), "1day"))


def _baixar(url, auth):
    r = requests.get(url, auth=auth, headers=UA, timeout=180)
    if r.status_code != 200:
        raise FalhaIMERG(f"HTTP {r.status_code} ao baixar {os.path.basename(url)}")
    return ler_geotiff(r.content)


def _soma_meias_horas(dia, letra, molde, auth, cache):
    """Reserva: soma os 48 arquivos de 30 min de 12:00 de dia-1 a 11:30 de dia (o campo vem em 0,1 mm)."""
    import datetime as dt
    t = dt.datetime.combine(dia - dt.timedelta(days=1), dt.time(12, 0))
    soma = None
    for _ in range(48):
        url_dir = molde.format(y=t.year, m=f"{t.month:02d}")
        if url_dir not in cache:
            cache[url_dir] = _listar(url_dir, auth)
        nome = _escolher(cache[url_dir], _padrao(letra, t.date(), t.time(), "30min"))
        if not nome:
            return None, f"falta o arquivo de 30 min de {t:%d/%m %H:%M}"
        campo = _baixar(url_dir + nome, auth)
        soma = campo if soma is None else soma + campo  # NaN em qualquer meia hora -> NaN no dia
        t += dt.timedelta(minutes=30)
    return soma, None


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
        raise FalhaIMERG(f"grade inesperada {arr.shape}, esperado (1800, 3600)")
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
    """Chuva IMERG por bacia na janela 12Z de dia-1 a 12Z de dia.

    Ordem: Late 1day, Late soma de 30 min, Early 1day, Early soma de 30 min. Se nada der
    certo, levanta FalhaIMERG com o motivo de cada tentativa (vai para o status da coleta).
    """
    auth = auth or credencial()
    if not auth:
        raise FalhaIMERG("sem credencial (defina o secret IMERG_EMAIL)")
    motivos = []
    for produto, letra, molde in PRODUTOS:
        cache = {}
        url_dir = molde.format(y=dia.year, m=f"{dia.month:02d}")
        try:
            cache[url_dir] = arquivos = _listar(url_dir, auth)
            nome = nome_arquivo(arquivos, dia, letra)
            if nome:
                campo, como = _baixar(url_dir + nome, auth), "1day"
            else:
                campo, falta = _soma_meias_horas(dia, letra, molde, auth, cache)
                if campo is None:
                    exemplo = sorted(arquivos)[-1] if arquivos else "nenhum .tif"
                    motivos.append(f"{produto}: sem 1day das 11:30 e {falta} "
                                   f"({len(arquivos)} .tif na pasta; último: {exemplo})")
                    continue
                nome, como = f"soma de 48 arquivos de 30 min ({produto})", "30min"
        except (FalhaIMERG, requests.RequestException) as e:
            motivos.append(f"{produto}: {e}")
            continue
        v, lats, lons = recorte(campo)
        return {"fonte": f"IMERG {produto.capitalize()} (NASA GPM)", "produto": produto, "metodo": como,
                "arquivo": os.path.basename(nome), "dia": dia.isoformat(),
                "bacias": masc.medias(v, lats, lons)}
    raise FalhaIMERG(f"{dia:%d/%m}: " + " | ".join(motivos))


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
