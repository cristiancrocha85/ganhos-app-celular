"""
Peça de armazenamento: o resto do app só usa enviar() e baixar().
OneDrive e Dropbox já vêm prontos; "Nenhum" bloqueia tudo.
"""

import base64
import hashlib
import json
import secrets
import time
from urllib.parse import quote, urlencode

import requests

TIMEOUT = 20


class ErroArmazenamento(Exception):
    pass


class PrecisaLogin(ErroArmazenamento):
    pass


class Armazenamento:
    chave = "base"
    nome = "Base"

    def __init__(self, config, pasta_remota, http=None):
        self.config = config
        self.pasta = pasta_remota.strip("/")
        self.http = http or requests.Session()

    # -- login ---------------------------------------------------------------
    def conectado(self) -> bool:
        return bool(self.config.tokens(self.chave).get("refresh_token"))

    def sair(self):
        self.config.apagar_tokens(self.chave)

    # -- arquivos (caminho relativo à pasta do app, ex.: "pendentes/x.json") --
    def enviar(self, caminho: str, conteudo: bytes) -> None:
        raise NotImplementedError

    def baixar(self, caminho: str):
        """Devolve bytes, ou None se o arquivo não existe."""
        raise NotImplementedError

    def _completo(self, caminho):
        return f"{self.pasta}/{caminho.strip('/')}"


# ---------------------------------------------------------------------------
class Nenhum(Armazenamento):
    chave = "nenhum"
    nome = "Nenhum"

    def conectado(self):
        return False

    def enviar(self, caminho, conteudo):
        raise ErroArmazenamento("Sincronização desligada")

    def baixar(self, caminho):
        raise ErroArmazenamento("Sincronização desligada")


# ---------------------------------------------------------------------------
class OneDrive(Armazenamento):
    """
    Login por código (device code): o app mostra um código, você abre
    microsoft.com/devicelogin, digita e entra na sua conta. Sem senha no app.
    """
    chave = "onedrive"
    nome = "OneDrive"
    LOGIN = "https://login.microsoftonline.com/consumers/oauth2/v2.0"
    GRAPH = "https://graph.microsoft.com/v1.0/me/drive/root:"
    ESCOPO = "Files.ReadWrite offline_access"

    def __init__(self, config, pasta_remota, client_id, http=None):
        super().__init__(config, pasta_remota, http)
        self.client_id = client_id

    def iniciar_login(self) -> dict:
        if not self.client_id:
            raise ErroArmazenamento("Falta o ONEDRIVE_CLIENT_ID em nucleo/config.py")
        r = self.http.post(f"{self.LOGIN}/devicecode",
                           data={"client_id": self.client_id, "scope": self.ESCOPO},
                           timeout=TIMEOUT)
        if r.status_code != 200:
            raise ErroArmazenamento(f"Microsoft recusou o login: {r.text[:200]}")
        d = r.json()
        return {"codigo": d["user_code"], "site": d["verification_uri"],
                "device_code": d["device_code"], "intervalo": int(d.get("interval", 5)),
                "expira": time.time() + int(d.get("expires_in", 900))}

    def aguardar_login(self, info: dict, cancelado=lambda: False) -> None:
        """Fica perguntando à Microsoft até você terminar o login no site."""
        intervalo = info["intervalo"]
        while time.time() < info["expira"]:
            if cancelado():
                raise ErroArmazenamento("Login cancelado")
            r = self.http.post(f"{self.LOGIN}/token", data={
                "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
                "client_id": self.client_id, "device_code": info["device_code"]},
                timeout=TIMEOUT)
            d = r.json()
            if r.status_code == 200:
                self._guardar(d)
                return
            erro = d.get("error")
            if erro == "authorization_pending":
                time.sleep(intervalo)
            elif erro == "slow_down":
                intervalo += 5
                time.sleep(intervalo)
            else:
                raise ErroArmazenamento(d.get("error_description", str(erro))[:200])
        raise ErroArmazenamento("O código expirou. Tente conectar de novo.")

    def _guardar(self, d):
        antigo = self.config.tokens(self.chave)
        self.config.guardar_tokens(self.chave, {
            "access_token": d["access_token"],
            "refresh_token": d.get("refresh_token") or antigo.get("refresh_token"),
            "expira": time.time() + int(d.get("expires_in", 3600)) - 120,
        })

    def _token(self):
        t = self.config.tokens(self.chave)
        if not t.get("refresh_token"):
            raise PrecisaLogin("Conecte o OneDrive nas Configurações")
        if t.get("access_token") and time.time() < t.get("expira", 0):
            return t["access_token"]
        r = self.http.post(f"{self.LOGIN}/token", data={
            "grant_type": "refresh_token", "client_id": self.client_id,
            "refresh_token": t["refresh_token"], "scope": self.ESCOPO}, timeout=TIMEOUT)
        if r.status_code != 200:
            raise PrecisaLogin("O login do OneDrive venceu. Conecte de novo.")
        self._guardar(r.json())
        return self.config.tokens(self.chave)["access_token"]

    def _url(self, caminho):
        return f"{self.GRAPH}/{quote(self._completo(caminho))}:/content"

    def enviar(self, caminho, conteudo):
        r = self.http.put(self._url(caminho), data=conteudo, timeout=TIMEOUT,
                          headers={"Authorization": f"Bearer {self._token()}",
                                   "Content-Type": "application/json"})
        if r.status_code not in (200, 201):
            raise ErroArmazenamento(f"OneDrive: erro {r.status_code} ao enviar")

    def baixar(self, caminho):
        r = self.http.get(self._url(caminho), timeout=TIMEOUT,
                          headers={"Authorization": f"Bearer {self._token()}"})
        if r.status_code == 404:
            return None
        if r.status_code != 200:
            raise ErroArmazenamento(f"OneDrive: erro {r.status_code} ao baixar")
        return r.content


# ---------------------------------------------------------------------------
class Dropbox(Armazenamento):
    """
    Login: o app abre o site do Dropbox, você autoriza, copia o código
    que aparece e cola no app.
    """
    chave = "dropbox"
    nome = "Dropbox"
    AUTORIZAR = "https://www.dropbox.com/oauth2/authorize"
    TOKEN = "https://api.dropboxapi.com/oauth2/token"
    CONTEUDO = "https://content.dropboxapi.com/2/files"

    def __init__(self, config, pasta_remota, app_key, http=None):
        super().__init__(config, pasta_remota, http)
        self.app_key = app_key
        self._verificador = None

    def iniciar_login(self) -> dict:
        if not self.app_key:
            raise ErroArmazenamento("Falta o DROPBOX_APP_KEY em nucleo/config.py")
        self._verificador = secrets.token_urlsafe(64)[:96]
        desafio = base64.urlsafe_b64encode(
            hashlib.sha256(self._verificador.encode()).digest()).decode().rstrip("=")
        url = self.AUTORIZAR + "?" + urlencode({
            "client_id": self.app_key, "response_type": "code",
            "code_challenge": desafio, "code_challenge_method": "S256",
            "token_access_type": "offline"})
        return {"site": url}

    def concluir_login(self, codigo: str) -> None:
        if not self._verificador:
            raise ErroArmazenamento("Toque em Conectar primeiro")
        r = self.http.post(self.TOKEN, data={
            "code": codigo.strip(), "grant_type": "authorization_code",
            "code_verifier": self._verificador, "client_id": self.app_key}, timeout=TIMEOUT)
        if r.status_code != 200:
            raise ErroArmazenamento("Código inválido ou vencido. Tente de novo.")
        self._guardar(r.json())
        self._verificador = None

    def _guardar(self, d):
        antigo = self.config.tokens(self.chave)
        self.config.guardar_tokens(self.chave, {
            "access_token": d["access_token"],
            "refresh_token": d.get("refresh_token") or antigo.get("refresh_token"),
            "expira": time.time() + int(d.get("expires_in", 14400)) - 120,
        })

    def _token(self):
        t = self.config.tokens(self.chave)
        if not t.get("refresh_token"):
            raise PrecisaLogin("Conecte o Dropbox nas Configurações")
        if t.get("access_token") and time.time() < t.get("expira", 0):
            return t["access_token"]
        r = self.http.post(self.TOKEN, data={
            "grant_type": "refresh_token", "refresh_token": t["refresh_token"],
            "client_id": self.app_key}, timeout=TIMEOUT)
        if r.status_code != 200:
            raise PrecisaLogin("O login do Dropbox venceu. Conecte de novo.")
        self._guardar(r.json())
        return self.config.tokens(self.chave)["access_token"]

    def _arg(self, caminho, **extra):
        return json.dumps({"path": "/" + self._completo(caminho), **extra})  # ASCII

    def enviar(self, caminho, conteudo):
        r = self.http.post(f"{self.CONTEUDO}/upload", data=conteudo, timeout=TIMEOUT, headers={
            "Authorization": f"Bearer {self._token()}",
            "Content-Type": "application/octet-stream",
            "Dropbox-API-Arg": self._arg(caminho, mode="overwrite", mute=True)})
        if r.status_code != 200:
            raise ErroArmazenamento(f"Dropbox: erro {r.status_code} ao enviar")

    def baixar(self, caminho):
        r = self.http.post(f"{self.CONTEUDO}/download", timeout=TIMEOUT, headers={
            "Authorization": f"Bearer {self._token()}",
            "Dropbox-API-Arg": self._arg(caminho)})
        if r.status_code == 409 and "not_found" in r.text:
            return None
        if r.status_code != 200:
            raise ErroArmazenamento(f"Dropbox: erro {r.status_code} ao baixar")
        return r.content


def criar(servico, config, pasta_remota, onedrive_id="", dropbox_key="", http=None):
    if servico == "onedrive":
        return OneDrive(config, pasta_remota, onedrive_id, http)
    if servico == "dropbox":
        return Dropbox(config, pasta_remota, dropbox_key, http)
    return Nenhum(config, pasta_remota, http)
