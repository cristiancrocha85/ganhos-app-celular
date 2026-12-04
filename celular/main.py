"""Ganhos App - celular.

No app de TESTE, grava um registro de tudo o que acontece ao abrir em
    Download/ganhos_app_log.txt   (no armazenamento do celular)
para descobrir por que o app fecha. Pega até erros que derrubam o app
antes de qualquer tela aparecer.
"""

import datetime
import faulthandler
import os
import sys
import traceback

_LOG = None
try:
    from nucleo.config import TESTE as _TESTE
except Exception:
    _TESTE = True
if _TESTE:                       # só o app de teste grava o registro na pasta Download
    for _pasta in ("/storage/emulated/0/Download", "/sdcard/Download"):
        try:
            _LOG = open(os.path.join(_pasta, "ganhos_app_log.txt"), "w", encoding="utf-8", buffering=1)
            break
        except OSError:
            continue


def log(msg):
    if _LOG:
        _LOG.write(f"{datetime.datetime.now():%H:%M:%S} {msg}\n")
        _LOG.flush()


if _LOG:
    faulthandler.enable(_LOG)          # erros "graves" (o app some sem aviso) também vão para o arquivo
log(f"inicio - Python {sys.version.split()[0]}")


def _erro_nao_tratado(tipo, valor, tb):
    log("ERRO NAO TRATADO:\n" + "".join(traceback.format_exception(tipo, valor, tb)))


sys.excepthook = _erro_nao_tratado

try:
    log("importando kivy")
    import kivy  # noqa: F401
    log(f"kivy {kivy.__version__} ok")

    from kivy.base import ExceptionHandler, ExceptionManager

    class _Registrar(ExceptionHandler):
        def handle_exception(self, inst):
            log("ERRO DENTRO DO APP:\n" + traceback.format_exc())
            return ExceptionManager.RAISE

    ExceptionManager.add_handler(_Registrar())

    log("importando tela")
    from tela import GanhosApp
    log("tela ok - abrindo")
    GanhosApp().run()
    log("app fechado normalmente")
except BaseException:
    log("ERRO:\n" + traceback.format_exc())
    raise
