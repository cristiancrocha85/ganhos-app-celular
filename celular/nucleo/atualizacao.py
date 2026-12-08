"""
Atualização do app pelo GitHub (Releases).

Cada versão é publicada pelo GitHub Actions como um Release (tag v1.1.0) com os
dois APKs: GanhosApp-oficial-1.1.0.apk e GanhosApp-teste-1.1.0.apk.
O app confere o último Release, compara com a própria versão e, se houver uma
mais nova, oferece baixar. O Android não deixa instalar sem um toque em
"Instalar" (fora da Play Store), então o download abre pelo navegador e o
celular mostra o instalador quando você toca no arquivo baixado.
"""

import re

from .config import TESTE
from .http import Sessao
from .versao import __version__

REPOSITORIO = "cristiancrocha85/ganhos-app-celular"
API = f"https://api.github.com/repos/{REPOSITORIO}/releases/latest"
PAGINA = f"https://github.com/{REPOSITORIO}/releases/latest"
VARIANTE = "teste" if TESTE else "oficial"


class ErroAtualizacao(Exception):
    pass


def versao_tupla(texto):
    """'v1.2.10' -> (1, 2, 10)"""
    numeros = re.findall(r"\d+", texto or "")
    return tuple(int(n) for n in numeros[:4]) or (0,)


def e_mais_nova(remota, local=__version__):
    return versao_tupla(remota) > versao_tupla(local)


def escolher_apk(assets, variante=VARIANTE):
    """O APK desta variante (oficial ou teste) entre os arquivos do Release."""
    apks = [a for a in assets if str(a.get("name", "")).lower().endswith(".apk")]
    for a in apks:
        if variante in a["name"].lower():
            return a
    return None


def interpretar(dados, variante=VARIANTE):
    if not isinstance(dados, dict) or not dados.get("tag_name"):
        raise ErroAtualizacao("Ainda não há nenhuma versão publicada.")
    apk = escolher_apk(dados.get("assets") or [], variante)
    versao = ".".join(str(n) for n in versao_tupla(dados["tag_name"]))
    if apk is None:
        raise ErroAtualizacao(f"A versão {versao} não tem o APK {variante}.")
    return {
        "versao": versao,
        "notas": (dados.get("body") or "").strip(),
        "url_apk": apk["browser_download_url"],
        "tamanho": int(apk.get("size") or 0),
        "pagina": dados.get("html_url") or PAGINA,
    }


def buscar_ultima(sessao=None):
    """Último Release. Lança ErroAtualizacao com mensagem clara se não conseguir."""
    sessao = sessao or Sessao()
    try:
        r = sessao.get(API, headers={"Accept": "application/vnd.github+json",
                                     "User-Agent": f"GanhosAppCelular/{__version__}"}, timeout=15)
    except Exception:
        raise ErroAtualizacao("Sem internet (ou o GitHub não respondeu).") from None
    if r.status_code == 404:
        raise ErroAtualizacao("Ainda não há nenhuma versão publicada.")
    if r.status_code == 403:
        raise ErroAtualizacao("O GitHub limitou as consultas por agora. Tente daqui a pouco.")
    if r.status_code != 200:
        raise ErroAtualizacao(f"O GitHub respondeu com erro {r.status_code}.")
    return interpretar(r.json())
