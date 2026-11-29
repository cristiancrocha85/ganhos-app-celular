"""Configurações do app do celular."""

import json
import os
from pathlib import Path

# ---------------------------------------------------------------------------
# VERSÃO: True = app de teste ("Ganhos App Teste"), False = oficial.
# Também troque "package.name" e "title" no buildozer.spec.
# ---------------------------------------------------------------------------
TESTE = True

NOME_APP = "Ganhos App Teste" if TESTE else "Ganhos App"
# Mesma pasta da sincronização PC <-> notebook, numa subpasta só do celular
PASTA_REMOTA = "Ganhos App/celular_teste" if TESTE else "Ganhos App/celular"

CATEGORIAS_SAIDA = ["Combustível", "Alimentação", "Pedágio", "Manutenção", "Empréstimo", "Outros"]

# ---------------------------------------------------------------------------
# Chaves dos serviços (veja o LEIA-ME, passo 2). São públicas, não são senha.
# ---------------------------------------------------------------------------
ONEDRIVE_CLIENT_ID = "a93b8217-1a1d-476c-8055-9f0624b89dd1"     # "ID do aplicativo (cliente)" do registro na Microsoft
DROPBOX_APP_KEY = ""        # "App key" do app criado no Dropbox

SERVICOS = ("onedrive", "dropbox", "nenhum")
NOMES_SERVICO = {"onedrive": "OneDrive", "dropbox": "Dropbox", "nenhum": "Nenhum"}


class Config:
    """Guarda serviço escolhido e tokens num JSON dentro do app."""

    def __init__(self, pasta_dados):
        self.pasta = Path(pasta_dados)
        self.pasta.mkdir(parents=True, exist_ok=True)
        self.arquivo = self.pasta / "config.json"
        self.dados = {"servico": "nenhum", "tokens": {}}
        try:
            self.dados.update(json.loads(self.arquivo.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass

    def salvar(self):
        temp = self.arquivo.with_suffix(".tmp")
        temp.write_text(json.dumps(self.dados, ensure_ascii=False), encoding="utf-8")
        os.replace(temp, self.arquivo)

    @property
    def servico(self):
        s = self.dados.get("servico", "nenhum")
        return s if s in SERVICOS else "nenhum"

    @servico.setter
    def servico(self, valor):
        self.dados["servico"] = valor if valor in SERVICOS else "nenhum"
        self.salvar()

    def tokens(self, servico):
        return dict(self.dados.setdefault("tokens", {}).get(servico, {}))

    def guardar_tokens(self, servico, tokens):
        self.dados.setdefault("tokens", {})[servico] = dict(tokens)
        self.salvar()

    def apagar_tokens(self, servico):
        self.dados.setdefault("tokens", {}).pop(servico, None)
        self.salvar()
