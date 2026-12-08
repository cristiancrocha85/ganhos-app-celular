"""Atualização pelo GitHub e aviso de atraso (sem internet e sem Kivy).

    python testes/teste_atualizacao_atraso.py
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "celular"))

from nucleo import atualizacao as at          # noqa: E402
from nucleo import saldo                      # noqa: E402
from nucleo.http import Resposta              # noqa: E402

RELEASE = {
    "tag_name": "v1.1.0", "body": "Novidades", "html_url": "https://github.com/x/y/releases/tag/v1.1.0",
    "assets": [
        {"name": "GanhosApp-oficial-1.1.0.apk", "browser_download_url": "https://x/oficial.apk", "size": 10},
        {"name": "GanhosApp-teste-1.1.0.apk", "browser_download_url": "https://x/teste.apk", "size": 11},
    ],
}


class SessaoFalsa:
    def __init__(self, status, dados):
        self.status, self.dados = status, dados

    def get(self, url, **kw):
        import json
        return Resposta(self.status, json.dumps(self.dados).encode())


def teste_versoes():
    assert at.versao_tupla("v1.2.10") == (1, 2, 10)
    assert at.e_mais_nova("v1.1.0", "1.0.2") and not at.e_mais_nova("1.0.2", "1.0.2")
    assert at.e_mais_nova("1.0.10", "1.0.9")


def teste_escolhe_o_apk_certo():
    assert at.interpretar(RELEASE, "oficial")["url_apk"] == "https://x/oficial.apk"
    i = at.interpretar(RELEASE, "teste")
    assert i["url_apk"] == "https://x/teste.apk" and i["versao"] == "1.1.0" and i["notas"] == "Novidades"


def teste_erros():
    for status, dados, trecho in ((404, {}, "nenhuma versão"), (403, {}, "limitou"),
                                  (200, {"tag_name": "v2", "assets": []}, "não tem o APK")):
        try:
            at.buscar_ultima(SessaoFalsa(status, dados))
        except at.ErroAtualizacao as e:
            assert trecho in str(e), (trecho, e)
        else:
            raise AssertionError("deveria dar erro")
    assert at.buscar_ultima(SessaoFalsa(200, RELEASE))["versao"] == "1.1.0"


def teste_atraso_no_resumo():
    resumo = {"meta_centavos": 120000, "saldo_total_centavos": 80000, "contas": {"Conta Uber": 50000,
              "Conta Pix": 30000}, "atrasado": True, "dias_atraso": 3, "vencimento": "2026-12-05",
              "faltou_anterior_centavos": 20000, "pagamento": "2026-12-05"}
    v = saldo.montar(resumo, [], [])
    assert v["atrasado"] and v["dias_atraso"] == 3 and v["faltam"] == 40000 and v["faltou_anterior"] == 20000
    v = saldo.montar({"meta_centavos": 1000}, [], [])           # PC antigo: sem os campos novos
    assert not v["atrasado"] and v["dias_atraso"] == 0


if __name__ == "__main__":
    for nome, f in list(globals().items()):
        if nome.startswith("teste_") and callable(f):
            f()
            print("ok", nome)
    print("TUDO CERTO")
