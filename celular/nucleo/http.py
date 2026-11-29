"""
HTTP simples com a biblioteca padrão do Python (urllib), no lugar do 'requests'.
O 'requests' puxa o charset_normalizer, que não compila para Android.
Mesma cara do requests: post/put/get -> resposta com status_code, content, text, json().
"""

import json
import ssl
import urllib.error
import urllib.request
from urllib.parse import urlencode, urlsplit

try:
    import certifi
    _CONTEXTO = ssl.create_default_context(cafile=certifi.where())
except Exception:  # sem certifi: usa os certificados do sistema
    _CONTEXTO = ssl.create_default_context()


class Resposta:
    def __init__(self, status, conteudo):
        self.status_code = status
        self.content = conteudo or b""

    @property
    def text(self):
        return self.content.decode("utf-8", "replace")

    def json(self):
        try:
            return json.loads(self.content.decode("utf-8"))
        except ValueError:
            return {}


class _SemAuthEmOutroSite(urllib.request.HTTPRedirectHandler):
    """Ao redirecionar para outro site (download do OneDrive), não manda o token junto."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        novo = super().redirect_request(req, fp, code, msg, headers, newurl)
        if novo is not None and urlsplit(newurl).netloc != urlsplit(req.full_url).netloc:
            for nome in list(novo.headers):
                if nome.lower() == "authorization":
                    del novo.headers[nome]
            novo.unredirected_hdrs.pop("Authorization", None)
        return novo


_ABRIDOR = urllib.request.build_opener(
    urllib.request.HTTPSHandler(context=_CONTEXTO), _SemAuthEmOutroSite())


class Sessao:
    def _pedir(self, metodo, url, data=None, headers=None, timeout=20):
        headers = dict(headers or {})
        if isinstance(data, dict):
            data = urlencode(data).encode("utf-8")
            headers.setdefault("Content-Type", "application/x-www-form-urlencoded")
        elif data is None and metodo in ("POST", "PUT"):
            data = b""
        req = urllib.request.Request(url, data=data, method=metodo, headers=headers)
        try:
            with _ABRIDOR.open(req, timeout=timeout) as r:
                return Resposta(r.status, r.read())
        except urllib.error.HTTPError as e:
            return Resposta(e.code, e.read())

    def post(self, url, **kw):
        return self._pedir("POST", url, **kw)

    def put(self, url, **kw):
        return self._pedir("PUT", url, **kw)

    def get(self, url, **kw):
        return self._pedir("GET", url, **kw)
