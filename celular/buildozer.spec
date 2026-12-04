[app]
# Este arquivo é o do app de TESTE. Para o oficial, o GitHub troca sozinho
# (veja .github/workflows/gerar-apk.yml): title, package.name, ícone e abertura.
title = Ganhos App Teste
package.name = ganhosappteste
package.domain = com.ganhosapp

source.dir = .
source.include_exts = py,png,jpg,kv,json,ttf
source.exclude_dirs = bin,.buildozer,testes

# A versão vem de nucleo/versao.py (o mesmo número que aparece no app)
version.regex = __version__ = ['"](.*)['"]
version.filename = %(source.dir)s/nucleo/versao.py

requirements = python3,kivy,certifi

icon.filename = %(source.dir)s/assets/icone_teste.png
presplash.filename = %(source.dir)s/assets/abertura_teste.png
android.presplash_color = #F4F6F3

orientation = portrait
fullscreen = 0

android.permissions = INTERNET
android.api = 34
android.minapi = 24
android.archs = arm64-v8a, armeabi-v7a
android.accept_sdk_license = True

# Versões travadas (as mais novas quebram o APK)
android.ndk = 25b
p4a.branch = v2024.01.21

[buildozer]
log_level = 2
warn_on_root = 0
