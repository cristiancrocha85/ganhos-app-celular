"""Configurações do app do celular."""

import json
import os
from pathlib import Path

# ---------------------------------------------------------------------------
# VERSÃO: True = app de teste ("Ganhos App Teste"), False = oficial.
# O GitHub gera os dois APKs: para o oficial ele troca esta linha sozinho.
# ---------------------------------------------------------------------------
TESTE = True

NOME_APP = "Ganhos App Teste" if TESTE else "Ganhos App"

# Mesma pasta da sincronização PC <-> notebook, numa subpasta só do celular
PASTA_REMOTA = "Ganhos App/celular_teste" if TESTE else "Ganhos App/celular"

# Serviço usado na primeira vez que o app abre (dá para trocar nas Configurações)
SERVICO_PADRAO = "dropbox" if TESTE else "onedrive"

# ---------------------------------------------------------------------------
# Chaves dos serviços. São públicas, não são senha.
# ---------------------------------------------------------------------------
ONEDRIVE_CLIENT_ID = "a93b8217-1a1d-476c-8055-9f0624b89dd1"
DROPBOX_APP_KEY = "hj1iguvqo7i4v57"

SERVICOS = ("onedrive", "dropbox", "nenhum")
NOMES_SERVICO = {"onedrive": "OneDrive", "dropbox": "Dropbox", "nenhum": "Nenhum"}

CONTAS = ["Conta Uber", "Carteira 99", "Conta Pix"]
ORIGENS = ["Uber", "99", "Particular", "Outro"]
CONTA_DA_ORIGEM = {"Uber": "Conta Uber", "99": "Carteira 99", "Particular": "Conta Pix", "Outro": "Conta Pix"}
TRANSF_DE = ["Carteira 99", "Conta Pix"]
TRANSF_PARA = ["Conta Uber", "Conta Pix"]
CATEGORIAS_SAIDA = ["Combustível", "Alimentação", "Pedágio", "Manutenção", "Empréstimo", "Outros"]


def categorias_do_resumo(resumo):
    """[(categoria, [subcategorias])] cadastradas no PC (vêm no resumo). O app só mostra;
    cadastrar é no PC. Sem resumo (ou PC antigo), usa a lista padrão sem subcategorias."""
    lista = []
    for c in (resumo or {}).get("categorias") or []:
        nome = str(c.get("nome") or "").strip() if isinstance(c, dict) else ""
        if nome:
            subs = [str(x).strip() for x in (c.get("subcategorias") or []) if str(x).strip()]
            lista.append((nome, subs))
    return lista or [(c, []) for c in CATEGORIAS_SAIDA]

TEMAS = ("automatico", "claro", "escuro")
NOMES_TEMA = {"automatico": "Automático", "claro": "Claro", "escuro": "Escuro"}


class Config:
    """Guarda serviço escolhido, tema e tokens num JSON dentro do app."""

    def __init__(self, pasta_dados):
        self.pasta = Path(pasta_dados)
        self.pasta.mkdir(parents=True, exist_ok=True)
        self.arquivo = self.pasta / "config.json"
        self.dados = {"servico": SERVICO_PADRAO, "tema": "automatico", "tokens": {}}
        try:
            self.dados.update(json.loads(self.arquivo.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
        # O app de teste passou a usar o Dropbox (o oficial fica no OneDrive)
        if TESTE and self.dados.get("migracao", 0) < 2:
            self.dados["servico"] = "dropbox"
            self.dados["migracao"] = 2
            try:
                self.salvar()
            except OSError:
                pass

    def salvar(self):
        temp = self.arquivo.with_suffix(".tmp")
        temp.write_text(json.dumps(self.dados, ensure_ascii=False), encoding="utf-8")
        os.replace(temp, self.arquivo)

    @property
    def servico(self):
        s = self.dados.get("servico", SERVICO_PADRAO)
        return s if s in SERVICOS else "nenhum"

    @servico.setter
    def servico(self, valor):
        self.dados["servico"] = valor if valor in SERVICOS else "nenhum"
        self.salvar()

    @property
    def tema(self):
        t = self.dados.get("tema", "automatico")
        return t if t in TEMAS else "automatico"

    @tema.setter
    def tema(self, valor):
        self.dados["tema"] = valor if valor in TEMAS else "automatico"
        self.salvar()

    @property
    def atualizacao_auto(self):
        """Procurar versão nova do app ao abrir (ligado por padrão)."""
        return bool(self.dados.get("atualizacao_auto", True))

    @atualizacao_auto.setter
    def atualizacao_auto(self, valor):
        self.dados["atualizacao_auto"] = bool(valor)
        self.salvar()

    def tokens(self, servico):
        return dict(self.dados.setdefault("tokens", {}).get(servico, {}))

    def guardar_tokens(self, servico, tokens):
        self.dados.setdefault("tokens", {})[servico] = dict(tokens)
        self.salvar()

    def apagar_tokens(self, servico):
        self.dados.setdefault("tokens", {}).pop(servico, None)
        self.salvar()
