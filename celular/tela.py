"""
Ganhos App - app do celular (versão de TESTE, tela simples)

Lança ganhos, transferências e saídas; manda para a pasta da nuvem
(OneDrive ou Dropbox) e mostra os saldos que o PC grava no resumo.json.
"""

import threading
import webbrowser
from datetime import date, datetime

from kivy.app import App
from kivy.clock import mainthread
from kivy.core.clipboard import Clipboard
from kivy.lang import Builder
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.label import Label
from kivy.uix.popup import Popup
from kivy.uix.screenmanager import Screen, ScreenManager
from kivy.uix.scrollview import ScrollView
from kivy.uix.spinner import Spinner
from kivy.uix.textinput import TextInput
from kivy.uix.togglebutton import ToggleButton
from kivy.utils import escape_markup

from nucleo import armazenamento as arm
from nucleo.config import (CATEGORIAS_SAIDA, Config, DROPBOX_APP_KEY, NOMES_SERVICO, NOME_APP,
                           ONEDRIVE_CLIENT_ID, PASTA_REMOTA, SERVICOS, TESTE)
from nucleo.fila import Fila, Resumo, criar_lancamento
from nucleo.valores import data_br, formatar

Builder.load_string("""
<Faixa@Label>:
    bold: True
    canvas.before:
        Color:
            rgba: 0.75, 0.12, 0.12, 1
        Rectangle:
            pos: self.pos
            size: self.size
""")

VERDE = (0.06, 0.48, 0.29, 1)
CINZA = (0.35, 0.40, 0.38, 1)


def texto(t="", tam=15, cor=(1, 1, 1, 1), altura=None, negrito=False):
    """Label que quebra linha e cresce conforme o texto."""
    lb = Label(text=t, font_size=sp(tam), color=cor, bold=negrito,
               size_hint_y=None, halign="left", valign="middle", markup=True)
    lb.bind(width=lambda w, v: setattr(w, "text_size", (v, None)))
    if altura:
        lb.height = dp(altura)
    else:
        lb.bind(texture_size=lambda w, v: setattr(w, "height", max(v[1] + dp(6), dp(24))))
    return lb


def botao(t, ao_tocar, cor=None, altura=48):
    b = Button(text=t, size_hint_y=None, height=dp(altura), font_size=sp(16))
    if cor:
        b.background_normal = ""
        b.background_color = cor
    b.bind(on_release=lambda *_: ao_tocar())
    return b


class CampoValor(TextInput):
    """Digita só números: 2 1 2 3 0 -> R$ 212,30."""

    def __init__(self, **kw):
        super().__init__(multiline=False, input_type="number", font_size=sp(28),
                         size_hint_y=None, height=dp(60), halign="center", **kw)
        self._dig = ""
        self.centavos = 0
        self._mostrar()

    def insert_text(self, substring, from_undo=False):
        novos = "".join(c for c in substring if c.isdigit())
        if novos:
            self._dig = (self._dig + novos).lstrip("0")[:11]
            self._mostrar()

    def do_backspace(self, from_undo=False, mode="bkspc"):
        self._dig = self._dig[:-1]
        self._mostrar()

    def limpar(self):
        self._dig = ""
        self._mostrar()

    def _mostrar(self):
        self.centavos = int(self._dig or 0)
        self.text = formatar(self.centavos)
        self.cursor = (len(self.text), 0)


def coluna_rolavel(tela):
    rolagem = ScrollView(do_scroll_x=False)
    col = BoxLayout(orientation="vertical", size_hint_y=None, padding=dp(14), spacing=dp(8))
    col.bind(minimum_height=col.setter("height"))
    rolagem.add_widget(col)
    tela.add_widget(rolagem)
    return col


# ---------------------------------------------------------------------------
class TelaPrincipal(Screen):
    def __init__(self, app, **kw):
        super().__init__(name="principal", **kw)
        self.app = app
        col = coluna_rolavel(self)
        if TESTE:
            col.add_widget(self._faixa())
        col.add_widget(texto(NOME_APP, 22, negrito=True))
        self.lb_status = texto("", 13, CINZA)
        col.add_widget(self.lb_status)
        self.lb_saldos = texto("", 16)
        col.add_widget(self.lb_saldos)

        self.lb_aviso = texto("", 15, (1, 0.8, 0.3, 1))
        col.add_widget(self.lb_aviso)

        self.formulario = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(8))
        self.formulario.bind(minimum_height=self.formulario.setter("height"))
        col.add_widget(self.formulario)
        f = self.formulario

        linha = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(6))
        self.botoes_tipo = {}
        for chave, nome in (("ganho", "Ganho"), ("transferencia", "Transferência"), ("saida", "Saída")):
            tb = ToggleButton(text=nome, group="tipo", allow_no_selection=False, font_size=sp(15))
            tb.bind(on_release=lambda b, c=chave: self.mudar_tipo(c))
            self.botoes_tipo[chave] = tb
            linha.add_widget(tb)
        f.add_widget(linha)

        self.lb_campo1 = texto("Origem", 13, CINZA)
        self.sp_campo1 = Spinner(size_hint_y=None, height=dp(46), font_size=sp(16))
        self.sp_campo1.bind(text=lambda *_: self.ao_mudar_campo1())
        self.lb_campo2 = texto("Conta", 13, CINZA)
        self.sp_campo2 = Spinner(size_hint_y=None, height=dp(46), font_size=sp(16))
        for w in (self.lb_campo1, self.sp_campo1, self.lb_campo2, self.sp_campo2):
            f.add_widget(w)

        f.add_widget(texto("Valor (só os números)", 13, CINZA))
        self.valor = CampoValor()
        f.add_widget(self.valor)

        f.add_widget(texto("Data", 13, CINZA))
        self.data = TextInput(text=data_br(date.today()), multiline=False,
                              size_hint_y=None, height=dp(44), font_size=sp(16))
        f.add_widget(self.data)

        f.add_widget(texto("Observação (opcional)", 13, CINZA))
        self.descricao = TextInput(multiline=False, size_hint_y=None, height=dp(44), font_size=sp(16))
        f.add_widget(self.descricao)

        self.bt_salvar = botao("Salvar lançamento", self.salvar, VERDE, 54)
        f.add_widget(self.bt_salvar)

        col.add_widget(botao("Atualizar", self.app.sincronizar))
        col.add_widget(botao("Configurações", lambda: setattr(self.manager, "current", "config")))
        self.lb_ultimos = texto("", 14)
        col.add_widget(self.lb_ultimos)

        self.botoes_tipo["ganho"].state = "down"
        self.mudar_tipo("ganho")

    def _faixa(self):
        from kivy.factory import Factory
        return Factory.Faixa(text="VERSÃO DE TESTE", size_hint_y=None, height=dp(28))

    # -- formulário --------------------------------------------------------
    def mudar_tipo(self, tipo):
        self.tipo = tipo
        self.sp_campo2.disabled = False
        if tipo == "ganho":
            self.lb_campo1.text, self.lb_campo2.text = "Origem", "Caiu na conta"
            self.sp_campo1.values = ["Uber", "99", "Particular", "Outro"]
            self.sp_campo1.text = "Uber"
            self.sp_campo2.values = ["Conta Uber", "Carteira 99", "Conta Pix"]
            self.sp_campo2.text = "Conta Uber"
            self.descricao.hint_text = "Ex.: corridas da manhã"
        elif tipo == "transferencia":
            self.lb_campo1.text, self.lb_campo2.text = "De", "Para"
            self.sp_campo1.values = ["Carteira 99", "Conta Pix"]
            self.sp_campo1.text = "Carteira 99"
            self.sp_campo2.values = ["Conta Uber"]
            self.sp_campo2.text = "Conta Uber"
            self.descricao.hint_text = ""
        else:
            self.lb_campo1.text, self.lb_campo2.text = "Conta", "Categoria"
            self.sp_campo1.values = ["Conta Uber", "Conta Pix"]
            self.sp_campo1.text = "Conta Uber"
            self.sp_campo2.values = list(CATEGORIAS_SAIDA)
            self.sp_campo2.text = CATEGORIAS_SAIDA[0]
            self.descricao.hint_text = "Ex.: posto da avenida"

    def ao_mudar_campo1(self):
        if getattr(self, "tipo", "") == "ganho":
            self.sp_campo2.text = {"Uber": "Conta Uber", "99": "Carteira 99"}.get(
                self.sp_campo1.text, "Conta Pix")

    def salvar(self):
        try:
            if self.tipo == "ganho":
                lanc = criar_lancamento("ganho", self.valor.centavos, self.data.text,
                                        self.descricao.text, origem=self.sp_campo1.text,
                                        conta=self.sp_campo2.text)
            elif self.tipo == "transferencia":
                lanc = criar_lancamento("transferencia", self.valor.centavos, self.data.text,
                                        self.descricao.text, de=self.sp_campo1.text,
                                        para=self.sp_campo2.text)
            else:
                lanc = criar_lancamento("saida", self.valor.centavos, self.data.text,
                                        self.descricao.text, conta=self.sp_campo1.text,
                                        categoria=self.sp_campo2.text)
        except ValueError as e:
            self.app.aviso(str(e))
            return
        self.app.fila.adicionar(lanc)
        self.valor.limpar()
        self.descricao.text = ""
        self.app.aviso(f"Guardado: {formatar(lanc['valor_centavos'])}. Enviando…")
        self.app.sincronizar()

    # -- mostrar dados -------------------------------------------------------
    def atualizar(self, status="", erro=""):
        app = self.app
        desligado = app.config_app.servico == "nenhum"
        self.formulario.disabled = desligado
        self.formulario.opacity = 0.35 if desligado else 1

        if desligado:
            self.lb_aviso.text = ("Sincronização desligada.\nEscolha OneDrive ou Dropbox "
                                  "nas Configurações para usar o app.")
            self.lb_saldos.text = ""
            self.lb_ultimos.text = ""
            self.lb_status.text = ""
            return

        self.lb_aviso.text = erro
        nome = NOMES_SERVICO[app.config_app.servico]
        linhas = [f"{nome} · {'conectado' if app.nuvem.conectado() else 'NÃO conectado'}"]
        na_fila = app.fila.quantidade()
        if na_fila:
            linhas.append(f"{na_fila} lançamento(s) esperando internet")
        r = app.resumo.ler()
        if r:
            if r.get("pendentes_aguardando"):
                linhas.append(f"{r['pendentes_aguardando']} aguardando o PC importar")
            try:
                quando = datetime.fromisoformat(r["gerado_em"]).strftime("%d/%m %H:%M")
                linhas.append(f"Saldos do PC de {quando}")
            except (KeyError, ValueError):
                pass
        if status:
            linhas.append(status)
        self.lb_status.text = "\n".join(linhas)

        if not r:
            self.lb_saldos.text = "Ainda sem resumo do PC.\nAbra o programa no PC uma vez."
            self.lb_ultimos.text = ""
            return
        meta = r.get("meta_centavos", 0)
        saldo = r.get("saldo_total_centavos", 0)
        pct = f" ({saldo * 100 // meta}%)" if meta else ""
        partes = [f"[b]Saldo do mês: {formatar(saldo)}[/b]",
                  f"Meta: {formatar(meta)}{pct}"]
        for conta, v in r.get("contas", {}).items():
            partes.append(f"{conta}: {formatar(v)}")
        if r.get("dinheiro_futuro_centavos"):
            partes.append(f"Dinheiro futuro: {formatar(r['dinheiro_futuro_centavos'])}")
        self.lb_saldos.text = "\n".join(partes)

        ult = r.get("ultimos", [])[:8]
        if ult:
            sinais = {"ganho": 1, "saida": -1}
            itens = []
            for u in ult:
                try:
                    d = date.fromisoformat(u["data"]).strftime("%d/%m")
                except (KeyError, ValueError):
                    d = "--/--"
                v = u.get("valor_centavos", 0) * sinais.get(u.get("tipo"), 1)
                com_sinal = u.get("tipo") == "ganho"
                desc = escape_markup(str(u.get("descricao", "")))
                itens.append(f"{d}  {desc}  {formatar(v, com_sinal)}")
            self.lb_ultimos.text = "[b]Últimos lançamentos[/b]\n" + "\n".join(itens)
        else:
            self.lb_ultimos.text = ""


# ---------------------------------------------------------------------------
class TelaConfig(Screen):
    def __init__(self, app, **kw):
        super().__init__(name="config", **kw)
        self.app = app
        self._cancelar_login = False
        col = coluna_rolavel(self)
        col.add_widget(texto("Configurações", 22, negrito=True))
        col.add_widget(texto("Sincronização", 13, CINZA))

        linha = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(6))
        self.botoes = {}
        for s in SERVICOS:
            tb = ToggleButton(text=NOMES_SERVICO[s], group="servico", allow_no_selection=False)
            tb.bind(on_release=lambda b, s=s: self.escolher(s))
            self.botoes[s] = tb
            linha.add_widget(tb)
        col.add_widget(linha)

        self.lb_estado = texto("", 15)
        col.add_widget(self.lb_estado)
        self.bt_conectar = botao("Conectar", self.conectar, VERDE)
        col.add_widget(self.bt_conectar)
        self.lb_instrucao = texto("", 15, (1, 0.85, 0.4, 1))
        col.add_widget(self.lb_instrucao)
        self.codigo_dropbox = TextInput(hint_text="Cole aqui o código do Dropbox", multiline=False,
                                        size_hint_y=None, height=dp(44))
        col.add_widget(self.codigo_dropbox)
        self.bt_confirmar = botao("Confirmar código", self.confirmar_dropbox)
        col.add_widget(self.bt_confirmar)
        self.bt_sair = botao("Sair da conta", self.sair_conta)
        col.add_widget(self.bt_sair)
        col.add_widget(texto(f"Pasta na nuvem: /{PASTA_REMOTA}", 13, CINZA))
        col.add_widget(botao("Voltar", self.voltar))

    def on_pre_enter(self, *_):
        self.atualizar()

    def voltar(self):
        self._cancelar_login = True
        self.manager.current = "principal"
        self.app.sincronizar()

    def atualizar(self, instrucao=None):
        s = self.app.config_app.servico
        for chave, tb in self.botoes.items():
            tb.state = "down" if chave == s else "normal"
        nuvem = self.app.nuvem
        e_dropbox = s == "dropbox"
        self.codigo_dropbox.opacity = self.bt_confirmar.opacity = 1 if e_dropbox else 0
        self.codigo_dropbox.disabled = self.bt_confirmar.disabled = not e_dropbox
        if s == "nenhum":
            self.lb_estado.text = "Sincronização desligada. O app não deixa lançar."
            self.bt_conectar.disabled = self.bt_sair.disabled = True
        else:
            con = nuvem.conectado()
            self.lb_estado.text = f"{NOMES_SERVICO[s]}: {'conectado' if con else 'não conectado'}"
            self.bt_conectar.disabled = False
            self.bt_conectar.text = "Conectar de novo" if con else "Conectar"
            self.bt_sair.disabled = not con
        if instrucao is not None:
            self.lb_instrucao.text = instrucao

    # -- troca de serviço ----------------------------------------------------
    def escolher(self, novo):
        atual = self.app.config_app.servico
        if novo == atual:
            self.atualizar()
            return
        n = self.app.fila.quantidade()
        if novo == "nenhum" and n:
            self._perguntar_fila(n)
            return
        self._trocar(novo)

    def _perguntar_fila(self, n):
        caixa = BoxLayout(orientation="vertical", spacing=dp(8), padding=dp(8))
        caixa.add_widget(texto(f"Você tem {n} lançamento(s) não enviado(s).", 16))
        popup = Popup(title="Desligar sincronização", content=caixa, size_hint=(0.9, None),
                      height=dp(330), auto_dismiss=False)

        def enviar():
            popup.dismiss()
            self.app.sincronizar(depois=lambda: self._trocar("nenhum")
                                 if not self.app.fila.quantidade() else
                                 self.app.aviso("Não consegui enviar. Tente de novo."))

        def descartar():
            popup.dismiss()
            self.app.fila.descartar_todos()
            self._trocar("nenhum")

        def cancelar():
            popup.dismiss()
            self.atualizar()

        caixa.add_widget(botao("Enviar agora", enviar, VERDE))
        caixa.add_widget(botao("Descartar", descartar, (0.7, 0.2, 0.2, 1)))
        caixa.add_widget(botao("Cancelar", cancelar))
        popup.open()

    def _trocar(self, novo):
        self._cancelar_login = True
        self.app.nuvem.sair()                    # sai da conta do serviço antigo
        self.app.config_app.servico = novo
        self.app.criar_nuvem()
        self.atualizar(instrucao="")
        self.app.tela_principal.atualizar()

    # -- login ---------------------------------------------------------------
    def conectar(self):
        nuvem = self.app.nuvem
        self._cancelar_login = False
        self.lb_instrucao.text = "Abrindo…"
        threading.Thread(target=self._login, args=(nuvem,), daemon=True).start()

    def _login(self, nuvem):
        try:
            info = nuvem.iniciar_login()
            if isinstance(nuvem, arm.OneDrive):
                self._mostrar_codigo(info)
                nuvem.aguardar_login(info, cancelado=lambda: self._cancelar_login)
                self._fim_login("Conectado ao OneDrive!")
            else:
                self._abrir(info["site"], "Autorize no site do Dropbox, copie o código "
                                          "e cole abaixo.")
        except arm.ErroArmazenamento as e:
            self._fim_login(str(e))
        except Exception as e:  # sem internet etc.
            self._fim_login(f"Erro: {e}")

    @mainthread
    def _mostrar_codigo(self, info):
        Clipboard.copy(info["codigo"])
        self.lb_instrucao.text = (f"Código: [b]{info['codigo']}[/b] (já copiado)\n"
                                  f"Abra {info['site']}, cole o código e entre na sua conta "
                                  "Microsoft. Depois volte para cá.")
        webbrowser.open(info["site"])

    @mainthread
    def _abrir(self, url, msg):
        self.lb_instrucao.text = msg
        webbrowser.open(url)

    @mainthread
    def _fim_login(self, msg):
        self.atualizar(instrucao=msg)
        self.app.sincronizar()

    def confirmar_dropbox(self):
        codigo = self.codigo_dropbox.text
        nuvem = self.app.nuvem

        def tarefa():
            try:
                nuvem.concluir_login(codigo)
                self._fim_login("Conectado ao Dropbox!")
            except Exception as e:
                self._fim_login(str(e))

        threading.Thread(target=tarefa, daemon=True).start()

    def sair_conta(self):
        self.app.nuvem.sair()
        self.atualizar(instrucao="Saiu da conta.")
        self.app.tela_principal.atualizar()


# ---------------------------------------------------------------------------
class GanhosApp(App):
    title = NOME_APP

    def build(self):
        try:
            return self._montar()
        except Exception:
            import traceback
            return tela_de_erro(traceback.format_exc(), self.user_data_dir)

    def _montar(self):
        try:
            import __main__
            __main__.log("montando telas")
        except Exception:
            pass
        self.config_app = Config(self.user_data_dir)
        self.fila = Fila(self.user_data_dir)
        self.resumo = Resumo(self.user_data_dir)
        self.criar_nuvem()
        self._sincronizando = False
        sm = ScreenManager()
        self.tela_principal = TelaPrincipal(self)
        sm.add_widget(self.tela_principal)
        sm.add_widget(TelaConfig(self))
        self.tela_principal.atualizar()
        self.sincronizar()
        return sm

    def criar_nuvem(self):
        self.nuvem = arm.criar(self.config_app.servico, self.config_app, PASTA_REMOTA,
                               ONEDRIVE_CLIENT_ID, DROPBOX_APP_KEY)

    def on_resume(self):
        self.sincronizar()

    def on_pause(self):
        return True

    def aviso(self, msg):
        self.tela_principal.atualizar(status=msg)

    def sincronizar(self, depois=None):
        if self._sincronizando or not self.nuvem.conectado():
            self.tela_principal.atualizar()
            if depois:
                depois()
            return
        self._sincronizando = True
        self.tela_principal.atualizar(status="Sincronizando…")
        threading.Thread(target=self._sync, args=(self.nuvem, depois), daemon=True).start()

    def _sync(self, nuvem, depois):
        erro, status = "", ""
        try:
            n = self.fila.enviar_todos(nuvem)
            self.resumo.atualizar(nuvem)
            status = f"{n} enviado(s) agora" if n else "Tudo em dia"
        except arm.ErroArmazenamento as e:
            erro = str(e)
        except Exception:
            erro = "Sem internet? Os lançamentos ficam guardados e vão depois."
        self._fim_sync(status, erro, depois)

    @mainthread
    def _fim_sync(self, status, erro, depois):
        self._sincronizando = False
        self.tela_principal.atualizar(status=status, erro=erro)
        if depois:
            depois()


def tela_de_erro(texto_erro, pasta=None):
    """Mostra o erro na tela (em vez de o app fechar) e grava em erro.txt."""
    try:
        import __main__
        __main__.log("ERRO AO MONTAR A TELA:\n" + texto_erro)
    except Exception:
        pass
    if pasta:
        try:
            from pathlib import Path
            Path(pasta, "erro.txt").write_text(texto_erro, encoding="utf-8")
        except OSError:
            pass
    rolagem = ScrollView()
    lb = Label(text="O app encontrou um erro. Tire um print e mande:\n\n" + texto_erro,
               font_size=sp(12), size_hint_y=None, halign="left", valign="top")
    lb.bind(width=lambda w, v: setattr(w, "text_size", (v - dp(16), None)))
    lb.bind(texture_size=lambda w, v: setattr(w, "height", v[1] + dp(40)))
    rolagem.add_widget(lb)
    return rolagem
