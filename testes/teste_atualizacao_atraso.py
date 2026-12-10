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
        {"name": "Ganhos_App_Oficial.apk", "browser_download_url": "https://x/oficial.apk", "size": 10},
        {"name": "Ganhos_App_Teste.apk", "browser_download_url": "https://x/teste.apk", "size": 11},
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


def teste_pendente_separado():
    resumo = {"meta_centavos": 310000, "saldo_total_centavos": 50000, "contas": {"Conta Uber": 50000},
              "pendente_centavos": 37861, "pendencias": [{"descricao": "Ciclo 08/11", "falta_centavos": 37861}]}
    v = saldo.montar(resumo, [], [])
    assert v["em_aberto"] == 37861 and v["livre"] == 12139 and v["saldo_total"] == 50000
    assert v["faltam"] == 310000 - 12139 and v["porcentagem"] == 3 and len(v["pendencias"]) == 1
    v = saldo.montar({"meta_centavos": 1000, "saldo_total_centavos": 500}, [], [])   # PC antigo
    assert v["em_aberto"] == 0 and v["livre"] == 500 and v["faltam"] == 500


def teste_vencido_sem_o_pc_avisar():
    from datetime import date
    resumo = {"meta_centavos": 310000, "saldo_total_centavos": 272139, "pagamento": "2026-12-05"}
    v = saldo.montar(resumo, [], [], hoje=date(2026, 12, 8))
    assert v["vencido"] and not v["atrasado"] and v["dias_atraso"] == 3 and v["faltam"] == 37861
    v = saldo.montar(resumo, [], [], hoje=date(2026, 12, 5))           # no próprio dia ainda não venceu
    assert not v["vencido"] and v["dias_atraso"] == 0
    resumo.update(atrasado=True, dias_atraso=3)                          # o PC já marcou o atraso
    v = saldo.montar(resumo, [], [], hoje=date(2026, 12, 8))
    assert v["atrasado"] and not v["vencido"] and v["dias_atraso"] == 3


def teste_pendente_maior_que_saldo_nao_soma():
    v = saldo.montar({"meta_centavos": 310000, "saldo_total_centavos": 843, "pendente_centavos": 40000}, [], [])
    assert v["faltam"] == 310000 and v["porcentagem"] == 0 and v["livre"] == 843 - 40000


def teste_categorias_vindas_do_pc():
    from nucleo.config import CATEGORIAS_SAIDA, categorias_do_resumo
    from nucleo.fila import criar_lancamento
    assert categorias_do_resumo(None) == [(c, []) for c in CATEGORIAS_SAIDA]        # PC antigo
    r = {"categorias": [{"nome": "Manutenção", "subcategorias": ["Pneu", "Óleo"]}, {"nome": "Pedágio"}]}
    assert categorias_do_resumo(r) == [("Manutenção", ["Pneu", "Óleo"]), ("Pedágio", [])]
    lanc = criar_lancamento("saida", 5000, "09/12/2026", conta="Conta Uber", categoria="Manutenção",
                            subcategoria="Pneu")
    assert lanc["subcategoria"] == "Pneu"
    assert "subcategoria" not in criar_lancamento("saida", 100, "09/12/2026", conta="Conta Uber",
                                                  categoria="Pedágio")


if __name__ == "__main__":
    for nome, f in list(globals().items()):
        if nome.startswith("teste_") and callable(f):
            f()
            print("ok", nome)
    print("TUDO CERTO")
