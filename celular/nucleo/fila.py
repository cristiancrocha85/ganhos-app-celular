"""
Fila de lançamentos no celular: cada lançamento é guardado aqui primeiro
e só sai da fila quando chega na pasta 'pendentes' da nuvem.
Sem internet, nada se perde.
"""

import json
import os
import uuid
from datetime import datetime
from pathlib import Path

from .valores import ler_data

VERSAO = 1


def criar_lancamento(tipo, valor_centavos, data_texto, descricao="",
                     origem=None, conta=None, de=None, para=None, categoria=None) -> dict:
    if tipo not in ("ganho", "transferencia", "saida"):
        raise ValueError("Escolha Ganho, Transferência ou Saída")
    if valor_centavos <= 0:
        raise ValueError("Digite o valor")
    data = ler_data(data_texto)
    lanc = {
        "versao": VERSAO,
        "acao": "novo",
        "id": uuid.uuid4().hex,
        "criado_em": datetime.now().isoformat(timespec="seconds"),
        "dispositivo": "celular",
        "tipo": tipo,
        "valor_centavos": int(valor_centavos),
        "data": data.isoformat(),
        "descricao": (descricao or "").strip()[:200],
    }
    if tipo == "ganho":
        lanc.update(origem=origem, conta=conta)
    elif tipo == "transferencia":
        if de == para:
            raise ValueError("Origem e destino iguais")
        lanc.update(de=de, para=para)
    else:
        lanc.update(conta=conta, categoria=categoria or "Outros")
    return lanc


class Fila:
    def __init__(self, pasta_dados):
        self.pasta = Path(pasta_dados) / "fila"
        self.pasta.mkdir(parents=True, exist_ok=True)

    def adicionar(self, lanc: dict) -> str:
        nome = f"{datetime.now():%Y%m%d_%H%M%S}_{lanc['id'][:8]}.json"
        temp = self.pasta / (nome + ".tmp")
        temp.write_text(json.dumps(lanc, ensure_ascii=False, indent=1), encoding="utf-8")
        os.replace(temp, self.pasta / nome)
        return nome

    def arquivos(self):
        return sorted(self.pasta.glob("*.json"))

    def itens(self):
        saida = []
        for a in self.arquivos():
            try:
                saida.append(json.loads(a.read_text(encoding="utf-8")))
            except (OSError, ValueError):
                pass
        return saida

    def quantidade(self) -> int:
        return len(self.arquivos())

    def enviar_todos(self, armazenamento) -> int:
        """Envia o que estiver na fila. Para no primeiro erro (tenta de novo depois)."""
        enviados = 0
        for a in self.arquivos():
            armazenamento.enviar(f"pendentes/{a.name}", a.read_bytes())
            a.unlink()
            enviados += 1
        return enviados

    def descartar_todos(self) -> int:
        n = 0
        for a in self.arquivos():
            a.unlink()
            n += 1
        return n


class Resumo:
    """Último resumo.json baixado, guardado para mostrar mesmo sem internet."""

    def __init__(self, pasta_dados):
        self.arquivo = Path(pasta_dados) / "resumo_cache.json"

    def ler(self):
        try:
            return json.loads(self.arquivo.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return None

    def atualizar(self, armazenamento):
        conteudo = armazenamento.baixar("resumo.json")
        if conteudo is None:
            return None
        dados = json.loads(conteudo.decode("utf-8"))
        self.arquivo.write_text(json.dumps(dados, ensure_ascii=False), encoding="utf-8")
        return dados
