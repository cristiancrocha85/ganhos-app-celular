"""
Ganhos App - app do celular.

Lança ganhos, transferências e saídas; manda para a pasta da nuvem
(OneDrive ou Dropbox) e mostra os saldos que o PC grava no resumo.json,
somando na hora (em outra cor) o que o PC ainda não confirmou.
"""

import os
import threading
import webbrowser
from datetime import datetime

from kivy.app import App
from kivy.clock import Clock, mainthread
from kivy.core.text import LabelBase
from kivy.core.window import Window
from kivy.metrics import dp
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.screenmanager import NoTransition, ScreenManager

from nucleo import armazenamento as arm
from nucleo import atualizacao
from nucleo import saldo
from nucleo.config import (DROPBOX_APP_KEY, NOME_APP, NOMES_SERVICO, ONEDRIVE_CLIENT_ID, PASTA_REMOTA,
                           Config)
from nucleo.fila import Fila, Resumo, criar_correcao
from ui.componentes import Botao, TelaCarregando, caminho, rotulo
from ui.tema import Tema, pintar_barras_do_android
from ui.telas import Pergunta, TelaConfig, TelaHistorico, TelaInicio, TelaNovo

LabelBase.register(name="Inter",
                   fn_regular=caminho("fontes", "Inter-Regular.ttf"),
                   fn_bold=caminho("fontes", "Inter-SemiBold.ttf"))


def log(msg):
    try:
        import __main__
        __main__.log(msg)
    except Exception:
        pass


class GanhosApp(App):
    title = NOME_APP

    def build(self):
        try:
            self.config_app = Config(self.user_data_dir)
            self.tema = Tema(self.config_app.tema)
            Window.clearcolor = self.tema["fundo"]
            self.raiz = FloatLayout()
            self.carregando = TelaCarregando(self.tema)
            self.raiz.add_widget(self.carregando)
            # monta as telas depois que o logo já apareceu
            Clock.schedule_once(self._montar_depois, 0.15)
            return self.raiz
        except Exception:
            import traceback
            return tela_de_erro(traceback.format_exc(), self.user_data_dir)

    def _montar_depois(self, _dt):
        try:
            self._montar()
        except Exception:
            import traceback
            self.raiz.clear_widgets()
            self.raiz.add_widget(tela_de_erro(traceback.format_exc(), self.user_data_dir))

    def _montar(self):
        log("montando telas")
        self.fila = Fila(self.user_data_dir)
        self.resumo = Resumo(self.user_data_dir)
        self.criar_nuvem()
        self._sincronizando = False
        self._enviando = False
        self._trava_envio = threading.Lock()     # um envio por vez (puxar a tela e salvar ao mesmo tempo)
        self._sujas = set()                      # telas para remontar quando forem abertas
        self.ultimo_erro = ""
        self.ultima_sinc = self.config_app.dados.get("ultima_sinc")
        self.visao = saldo.montar(None, [], [])
        Window.softinput_mode = "below_target"
        Window.bind(on_keyboard=self._tecla)
        self._montar_telas("inicio")
        # Sem atualização automática: o resumo do PC só é buscado quando você puxa a tela para baixo.
        # O que estiver na fila (lançamentos feitos sem internet) é enviado por trás, sem recarregar.
        Clock.schedule_once(lambda dt: self.enviar_em_segundo_plano(), 1.5)
        self._procurando_atualizacao = False
        self.status_atualizacao = ""
        if self.config_app.atualizacao_auto:
            Clock.schedule_once(lambda dt: self.verificar_atualizacao(manual=False), 4)

    def _montar_telas(self, abrir):
        self.tema = Tema(self.config_app.tema)
        Window.clearcolor = self.tema["fundo"]
        pintar_barras_do_android(self.tema)
        if getattr(self, "carregando", None) is not None:
            self.carregando.parar()
            self.carregando = None
        self.raiz.clear_widgets()
        self.telas = ScreenManager(transition=NoTransition())
        self.t_inicio = TelaInicio(self)
        self.t_novo = TelaNovo(self)
        self.t_hist = TelaHistorico(self)
        self.t_config = TelaConfig(self)
        for t in (self.t_inicio, self.t_novo, self.t_hist, self.t_config):
            self.telas.add_widget(t)
        self.raiz.add_widget(self.telas)
        self.atualizar_telas()
        self.telas.current = abrir

    # -- navegação -------------------------------------------------------------
    def ir(self, nome):
        if nome in self._sujas:                  # remonta só quando a tela for aberta
            self._sujas.discard(nome)
            tela = {"inicio": self.t_inicio, "historico": self.t_hist}.get(nome)
            if tela is not None:
                tela.atualizar()
        if nome == "novo":
            self.t_novo.preparar()
        if nome == "config":
            self.t_config.atualizar()
        self.telas.current = nome

    def _tecla(self, _janela, tecla, *_):
        if tecla == 27:                       # botão voltar do Android
            if self.telas.current != "inicio":
                self.ir("inicio")
                return True
        return False

    def mudar_tema(self, tema):
        if tema == self.config_app.tema:
            return
        self.config_app.tema = tema
        Clock.schedule_once(lambda dt: self._montar_telas("config"), 0)
        Clock.schedule_once(lambda dt: self.t_config.atualizar(), 0.05)

    # -- avisos ------------------------------------------------------------------
    def avisar(self, titulo, texto):
        Pergunta(self.tema, titulo, texto, [("OK", None, "normal")]).open()

    def perguntar(self, titulo, texto, botoes):
        Pergunta(self.tema, titulo, texto, botoes).open()

    def mensagem(self, texto, segundos=2.5):
        t = self.tema
        b = Botao(texto, cor_fundo=t["texto"], cor_texto=t["fundo"], tam_texto=13, altura=44, raio=22,
                  size_hint=(None, None), width=min(Window.width - dp(40), dp(340)),
                  pos_hint={"center_x": 0.5, "y": 0.11})
        self.raiz.add_widget(b)
        Clock.schedule_once(lambda dt: self.raiz.remove_widget(b), segundos)

    def aviso_conexao(self):
        s = self.config_app.servico
        if s == "nenhum":
            return ("Sincronização desligada. Escolha OneDrive ou Dropbox nas Configurações para usar "
                    "o app.")
        if not self.nuvem.conectado():
            return (f"Conecte o {NOMES_SERVICO[s]} nas Configurações para enviar os lançamentos e ver os "
                    "saldos do PC.")
        return ""

    # -- dados ---------------------------------------------------------------------
    def criar_nuvem(self):
        self.nuvem = arm.criar(self.config_app.servico, self.config_app, PASTA_REMOTA,
                               ONEDRIVE_CLIENT_ID, DROPBOX_APP_KEY)

    def atualizar_telas(self, so_a_visivel=False):
        """Recalcula os números e remonta as telas. so_a_visivel=True remonta só a que está na
        frente (as outras são remontadas quando abertas): deixa o salvar bem mais rápido."""
        resumo = self.resumo.ler()
        self.fila.enviados.limpar_confirmados(resumo)
        self.visao = saldo.montar(resumo, self.fila.itens(), self.fila.enviados.itens())
        atual = self.telas.current if getattr(self, "telas", None) is not None else "inicio"
        for nome, tela in (("inicio", self.t_inicio), ("historico", self.t_hist)):
            if so_a_visivel and nome != atual:
                self._sujas.add(nome)
                continue
            self._sujas.discard(nome)
            try:
                tela.atualizar()
            except Exception:
                import traceback
                log("ERRO AO ATUALIZAR TELA:\n" + traceback.format_exc())
                raise
        if self.telas.current == "config":
            self.t_config.atualizar()

    def corrigir(self, item, excluir, valor_certo=0):
        if item.get("origem_item") == "fila" and item.get("id"):
            # ainda nem saiu do celular: muda direto
            if excluir:
                self.fila.remover(item["id"])
            else:
                if valor_certo <= 0:
                    raise ValueError("Digite o valor certo")
                self.fila.alterar_valor(item["id"], valor_certo)
            self.mensagem("Lançamento excluído" if excluir else "Valor corrigido")
        else:
            self.fila.adicionar(criar_correcao(item, excluir, valor_certo))
            self.mensagem("Correção enviada para o PC")
        self.atualizar_telas(so_a_visivel=True)
        self.enviar_em_segundo_plano()

    # -- sincronização -------------------------------------------------------------
    def _paineis(self):
        return (self.t_inicio.painel, self.t_hist.painel)

    def sincronizar(self, manual=False, depois=None):
        if self._sincronizando:
            return
        if not self.nuvem.conectado():
            for p in self._paineis():
                p.terminar()
            self.atualizar_telas()
            if manual:
                aviso = self.aviso_conexao()
                if aviso:
                    self.mensagem(aviso, 4)
            if depois:
                depois()
            return
        self._sincronizando = True
        for p in self._paineis():
            p.comecar()
        threading.Thread(target=self._sync, args=(self.nuvem, depois), daemon=True).start()

    def enviar_em_segundo_plano(self):
        """Manda para a nuvem o que está na fila, sem girar nada e sem recarregar a tela.
        O resumo do PC continua sendo buscado só quando você puxa a tela para baixo."""
        if self._enviando or self._sincronizando or not self.nuvem.conectado() or not self.fila.arquivos():
            return
        self._enviando = True
        nuvem = self.nuvem

        def tarefa():
            try:
                with self._trava_envio:
                    self.fila.enviar_todos(nuvem)
            except Exception as e:      # sem internet: fica na fila e vai na próxima vez
                log(f"envio em segundo plano não deu: {e!r}")
            finally:
                self._enviando = False

        threading.Thread(target=tarefa, daemon=True).start()

    def _sync(self, nuvem, depois):
        erro = ""
        try:
            with self._trava_envio:
                self.fila.enviar_todos(nuvem)
            self.resumo.atualizar(nuvem)
        except arm.ErroArmazenamento as e:
            erro = str(e)
        except Exception as e:
            log(f"erro na sincronização: {e!r}")
            erro = "Sem internet? Os lançamentos ficam guardados no celular e vão depois."
        self._fim_sync(erro, depois)

    @mainthread
    def _fim_sync(self, erro, depois):
        self._sincronizando = False
        self.ultimo_erro = erro
        if not erro:
            self.ultima_sinc = datetime.now().isoformat(timespec="seconds")
            self.config_app.dados["ultima_sinc"] = self.ultima_sinc
            try:
                self.config_app.salvar()
            except OSError:
                pass
        for p in self._paineis():
            p.terminar()
        self.atualizar_telas()
        if depois:
            depois()

    # -- atualização do app (GitHub) -----------------------------------------------
    def verificar_atualizacao(self, manual=True):
        """Procura versão nova no GitHub. manual=False: só fala se houver novidade."""
        if self._procurando_atualizacao:
            return
        self._procurando_atualizacao = True
        if manual:
            self.status_atualizacao = "Procurando…"
            self._recarregar_config()

        def tarefa():
            try:
                info, erro = atualizacao.buscar_ultima(), ""
            except atualizacao.ErroAtualizacao as e:
                info, erro = None, str(e)
            except Exception as e:  # nunca derruba o app
                log(f"erro ao procurar atualização: {e!r}")
                info, erro = None, "Não consegui procurar agora."
            self._fim_atualizacao(info, erro, manual)

        threading.Thread(target=tarefa, daemon=True).start()

    @mainthread
    def _fim_atualizacao(self, info, erro, manual):
        self._procurando_atualizacao = False
        if erro:
            self.status_atualizacao = erro
            if manual:
                self._recarregar_config()
            return
        if atualizacao.e_mais_nova(info["versao"]):
            self.status_atualizacao = f"Versão {info['versao']} disponível."
            self._recarregar_config()
            notas = info["notas"][:700] + ("…" if len(info["notas"]) > 700 else "")
            self.perguntar(
                f"Versão {info['versao']} disponível",
                f"Você tem a {atualizacao.__version__}.\n\n{notas}".strip(),
                [("Atualizar", lambda: self._baixar(info), "principal"),
                 ("Agora não", None, "normal")])
        else:
            self.status_atualizacao = f"Você já está na versão mais nova ({atualizacao.__version__})."
            if manual:
                self._recarregar_config()
                self.mensagem(self.status_atualizacao, 3)

    def _baixar(self, info):
        webbrowser.open(info["url_apk"])
        self.avisar("Baixando a atualização",
                    "O download abriu no navegador. Quando terminar, toque no arquivo baixado "
                    "(ou na notificação) e depois em \"Instalar\". Seus lançamentos e o login "
                    "continuam. Se pedir, permita instalar apps desta fonte.")

    def _recarregar_config(self):
        if getattr(self, "telas", None) is not None and self.telas.current == "config":
            self.t_config.atualizar()

    # -- ciclo de vida do Android ----------------------------------------------------
    def on_pause(self):
        return True

    def on_resume(self):
        # não recarrega sozinho; só manda o que ficou na fila
        Clock.schedule_once(lambda dt: self.enviar_em_segundo_plano(), 0.5)


def tela_de_erro(texto_erro, pasta=None):
    """Mostra o erro na tela (em vez de o app fechar) e grava em erro.txt."""
    log("ERRO AO MONTAR A TELA:\n" + texto_erro)
    if pasta:
        try:
            with open(os.path.join(pasta, "erro.txt"), "w", encoding="utf-8") as f:
                f.write(texto_erro)
        except OSError:
            pass
    from kivy.uix.scrollview import ScrollView
    rolagem = ScrollView()
    lb = rotulo("O app encontrou um erro. Tire um print e mande:\n\n" + texto_erro, 12, (1, 1, 1, 1))
    rolagem.add_widget(lb)
    return rolagem
