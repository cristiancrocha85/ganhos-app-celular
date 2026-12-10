"""
Lançamentos do celular.

Caminho de cada lançamento (ou correção):
  1. Fila      -> guardado no celular, ainda não enviado (sem internet, por exemplo)
  2. Enviados  -> já está na pasta 'pendentes' da nuvem, esperando o PC importar
  3. Confirmado-> o PC importou (o id aparece no resumo.json); sai dos Enviados

Enquanto não é confirmado, o lançamento entra no saldo mostrado no celular,
em outra cor.
"""

import json
import os
import uuid
from datetime import datetime
from pathlib import Path

from .valores import ler_data

VERSAO = 1
TIPOS = ("ganho", "transferencia", "saida")


def _agora():
    return datetime.now().isoformat(timespec="seconds")


def criar_lancamento(tipo, valor_centavos, data_texto, descricao="",
                     origem=None, conta=None, de=None, para=None, categoria=None,
                     subcategoria=None) -> dict:
    if tipo not in TIPOS:
        raise ValueError("Escolha Ganho, Transferência ou Saída")
    if valor_centavos <= 0:
        raise ValueError("Digite o valor")
    try:
        data = ler_data(data_texto)
    except ValueError:
        raise ValueError("Data inválida. Use dd/mm/aaaa") from None
    lanc = {
        "versao": VERSAO,
        "acao": "novo",
        "id": uuid.uuid4().hex,
        "criado_em": _agora(),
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
        if subcategoria:
            lanc["subcategoria"] = subcategoria
    return lanc


def criar_correcao(alvo: dict, excluir: bool, valor_certo: int = 0) -> dict:
    """
    alvo: o lançamento como aparece no histórico (do resumo do PC ou do próprio celular).
    O PC acha o lançamento pela data + valor + tipo (mesmo jeito do Google Forms).
    """
    if not excluir and valor_certo <= 0:
        raise ValueError("Digite o valor certo")
    if not excluir and valor_certo == alvo["valor_centavos"]:
        raise ValueError("O valor é o mesmo")
    return {
        "versao": VERSAO,
        "acao": "excluir" if excluir else "corrigir",
        "id": uuid.uuid4().hex,
        "criado_em": _agora(),
        "dispositivo": "celular",
        "tipo": alvo["tipo"],
        "data": alvo["data"],
        "valor_errado": int(alvo["valor_centavos"]),
        "valor_certo": 0 if excluir else int(valor_certo),
        # só para o celular mostrar o efeito no saldo antes de o PC confirmar:
        "alvo": {k: alvo.get(k) for k in ("tipo", "data", "valor_centavos", "descricao",
                                           "conta", "de", "para", "categoria", "origem")},
    }


def _gravar_json(caminho: Path, dados: dict):
    temp = caminho.with_name(caminho.name + ".tmp")
    temp.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(temp, caminho)


class Fila:
    def __init__(self, pasta_dados):
        self.pasta = Path(pasta_dados) / "fila"
        self.pasta.mkdir(parents=True, exist_ok=True)
        self.enviados = Enviados(pasta_dados)

    @staticmethod
    def nome_arquivo(item: dict) -> str:
        quando = item.get("criado_em", _agora()).replace("-", "").replace(":", "").replace("T", "_")
        return f"{quando}_{item['id'][:8]}.json"

    def adicionar(self, item: dict) -> str:
        nome = self.nome_arquivo(item)
        _gravar_json(self.pasta / nome, item)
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

    def _achar(self, id_):
        for a in self.arquivos():
            if id_[:8] in a.name:
                try:
                    if json.loads(a.read_text(encoding="utf-8")).get("id") == id_:
                        return a
                except (OSError, ValueError):
                    pass
        return None

    def esta_na_fila(self, id_) -> bool:
        return self._achar(id_) is not None

    def alterar_valor(self, id_, valor_centavos) -> bool:
        """Corrige um lançamento que ainda nem saiu do celular."""
        a = self._achar(id_)
        if a is None:
            return False
        dados = json.loads(a.read_text(encoding="utf-8"))
        dados["valor_centavos"] = int(valor_centavos)
        _gravar_json(a, dados)
        return True

    def remover(self, id_) -> bool:
        a = self._achar(id_)
        if a is None:
            return False
        a.unlink()
        return True

    def enviar_todos(self, armazenamento) -> int:
        """Envia o que estiver na fila. Para no primeiro erro (tenta de novo depois)."""
        enviados = 0
        for a in self.arquivos():
            conteudo = a.read_bytes()
            armazenamento.enviar(f"pendentes/{a.name}", conteudo)
            try:
                self.enviados.registrar(json.loads(conteudo.decode("utf-8")))
            except ValueError:
                pass
            a.unlink()
            enviados += 1
        return enviados

    def descartar_todos(self) -> int:
        n = 0
        for a in self.arquivos():
            a.unlink()
            n += 1
        return n


class Enviados:
    """Já estão na nuvem, mas o PC ainda não confirmou."""

    def __init__(self, pasta_dados):
        self.arquivo = Path(pasta_dados) / "enviados.json"

    def _ler(self) -> dict:
        try:
            return json.loads(self.arquivo.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def _gravar(self, dados):
        _gravar_json(self.arquivo, dados)

    def registrar(self, item: dict):
        dados = self._ler()
        item = dict(item)
        item["enviado_em"] = _agora()
        dados[item["id"]] = item
        self._gravar(dados)

    def itens(self):
        return list(self._ler().values())

    def limpar_confirmados(self, resumo: dict | None) -> None:
        """Tira os que o PC já confirmou no resumo."""
        if not resumo:
            return
        dados = self._ler()
        if not dados:
            return
        confirmados = resumo.get("app_confirmados")
        if confirmados is not None:
            # os recusados pelo PC continuam na lista (aparecem em vermelho) até você remover o aviso
            ok = set(confirmados)
            novos = {k: v for k, v in dados.items() if k not in ok}
        else:
            # PC antigo, sem a lista de ids: confirma tudo que foi enviado antes de
            # um resumo gerado sem nada aguardando na pasta.
            gerado = resumo.get("gerado_em", "")
            if resumo.get("pendentes_aguardando", 1) == 0:
                novos = {k: v for k, v in dados.items() if v.get("enviado_em", "") > gerado}
            else:
                novos = dados
        if novos != dados:
            self._gravar(novos)

    def esquecer(self, id_):
        dados = self._ler()
        if dados.pop(id_, None) is not None:
            self._gravar(dados)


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
        _gravar_json(self.arquivo, dados)
        return dados

    def apagar(self):
        try:
            self.arquivo.unlink()
        except OSError:
            pass
