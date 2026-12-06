"""Gráficos (PNG) dos relatórios semanal e mensal."""
import datetime as dt

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

from .graficos import SURF, TXT, TXT2, _estilo  # noqa: E402

COR_SUBS = {"SE/CO": "#2a78d6", "Sul": "#1baf7a", "Nordeste": "#eb6834", "Norte": "#8b5cf6"}
COR_MOD = {"gfs": "#2a78d6", "gefs": "#7aa7e0", "ecmwf": "#eb6834", "aifs": "#1baf7a"}
NOME_MOD = {"gfs": "GFS", "gefs": "GEFS", "ecmwf": "ECMWF IFS", "aifs": "AIFS"}
COR_PROG = "#eb6834"
COR_REAL = "#2a78d6"


def _datas(chaves):
    return [dt.date.fromisoformat(d) for d in chaves]


def _sombra(ax, ini, fim):
    ax.axvspan(ini - dt.timedelta(hours=12), fim + dt.timedelta(hours=12), color="#EAF6F7", zorder=0)


def _eixo_x(ax, n_dias):
    passo = 2 if n_dias <= 21 else (5 if n_dias <= 45 else 7)
    ax.xaxis.set_major_locator(mdates.DayLocator(interval=passo))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))


def _legenda(fig, axs, ncol=4):
    h, l = [], []
    for ax in (axs if hasattr(axs, "__iter__") else [axs]):
        for hh, ll in zip(*ax.get_legend_handles_labels()):
            if ll not in l:
                h.append(hh); l.append(ll)
    fig.legend(h, l, loc="upper right", ncol=ncol, fontsize=7.5, frameon=False, labelcolor=TXT,
               bbox_to_anchor=(0.995, 1.02))


def hidrologia(dias, ini, fim, destino, janela=None):
    """ENA (% MLT) e EAR (%) diárias por subsistema; período do relatório sombreado."""
    janela = janela or (fim - ini).days + 1
    d0 = ini - dt.timedelta(days=janela)
    ks = [d for d in dias if d0 <= dt.date.fromisoformat(d) <= fim]
    if not ks:
        return None
    fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.5), dpi=200)
    for ax, campo, tit in ((axs[0], "ena", "ENA bruta · % MLT"), (axs[1], "ear", "EAR · % da capacidade")):
        _estilo(ax)
        _sombra(ax, ini, fim)
        for sub, cor in COR_SUBS.items():
            xs, ys = [], []
            for d in ks:
                v = (dias[d].get(campo) or {}).get(sub)
                if isinstance(v, dict):
                    v = v.get("pct_mlt")
                if v is not None:
                    xs.append(dt.date.fromisoformat(d)); ys.append(v)
            if xs:
                ax.plot(xs, ys, color=cor, linewidth=1.3, marker="o", markersize=1.6, label=sub)
        ax.set_title(tit, fontsize=8.5, color=TXT, loc="left", fontweight="bold")
        _eixo_x(ax, len(ks))
    _legenda(fig, axs)
    fig.tight_layout(rect=(0, 0, 1, 0.9), w_pad=2)
    fig.savefig(destino, facecolor=SURF)
    plt.close(fig)
    return destino


def carga(dias, ini, fim, destino):
    """Carga programada x verificada por subsistema (GWmed), dia a dia no período."""
    ks = [d for d in dias if ini <= dt.date.fromisoformat(d) <= fim]
    if not ks:
        return None
    fig, axs = plt.subplots(1, 4, figsize=(7.2, 2.2), dpi=200)
    for ax, sub in zip(axs, COR_SUBS):
        _estilo(ax)
        for campo, cor, rot, ls in (("carga_verif", COR_REAL, "Verificada", "-"), ("carga", COR_REAL, "Verificada", "-"),
                                    ("carga_prog", COR_PROG, "Programada", (0, (4, 1.5)))):
            if campo == "carga" and any((dias[d].get("carga_verif") or {}).get(sub) for d in ks):
                continue
            xs, ys = [], []
            for d in ks:
                v = (dias[d].get(campo) or {}).get(sub)
                if v is not None:
                    xs.append(dt.date.fromisoformat(d)); ys.append(v / 1000)
            if xs:
                ax.plot(xs, ys, color=cor, linewidth=1.3, linestyle=ls, marker="o", markersize=1.6, label=rot)
        ax.set_title(f"{sub} · GWmed", fontsize=8, color=TXT, loc="left", fontweight="bold")
        _eixo_x(ax, len(ks) * 2)
        ax.tick_params(axis="x", labelsize=6.5)
    _legenda(fig, axs, ncol=2)
    fig.tight_layout(rect=(0, 0, 1, 0.88), w_pad=0.8)
    fig.savefig(destino, facecolor=SURF)
    plt.close(fig)
    return destino


def erro_por_antecedencia(mae, destino):
    """Erro absoluto médio (mm/dia por bacia) por antecedência, um traço por modelo."""
    if not mae:
        return None
    fig, ax = plt.subplots(figsize=(7.2, 2.2), dpi=200)
    _estilo(ax)
    for m, serie in mae.items():
        ls = sorted(serie)
        if ls:
            ax.plot(ls, [serie[l] for l in ls], color=COR_MOD.get(m, TXT2), linewidth=1.5, marker="o",
                    markersize=3, label=NOME_MOD.get(m, m))
    ax.set_xlabel("antecedência (dias)", fontsize=7.5, color=TXT2)
    ax.set_ylabel("mm/dia", fontsize=7.5, color=TXT2)
    ax.set_xticks(sorted({l for s in mae.values() for l in s}))
    ax.set_ylim(bottom=0)
    _legenda(fig, [ax])
    fig.tight_layout(rect=(0, 0, 1, 0.88))
    fig.savefig(destino, facecolor=SURF)
    plt.close(fig)
    return destino


def eolica(dias, ini, fim, destino):
    """Eólica verificada x programada pelo ONS (média diária, GWmed): Nordeste e Sul."""
    ks = [d for d in dias if ini <= dt.date.fromisoformat(d) <= fim]
    if not ks:
        return None
    fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.1), dpi=200)
    for ax, sub in zip(axs, ("Nordeste", "Sul")):
        _estilo(ax)
        for campo, cor, rot, ls in (("eolica", COR_REAL, "Verificada (ONS)", "-"),
                                    ("eolica_prog", COR_PROG, "Programada (ONS)", (0, (4, 1.5)))):
            xs, ys = [], []
            for d in ks:
                v = (dias[d].get(campo) or {}).get(sub)
                if v is not None:
                    xs.append(dt.date.fromisoformat(d)); ys.append(v / 1000)
            if xs:
                ax.plot(xs, ys, color=cor, linewidth=1.3, linestyle=ls, marker="o", markersize=1.8, label=rot)
        ax.set_title(f"{sub} · GWmed (média do dia)", fontsize=8, color=TXT, loc="left", fontweight="bold")
        _eixo_x(ax, len(ks))
        ax.set_ylim(bottom=0)
    _legenda(fig, axs, ncol=2)
    fig.tight_layout(rect=(0, 0, 1, 0.88), w_pad=2)
    fig.savefig(destino, facecolor=SURF)
    plt.close(fig)
    return destino
