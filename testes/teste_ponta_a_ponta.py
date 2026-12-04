"""
Teste celular -> pasta da nuvem -> banco do Ganhos App -> resumo -> celular.
Sem internet, sem Kivy e sem PySide6.

No PC, rode da pasta do programa (D:\\Visual\\Ganhos App):
    python "<pasta do app>\\testes\\teste_ponta_a_ponta.py"
"""

import json
import os
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RAIZ / "celular"))
sys.path.insert(0, os.environ.get("GANHOS_PROGRAMA", os.getcwd()))   # pasta com 'ganhos/'

from nucleo import armazenamento as arm                      # noqa: E402
from nucleo import saldo                                     # noqa: E402
from nucleo.config import Config                             # noqa: E402
from nucleo.fila import Fila, Resumo, criar_correcao, criar_lancamento  # noqa: E402

from ganhos.banco import Banco                               # noqa: E402
from ganhos.celular_nuvem import sincronizar                 # noqa: E402
from ganhos.config import Ambiente                           # noqa: E402
from ganhos.modelos import Ciclo, Conta, Fonte               # noqa: E402
from ganhos.nuvem import Nuvem                               # noqa: E402

HOJE = date(2026, 12, 4)


class NuvemLocal(arm.Armazenamento):
    chave = "local"

    def __init__(self, raiz, pasta_remota):
        super().__init__(Config(tempfile.mkdtemp()), pasta_remota, http=object())
        self.raiz = Path(raiz)

    def conectado(self):
        return True

    def enviar(self, caminho, conteudo):
        p = self.raiz / self._completo(caminho)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(conteudo)

    def baixar(self, caminho):
        p = self.raiz / self._completo(caminho)
        return p.read_bytes() if p.exists() else None


def ok(cond, msg):
    if not cond:
        raise AssertionError(msg)
    print("  ok -", msg)


def envelhecer(pasta):
    velho = time.time() - 60
    for a in pasta.glob("*.json"):
        os.utime(a, (velho, velho))


def visao(cel):
    r = Resumo(cel).ler()
    f = Fila(cel)
    f.enviados.limpar_confirmados(r)
    return saldo.montar(r, f.itens(), f.enviados.itens())


def main():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        dropbox = tmp / "Dropbox"
        dropbox.mkdir()
        amb = Ambiente(modo_teste=True, pasta_dados=tmp / "dados")
        nuvem = Nuvem(amb)
        nuvem.ligar("Dropbox", dropbox)
        banco = Banco(amb.arquivo_banco)
        banco.salvar_ciclo(Ciclo(date(2026, 11, 8), date(2026, 12, 5), 500000))

        cel = Path(tempfile.mkdtemp())
        fila = Fila(cel)
        nuvem_cel = NuvemLocal(dropbox, "Ganhos App/celular_teste")
        pend = dropbox / "Ganhos App" / "celular_teste" / "pendentes"

        print("Celular lança (inclui saída da Carteira 99)")
        fila.adicionar(criar_lancamento("ganho", 21230, "04/12/2026", origem="Uber", conta="Conta Uber"))
        fila.adicionar(criar_lancamento("ganho", 9600, "04/12/2026", origem="99", conta="Carteira 99"))
        fila.adicionar(criar_lancamento("saida", 1000, "04/12/2026", conta="Carteira 99", categoria="Outros"))
        fila.adicionar(criar_lancamento("transferencia", 8600, "04/12/2026", de="Carteira 99", para="Conta Uber"))
        v = visao(cel)
        ok(v["n_pendentes"] == 4 and v["saldo_total"] == 21230 + 9600 - 1000, "saldo na hora, 4 pendentes")
        ok(dict((c, x) for c, x, _p in v["contas"])["Carteira 99"] == 0, "Carteira 99: +96 −10 −86 = 0")
        ok(fila.enviar_todos(nuvem_cel) == 4 and len(fila.enviados.itens()) == 4, "enviados, aguardando o PC")
        envelhecer(pend)

        print("PC importa e grava o resumo")
        res = sincronizar(banco, nuvem, True, HOJE)
        ok(len(res.importados) == 4 and not res.erros, "4 importados")
        s = banco.saidas(date(2026, 12, 1), date(2026, 12, 31))
        ok(s[0].conta == Conta.CARTEIRA_99, "saída da Carteira 99 no banco")
        Resumo(cel).atualizar(nuvem_cel)
        v = visao(cel)
        ok(v["n_pendentes"] == 0 and not fila.enviados.itens(), "PC confirmou: nada pendente")
        ok(v["saldo_total"] == 29830 and len(v["lancamentos"]) == 4, "saldo do PC e lista do ciclo")
        ok(v["pagamento"] == "2026-12-05" and v["meta"] == 500000, "meta e pagamento")

        print("Corrigir e excluir pelo celular")
        uber = [x for x in v["lancamentos"] if x["tipo"] == "ganho" and x["valor_centavos"] == 21230][0]
        saida = [x for x in v["lancamentos"] if x["tipo"] == "saida"][0]
        fila.adicionar(criar_correcao(uber, excluir=False, valor_certo=20000))
        fila.adicionar(criar_correcao(saida, excluir=True))
        v = visao(cel)
        ok(v["saldo_total"] == 29830 - 1230 + 1000 and v["n_pendentes"] == 2, "saldo já com as correções")
        fila.enviar_todos(nuvem_cel)
        envelhecer(pend)
        res = sincronizar(banco, nuvem, True, HOJE)
        ok(len(res.correcoes) == 2 and not res.erros, f"PC aplicou as 2 correções {res.correcoes}")
        g = [x for x in banco.ganhos(date(2026, 12, 1), date(2026, 12, 31)) if x.fonte == Fonte.UBER][0]
        ok(g.valor == 20000, "valor corrigido no banco")
        ok(not banco.saidas(date(2026, 12, 1), date(2026, 12, 31)), "saída excluída no banco")
        Resumo(cel).atualizar(nuvem_cel)
        v = visao(cel)
        ok(v["n_pendentes"] == 0 and v["saldo_total"] == 29600, "confirmado: saldo 296,00")

        print("Correção que o PC não acha vai para erros e aparece no celular")
        falso = dict(uber, valor_centavos=77777)
        fila.adicionar(criar_correcao(falso, excluir=True))
        fila.enviar_todos(nuvem_cel)
        envelhecer(pend)
        res = sincronizar(banco, nuvem, True, HOJE)
        ok(len(res.erros) == 1, "recusada")
        Resumo(cel).atualizar(nuvem_cel)
        v = visao(cel)
        ok(v["n_erros"] == 1 and v["n_pendentes"] == 0, "aparece como recusado (fora do saldo)")
        Fila(cel).enviados.esquecer(v["lancamentos"][0]["id"] if v["lancamentos"][0].get("erro") else [x for x in v["lancamentos"] if x.get("erro")][0]["id"])
        ok(visao(cel)["n_erros"] == 0, "aviso removido")

        print("Repetido não duplica")
        lanc = criar_lancamento("ganho", 100, "04/12/2026", origem="Uber", conta="Conta Uber")
        (pend / "a.json").write_text(json.dumps(lanc))
        (pend / "b.json").write_text(json.dumps(lanc))
        envelhecer(pend)
        res = sincronizar(banco, nuvem, True, HOJE)
        ok(len(res.importados) == 1 and res.repetidos == 1, "1 entrou, 1 ignorado")
        banco.fechar()

    print("\nTUDO CERTO")


if __name__ == "__main__":
    main()
