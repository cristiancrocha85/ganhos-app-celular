"""
Teste celular -> pasta da nuvem -> banco do Ganhos App -> resumo -> celular.
Sem internet, sem Kivy e sem PySide6.

No PC, rode da pasta do programa (D:\\Visual\\Ganhos App), apontando para o app:
    python "D:\\Visual\\Ganhos App Celular\\testes\\teste_ponta_a_ponta.py"
(precisa do 'requests': pip install requests)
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

from nucleo import armazenamento as arm                    # noqa: E402
from nucleo.config import Config                           # noqa: E402
from nucleo.fila import Fila, Resumo, criar_lancamento     # noqa: E402
from nucleo.valores import formatar, ler_data             # noqa: E402

from ganhos.banco import Banco                             # noqa: E402
from ganhos.celular_nuvem import sincronizar               # noqa: E402
from ganhos.config import Ambiente                         # noqa: E402
from ganhos.modelos import Ciclo, Conta, Fonte             # noqa: E402
from ganhos.nuvem import Nuvem                             # noqa: E402


class NuvemLocal(arm.Armazenamento):
    """Finge ser o OneDrive do celular: grava direto na pasta que o PC enxerga."""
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


class Resp:
    def __init__(self, status, dados=None, conteudo=b"", texto=""):
        self.status_code, self._d, self.content = status, dados or {}, conteudo
        self.text = texto or json.dumps(self._d)

    def json(self):
        return self._d


class HttpFalso:
    def __init__(self, respostas):
        self.respostas, self.chamadas = list(respostas), []

    def _r(self, metodo, url, **kw):
        self.chamadas.append((metodo, url, kw))
        return self.respostas.pop(0)

    def post(self, url, **kw):
        return self._r("POST", url, **kw)

    def put(self, url, **kw):
        return self._r("PUT", url, **kw)

    def get(self, url, **kw):
        return self._r("GET", url, **kw)


def ok(cond, msg):
    if not cond:
        raise AssertionError(msg)
    print("  ok -", msg)


def envelhecer(pasta):
    velho = time.time() - 60
    for a in pasta.glob("*.json"):
        os.utime(a, (velho, velho))


def main():
    print("Valores")
    ok(formatar(21230) == "R$ 212,30", "21230 -> R$ 212,30")
    ok(formatar(123456789) == "R$ 1.234.567,89", "milhar com ponto")
    ok(ler_data("281126").isoformat() == "2026-11-28", "data curta")

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        onedrive = tmp / "OneDrive"
        onedrive.mkdir()
        amb = Ambiente(modo_teste=True, pasta_dados=tmp / "dados")
        nuvem = Nuvem(amb)
        banco = Banco(amb.arquivo_banco)
        banco.salvar_ciclo(Ciclo(date(2026, 11, 8), date(2026, 12, 5), 500000))
        hoje = date(2026, 11, 28)

        print("Nuvem desligada no PC = 'Nenhum'")
        ok(sincronizar(banco, nuvem, True, hoje) is None, "não faz nada")
        nuvem.ligar("OneDrive", onedrive)

        print("Celular lança sem internet e depois envia")
        celular = Path(tempfile.mkdtemp())
        fila = Fila(celular)
        fila.adicionar(criar_lancamento("ganho", 21230, "28/11/2026", origem="Uber", conta="Conta Uber"))
        fila.adicionar(criar_lancamento("ganho", 9600, "28/11/2026", origem="99", conta="Carteira 99"))
        fila.adicionar(criar_lancamento("ganho", 8000, "27/11/2026", origem="Particular", conta="Conta Pix"))
        fila.adicionar(criar_lancamento("transferencia", 9600, "28/11/2026", de="Carteira 99", para="Conta Uber"))
        fila.adicionar(criar_lancamento("transferencia", 8000, "28/11/2026", de="Conta Pix", para="Conta Uber"))
        fila.adicionar(criar_lancamento("saida", 15000, "27/11/2026", "posto", conta="Conta Uber",
                                        categoria="Combustível"))
        nuvem_cel = NuvemLocal(onedrive, "Ganhos App/celular_teste")
        ok(fila.enviar_todos(nuvem_cel) == 6, "6 enviados")
        pend = onedrive / "Ganhos App" / "celular_teste" / "pendentes"
        ok(len(list(pend.glob("*.json"))) == 6, "chegaram em Ganhos App/celular_teste/pendentes")
        (pend / "zz_ruim.json").write_text('{"versao":1,"id":"x","tipo":"ganho","valor_centavos":5}')
        envelhecer(pend)

        print("PC importa para o banco")
        res = sincronizar(banco, nuvem, True, hoje)
        ok(len(res.importados) == 6 and len(res.erros) == 1, f"6 importados, 1 erro ({res.erros})")
        g = banco.ganhos(date(2026, 11, 1), date(2026, 11, 30))
        ok(len(g) == 3, "3 ganhos no banco")
        uber = [x for x in g if x.fonte == Fonte.UBER][0]
        ok(uber.valor == 21230 and uber.conta == Conta.UBER and uber.destino is None, "Uber na Conta Uber")
        ok([x for x in g if x.fonte == Fonte.NOVENTA_E_NOVE][0].conta == Conta.CARTEIRA_99, "99 na Carteira 99")
        ok([x for x in g if x.fonte == Fonte.PARTICULAR][0].conta == Conta.PIX, "Particular na Conta Pix")
        s = banco.saidas(date(2026, 11, 1), date(2026, 11, 30))
        ok(s[0].categoria == "Combustível" and s[0].descricao == "posto", "saída com categoria")
        ok(len(banco.transferencias(date(2026, 11, 1), date(2026, 11, 30))) == 2, "2 transferências")
        ok((pend / "erros" / "zz_ruim.json").exists(), "arquivo ruim guardado em erros/")
        ok(not list(pend.glob("*.json")), "pendentes/ vazio")

        print("O mesmo lançamento chegando de novo não duplica")
        fila2 = Fila(Path(tempfile.mkdtemp()))
        lanc = criar_lancamento("ganho", 100, "28/11/2026", origem="Uber", conta="Conta Uber")
        fila2.adicionar(lanc)
        fila2.enviar_todos(nuvem_cel)
        (pend / "copia_repetida.json").write_text(json.dumps(lanc))   # mesmo id, outro arquivo
        envelhecer(pend)
        res = sincronizar(banco, nuvem, True, hoje)
        ok(len(res.importados) == 1 and res.repetidos == 1, "1 entrou, 1 ignorado")

        print("Resumo para o celular")
        r = Resumo(celular).atualizar(nuvem_cel)
        # Uber 212,30 + 1,00 + 96,00 + 80,00 (transferências) - 150,00 = 239,30
        ok(r["contas"]["Conta Uber"] == 23930, f"Conta Uber {r['contas']['Conta Uber']}")
        ok(r["contas"]["Conta Pix"] == 0 and "Carteira 99" not in r["contas"], "Pix zerado, Carteira 99 some")
        ok(r["saldo_total_centavos"] == 21230 + 100 + 9600 + 8000 - 15000, "saldo total = ganhos − saídas")
        ok(r["meta_centavos"] == 500000 and r["mes"] == "Nov–Dez 2026", "meta e ciclo")
        ok(r["ultimos"][0]["data"] == "2026-11-28", "últimos, mais novo primeiro")

        print("Versão oficial usa outra pasta")
        amb_of = Ambiente(modo_teste=False, pasta_dados=tmp / "dados")
        n_of = Nuvem(amb_of)
        n_of.ligar("OneDrive", onedrive)
        b_of = Banco(amb_of.arquivo_banco)
        sincronizar(b_of, n_of, False, hoje)
        ok((onedrive / "Ganhos App" / "celular" / "resumo.json").exists(), "Ganhos App/celular")
        ok(not b_of.ganhos(date(2026, 1, 1), date(2026, 12, 31)), "banco oficial não recebeu nada do teste")
        banco.fechar()
        b_of.fechar()

    print("OneDrive (HTTP simulado)")
    with tempfile.TemporaryDirectory() as tmp:
        cfg = Config(tmp)
        http = HttpFalso([
            Resp(200, {"user_code": "ABCD-123", "verification_uri": "https://microsoft.com/devicelogin",
                       "device_code": "dc", "interval": 0, "expires_in": 60}),
            Resp(400, {"error": "authorization_pending"}),
            Resp(200, {"access_token": "AT", "refresh_token": "RT", "expires_in": 3600}),
            Resp(201),
            Resp(404),
        ])
        od = arm.OneDrive(cfg, "Ganhos App/celular_teste", "cid", http=http)
        info = od.iniciar_login()
        od.aguardar_login(info)
        ok(od.conectado(), "login por código")
        od.enviar("pendentes/a.json", b"{}")
        ok("Ganhos%20App/celular_teste/pendentes/a.json:/content" in http.chamadas[3][1], "URL de envio")
        ok(od.baixar("resumo.json") is None, "resumo inexistente -> None")
        cfg.guardar_tokens("onedrive", {"access_token": "X", "refresh_token": "RT", "expira": 0})
        http.respostas = [Resp(200, {"access_token": "NOVO", "expires_in": 3600}), Resp(200, conteudo=b"oi")]
        ok(od.baixar("resumo.json") == b"oi", "renova o token sozinho")

    print("Dropbox (HTTP simulado)")
    with tempfile.TemporaryDirectory() as tmp:
        cfg = Config(tmp)
        http = HttpFalso([Resp(200, {"access_token": "AT", "refresh_token": "RT"}), Resp(200)])
        db = arm.Dropbox(cfg, "Ganhos App/celular_teste", "key", http=http)
        ok("code_challenge=" in db.iniciar_login()["site"], "link de autorização")
        db.concluir_login("CODIGO")
        db.enviar("pendentes/a.json", b"{}")
        arg = json.loads(http.chamadas[1][2]["headers"]["Dropbox-API-Arg"])
        ok(arg["path"] == "/Ganhos App/celular_teste/pendentes/a.json", "caminho no Dropbox")

    print("Nenhum")
    ok(not arm.criar("nenhum", Config(tempfile.mkdtemp()), "x").conectado(), "bloqueia")

    print("\nTUDO CERTO")


if __name__ == "__main__":
    main()
