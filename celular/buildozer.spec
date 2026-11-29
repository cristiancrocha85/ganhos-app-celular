[app]
# Versão de TESTE. Para a oficial: title = Ganhos App / package.name = ganhosapp
# (e TESTE = False em nucleo/config.py). Nomes diferentes = dois apps no celular.
title = Ganhos App Teste
package.name = ganhosappteste
package.domain = com.ganhosapp

source.dir = .
source.include_exts = py,png,jpg,kv,json
source.exclude_dirs = bin,.buildozer,testes

version = 0.1.0
requirements = python3,kivy==2.3.1,requests,urllib3,certifi,idna,charset-normalizer

orientation = portrait
fullscreen = 0

android.permissions = INTERNET
android.api = 34
android.minapi = 24
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True

[buildozer]
log_level = 2
warn_on_root = 0
