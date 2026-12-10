"""As telas do app: Início, Novo lançamento, Histórico e Configurações."""

import threading
import webbrowser
from datetime import date, datetime, timedelta

from kivy.clock import Clock, mainthread
from kivy.core.clipboard import Clipboard
from kivy.metrics import dp, sp
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image
from kivy.uix.modalview import ModalView
from kivy.uix.screenmanager import Screen
from kivy.uix.scrollview import ScrollView
from kivy.uix.widget import Widget
from kivy.utils import escape_markup

from nucleo import armazenamento as arm
from nucleo.config import (CATEGORIAS_SAIDA, categorias_do_resumo, CONTA_DA_ORIGEM, CONTAS, NOMES_SERVICO, NOMES_TEMA,
                           ORIGENS, PASTA_REMOTA, SERVICOS, TEMAS, TESTE, TRANSF_DE, TRANSF_PARA)
from nucleo.fila import criar_correcao, criar_lancamento
from nucleo.valores import data_br, formatar
from nucleo.versao import NOVIDADES, __version__

from .componentes import (Botao, BotaoIcone, Caixa, Campo, GrupoChips, Icone, PainelAtualizavel,
                          Segmentado, Teclado, caminho, fundo, rotulo, rotulo_linha)

MESES = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]


def esc(t):
    return escape_markup(str(t or ""))


def quando_texto(iso):
    """'agora', 'há 5 min', 'há 2 h', 'ontem 18:40'..."""
    if not iso:
        return "nunca"
    try:
        q = datetime.fromisoformat(iso)
    except ValueError:
        return iso
    seg = (datetime.now() - q).total_seconds()
    if seg < 60:
        return "agora"
    if seg < 3600:
        return f"há {int(seg // 60)} min"
    if seg < 6 * 3600:
        return f"há {int(seg // 3600)} h"
    if q.date() == date.today():
        return f"hoje {q:%H:%M}"
    if q.date() == date.today() - timedelta(days=1):
        return f"ontem {q:%H:%M}"
    return f"{q:%d/%m %H:%M}"


def titulo_dia(iso):
    try:
        d = date.fromisoformat(iso)
    except (TypeError, ValueError):
        return "SEM DATA"
    if d == date.today():
        return f"HOJE · {d:%d/%m}"
    if d == date.today() - timedelta(days=1):
        return f"ONTEM · {d:%d/%m}"
    return f"{d:%d/%m}".upper()


def estilo_item(item, t):
    """(ícone, cor do ícone, fundo do ícone, cor do valor, valor com sinal)."""
    tipo = item.get("tipo")
    v = item.get("valor_centavos", 0)
    if tipo == "ganho":
        return "seta_cima", t["verde_txt"], t["verde_claro"], t["verde_txt"], "+ " + formatar(v)
    if tipo == "saida":
        return "seta_baixo", t["laranja"], t["laranja_claro"], t["laranja"], "− " + formatar(v)
    if tipo == "transferencia":
        return "transferir", t["azul"], t["azul_claro"], t["azul"], formatar(v)
    # correção
    if item.get("acao") == "excluir":
        return "lixeira", t["pendente"], t["pendente_claro"], t["pendente"], "excluir"
    return "editar", t["pendente"], t["pendente_claro"], t["pendente"], "→ " + formatar(v)


def subtitulo_item(item):
    if item.get("erro"):
        return "o PC recusou — veja no PC (pendentes/erros)"
    if item.get("pendente"):
        return "no celular · esperando internet" if item.get("origem_item") == "fila" else "aguardando o PC"
    tipo = item.get("tipo")
    if tipo == "transferencia":
        return "transferência"
    return item.get("conta") or ""


def linha_lancamento(item, t, ao_editar=None, data_curta=False):
    linha = BoxLayout(size_hint_y=None, height=dp(58), spacing=dp(12), padding=(0, dp(8)))
    icone, cor_ic, fundo_ic, cor_valor, valor = estilo_item(item, t)
    if item.get("pendente") and item.get("tipo") != "correcao":
        cor_valor = t["pendente"]
    if item.get("erro"):
        cor_valor = t["erro"]
    caixa_ic = BoxLayout(size_hint=(None, None), size=(dp(36), dp(36)), padding=dp(9),
                         pos_hint={"center_y": 0.5})
    fundo(caixa_ic, fundo_ic, dp(10))
    caixa_ic.add_widget(Icone(icone, cor_ic, 18))
    linha.add_widget(caixa_ic)

    textos = BoxLayout(orientation="vertical", spacing=dp(2))
    textos.add_widget(rotulo_linha(esc(item.get("descricao")) or "—", 14, t["texto"], negrito=True))
    sub = subtitulo_item(item)
    if data_curta and item.get("data"):
        try:
            sub = f"{date.fromisoformat(item['data']):%d/%m}" + (f" · {sub}" if sub else "")
        except ValueError:
            pass
    cor_sub = t["erro"] if item.get("erro") else (t["pendente"] if item.get("pendente") else t["fraco"])
    textos.add_widget(rotulo_linha(esc(sub), 12, cor_sub))
    linha.add_widget(textos)

    lv = rotulo_linha(valor, 14, cor_valor, negrito=True, alinhar="right", size_hint_x=None)
    lv.bind(texture_size=lambda w, v: setattr(w, "width", min(v[0] + dp(2), dp(130))))
    lv.texture_update()
    linha.add_widget(lv)
    if ao_editar is not None:
        linha.add_widget(BotaoIcone("editar", t["fraco"], ao_tocar=lambda: ao_editar(item), area=36,
                                    pos_hint={"center_y": 0.5}))
    return linha


def barra_teste(t, texto):
    faixa = BoxLayout(size_hint_y=None, height=dp(26))
    fundo(faixa, t["teste"], 0)
    faixa.add_widget(rotulo_linha(texto, 11, (1, 1, 1, 1), negrito=True, alinhar="center"))
    return faixa


def navegacao(app, atual):
    t = app.tema
    nav = BoxLayout(size_hint_y=None, height=dp(68), padding=(dp(24), dp(6)))
    fundo(nav, t["nav"], 0)

    def item(nome, icone, destino):
        cor = t["verde_txt"] if atual == destino else t["fraco"]
        caixa = BoxLayout(orientation="vertical", size_hint_x=None, width=dp(72))
        b = BotaoIcone(icone, cor, ao_tocar=lambda: app.ir(destino), area=34, tam=24,
                       pos_hint={"center_x": 0.5})
        caixa.add_widget(b)
        caixa.add_widget(rotulo_linha(nome, 11, cor, negrito=True, alinhar="center"))
        return caixa

    nav.add_widget(item("Início", "inicio", "inicio"))
    nav.add_widget(Widget())
    mais = Botao(icone="mais", cor_fundo=t["verde"], cor_texto=(1, 1, 1, 1), raio=18, altura=56,
                 tam_icone=28, size_hint_x=None, width=dp(56), padding=0,
                 ao_tocar=lambda: app.ir("novo"))
    nav.add_widget(mais)
    nav.add_widget(Widget())
    nav.add_widget(item("Histórico", "historico", "historico"))
    return nav


class Pergunta(ModalView):
    """Caixa com uma pergunta e botões."""

    def __init__(self, tema, titulo, texto, botoes, **kw):
        super().__init__(size_hint=(0.9, None), auto_dismiss=False, background_color=(0, 0, 0, 0),
                         overlay_color=(0, 0, 0, 0.55), **kw)
        caixa = Caixa(tema["card"], 18, padding=dp(18), spacing=dp(10))
        caixa.add_widget(rotulo(titulo, 17, tema["texto"], negrito=True))
        if texto:
            caixa.add_widget(rotulo(texto, 14, tema["fraco"]))
        for (rot, acao, estilo) in botoes:
            cores = {"principal": (tema["verde"], (1, 1, 1, 1)),
                     "perigo": (tema["erro_claro"], tema["erro"]),
                     "normal": (tema["card2"], tema["texto"])}[estilo]

            def tocar(a=acao):
                self.dismiss()
                if a:
                    a()
            caixa.add_widget(Botao(rot, ao_tocar=tocar, cor_fundo=cores[0], cor_texto=cores[1]))
        caixa.bind(height=lambda w, h: setattr(self, "height", h))
        self.add_widget(caixa)


# ---------------------------------------------------------------------------
# Barra da meta dividida por conta (no cartão verde): tons de branco e o Pix em laranja
COR_PIX = (0.984, 0.749, 0.141, 1)          # #FBBF24
COR_PIX_HEX = "fbbf24"
CORES_CONTA = {"Conta Uber": (1, 1, 1, 1), "Carteira 99": (1, 1, 1, 0.72),
               "Dinheiro em mãos": (1, 1, 1, 0.5), "Conta Pix": COR_PIX}


def barra_por_conta(v, t):
    barra = BoxLayout(size_hint_y=None, height=dp(8))
    fundo(barra, (1, 1, 1, 0.28), dp(4))
    meta = v["meta"] or 1
    partes = [(nome, valor) for nome, valor, _p in v["contas"] if valor > 0]
    soma = sum(valor for _n, valor in partes)
    livre = v.get("livre", v["saldo_total"])                   # sem o separado para pendências
    cheio = max(min(livre, meta), 0) / meta                    # fração da barra preenchida
    usado = 0.0
    if soma and cheio > 0:
        # Uber, 99, Dinheiro e por último o Pix a transferir
        partes.sort(key=lambda p: 1 if p[0] == "Conta Pix" else 0)
        for nome, valor in partes:
            f = cheio * valor / soma
            if f <= 0:
                continue
            w = Widget(size_hint_x=f)
            fundo(w, CORES_CONTA.get(nome, t["barra_meta"]), dp(4))
            barra.add_widget(w)
            usado += f
    elif cheio > 0:
        w = Widget(size_hint_x=cheio)
        fundo(w, t["barra_meta"], dp(4))
        barra.add_widget(w)
        usado = cheio
    barra.add_widget(Widget(size_hint_x=max(1 - usado, 0.0001)))
    return barra


class TelaInicio(Screen):
    def __init__(self, app, **kw):
        super().__init__(name="inicio", **kw)
        self.app = app
        t = app.tema
        raiz = BoxLayout(orientation="vertical")
        if TESTE:
            raiz.add_widget(barra_teste(t, f"VERSÃO DE TESTE · v{__version__}"))
        self.painel = PainelAtualizavel(t, ao_atualizar=lambda: app.sincronizar(manual=True))
        raiz.add_widget(self.painel)
        raiz.add_widget(navegacao(app, "inicio"))
        self.add_widget(raiz)

    def atualizar(self):
        app, t = self.app, self.app.tema
        v = app.visao
        c = self.painel.conteudo
        c.clear_widgets()

        # cabeçalho
        topo = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(10))
        topo.add_widget(Image(source=caminho("logo.png"), size_hint=(None, None), size=(dp(32), dp(32)),
                              pos_hint={"center_y": 0.5}, fit_mode="contain"))
        topo.add_widget(rotulo_linha("Ganhos App", 18, t["texto"], negrito=True))
        servico = app.config_app.servico
        if servico != "nenhum":
            ok = app.nuvem.conectado() and not app.ultimo_erro
            texto = quando_texto(app.ultima_sinc) if ok else "sem conexão"
            chip = Botao(texto, icone="nuvem_ok" if ok else "nuvem_off", tam_icone=16, tam_texto=12,
                         cor_fundo=t["card"], cor_texto=t["verde_txt"] if ok else t["pendente"],
                         raio=16, altura=32, size_hint_x=None, width=dp(110), padding=(dp(6), 0),
                         spacing=dp(4), pos_hint={"center_y": 0.5},
                         ao_tocar=lambda: app.sincronizar(manual=True))
            chip.rotulo.bind(texture_size=lambda w, v, ch=chip: setattr(ch, "width", v[0] + dp(42)))
            topo.add_widget(chip)
        topo.add_widget(BotaoIcone("config", t["fraco"], ao_tocar=lambda: app.ir("config"), area=40,
                                   pos_hint={"center_y": 0.5}))
        c.add_widget(topo)

        aviso = app.aviso_conexao()
        if aviso:
            caixa = Caixa(t["pendente_claro"], 14, padding=dp(14), spacing=dp(10))
            caixa.add_widget(rotulo(aviso, 14, t["pendente"]))
            caixa.add_widget(Botao("Abrir Configurações", ao_tocar=lambda: app.ir("config"),
                                   cor_fundo=t["card"], cor_texto=t["texto"], altura=42))
            c.add_widget(caixa)
        if app.ultimo_erro and servico != "nenhum":
            c.add_widget(rotulo(app.ultimo_erro, 12, t["erro"]))

        if servico == "nenhum":
            return

        # cartão do saldo
        card = Caixa(t["verde"], 22, padding=dp(20), spacing=dp(6))
        branco = (1, 1, 1, 1)
        card.add_widget(rotulo(f"Saldo total{(' · ' + esc(v['ciclo'])) if v['ciclo'] else ''}", 13,
                               (1, 1, 1, 0.9)))
        if not v["tem_resumo"] and not v["n_pendentes"]:
            card.add_widget(rotulo("Sem dados do PC ainda", 22, branco, negrito=True))
            card.add_widget(rotulo("Abra o programa no PC com a sincronização ligada e puxe esta "
                                   "tela para baixo.", 13, (1, 1, 1, 0.9)))
        else:
            cor_saldo = t["pendente_no_verde"] if v["n_pendentes"] else branco
            card.add_widget(rotulo(formatar(v["saldo_total"]), 34, cor_saldo, negrito=True))
            if v["n_pendentes"]:
                card.add_widget(rotulo(f"inclui {v['n_pendentes']} lançamento(s) ainda não confirmado(s) "
                                       "pelo PC", 12, t["pendente_no_verde"]))
            if v["meta"]:
                linha = BoxLayout(size_hint_y=None, height=dp(22))
                linha.add_widget(rotulo_linha(f"Meta do mês: {formatar(v['meta'])}", 12, branco))
                linha.add_widget(rotulo_linha(f"{v['porcentagem']}%", 12, branco, negrito=True,
                                              alinhar="right", size_hint_x=None, width=dp(50)))
                card.add_widget(linha)
                if v.get("em_aberto"):
                    separado = min(v["em_aberto"], max(v["saldo_total"], 0))
                    falta_pend = v["em_aberto"] - separado
                    txt = f"→ {formatar(separado)} separados para o pendente"
                    if falta_pend:
                        txt += f" (faltam {formatar(falta_pend)})"
                    card.add_widget(rotulo(txt, 12, (1, 1, 1, 0.85)))
                    card.add_widget(rotulo(f"→ {formatar(max(v['livre'], 0))} livres para a meta", 13, branco,
                                           negrito=True))
                card.add_widget(barra_por_conta(v, t))
                pix = next((valor for nome, valor, _p in v["contas"] if nome == "Conta Pix"), 0)
                if pix > 0:
                    card.add_widget(rotulo(f"[color={COR_PIX_HEX}]●[/color] Pix a transferir: "
                                           f"{formatar(pix)}", 12, branco))
                if v.get("atrasado") or (v.get("vencido") and v["faltam"]):
                    dias = v.get("dias_atraso", 0)
                    quando = "hoje" if dias == 0 else f"há {dias} {'dia' if dias == 1 else 'dias'}"
                    falta = (f"Faltam {formatar(v['faltam'])}" if v["faltam"] else "Meta batida, já dá para pagar!")
                    caixa_atraso = Caixa(t["pendente_claro"], 12, padding=(dp(10), dp(8)), spacing=dp(2))
                    titulo = (f"⚠ Pagamento em atraso {quando}" if v.get("atrasado")
                              else f"⚠ O pagamento venceu {quando}")
                    caixa_atraso.add_widget(rotulo(titulo, 13, t["pendente"], negrito=True))
                    caixa_atraso.add_widget(rotulo(falta, 12, t["pendente"]))
                    if not v.get("atrasado"):
                        caixa_atraso.add_widget(rotulo("Abra o programa no PC para dizer o que aconteceu "
                                                       "(atrasar, pagar uma parte…).", 11, t["pendente"]))
                    card.add_widget(caixa_atraso)
                elif v.get("vencido"):
                    caixa_fim = Caixa(t["pendente_claro"], 12, padding=(dp(10), dp(8)), spacing=dp(2))
                    caixa_fim.add_widget(rotulo("✓ Ciclo terminou com a meta batida", 13, t["pendente"],
                                                negrito=True))
                    caixa_fim.add_widget(rotulo("Abra o programa no PC para fechar o ciclo e começar o próximo.",
                                                11, t["pendente"]))
                    card.add_widget(caixa_fim)
                else:
                    pag = ""
                    if v.get("pagamento"):
                        try:
                            pag = f" · pagamento dia {date.fromisoformat(v['pagamento']):%d/%m}"
                        except ValueError:
                            pass
                    falta = f"Faltam {formatar(v['faltam'])}" if v["faltam"] else "Meta batida!"
                    card.add_widget(rotulo(falta + pag, 12, (1, 1, 1, 0.9)))
                for pend in v.get("pendencias", []):
                    caixa_pend = Caixa(t["pendente_claro"], 12, padding=(dp(10), dp(8)), spacing=dp(2))
                    caixa_pend.add_widget(rotulo(f"⚠ Pendente — {pend.get('descricao', '')}: "
                                                 f"{formatar(pend.get('falta_centavos', 0))}", 13,
                                                 t["pendente"], negrito=True))
                    caixa_pend.add_widget(rotulo("Sem data. Quando pagar, marque no PC "
                                                 "(\"Paguei o pendente\").", 11, t["pendente"]))
                    card.add_widget(caixa_pend)
                if v.get("faltou_anterior"):
                    card.add_widget(rotulo(f"Meta inclui {formatar(v['faltou_anterior'])} do ciclo anterior",
                                           11, (1, 1, 1, 0.8)))
        c.add_widget(card)

        # contas
        if v["contas"]:
            c.add_widget(rotulo("Contas", 13, t["fraco"], negrito=True))
            grade = GridLayout(cols=2, spacing=dp(10), size_hint_y=None)
            grade.bind(minimum_height=grade.setter("height"))
            for nome, valor, pend in v["contas"]:
                cx = Caixa(t["card"], 16, padding=dp(14), spacing=dp(2), altura=78)
                cx.add_widget(rotulo_linha(nome, 12, t["fraco"]))
                cx.add_widget(rotulo_linha(formatar(valor), 18, t["pendente"] if pend else t["texto"],
                                           negrito=True))
                if pend:
                    cx.add_widget(rotulo_linha("não confirmado", 11, t["pendente"]))
                else:
                    cx.add_widget(Widget(size_hint_y=None, height=dp(14)))
                grade.add_widget(cx)
            c.add_widget(grade)

        if v["dinheiro_futuro"]:
            fut = Caixa(t["card"], 16, padding=(dp(14), dp(10)), spacing=dp(2), altura=62)
            fut.add_widget(rotulo_linha("Dinheiro futuro", 12, t["fraco"]))
            fut.add_widget(rotulo_linha(f"{formatar(v['dinheiro_futuro'])} a receber", 15, t["texto"],
                                        negrito=True))
            c.add_widget(fut)

        # últimos lançamentos
        cab = BoxLayout(size_hint_y=None, height=dp(28))
        cab.add_widget(rotulo_linha("Últimos lançamentos", 13, t["fraco"], negrito=True))
        ver = Botao("Ver todos", ao_tocar=lambda: app.ir("historico"), cor_texto=t["verde_txt"],
                    tam_texto=13, altura=28, size_hint_x=None, width=dp(90), padding=0)
        cab.add_widget(ver)
        c.add_widget(cab)
        lista = Caixa(t["card"], 16, padding=(dp(14), dp(4)))
        itens = v["lancamentos"][:5]
        if not itens:
            lista.add_widget(rotulo("Nenhum lançamento neste ciclo ainda.", 13, t["fraco"], altura=48))
        for i, item in enumerate(itens):
            lista.add_widget(linha_lancamento(item, t, data_curta=True))
            if i < len(itens) - 1:
                sep = Widget(size_hint_y=None, height=dp(1))
                fundo(sep, t["borda"], 0)
                lista.add_widget(sep)
        c.add_widget(lista)


# ---------------------------------------------------------------------------
class TelaNovo(Screen):
    def __init__(self, app, **kw):
        super().__init__(name="novo", **kw)
        self.app = app
        t = app.tema
        raiz = BoxLayout(orientation="vertical", padding=(dp(16), dp(8), dp(16), dp(12)), spacing=dp(10))
        topo = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(4))
        topo.add_widget(BotaoIcone("voltar", t["texto"], ao_tocar=lambda: app.ir("inicio"), area=40,
                                   pos_hint={"center_y": 0.5}))
        topo.add_widget(rotulo_linha("Novo lançamento", 18, t["texto"], negrito=True))
        if TESTE:
            topo.add_widget(rotulo_linha("TESTE", 11, t["teste"], negrito=True, alinhar="right",
                                         size_hint_x=None, width=dp(50)))
        raiz.add_widget(topo)

        self.seg = Segmentado([("ganho", "Ganho"), ("transferencia", "Transferência"), ("saida", "Saída")],
                              t, self.mudar_tipo)
        raiz.add_widget(self.seg)

        rol = ScrollView(do_scroll_x=False, bar_width=dp(3))
        self.form = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(8), padding=(0, dp(4)))
        self.form.bind(minimum_height=self.form.setter("height"))
        rol.add_widget(self.form)
        raiz.add_widget(rol)

        self.lb1 = rotulo("", 13, t["fraco"], negrito=True)
        self.lb2 = rotulo("", 13, t["fraco"], negrito=True)
        self.area1 = BoxLayout(orientation="vertical", size_hint_y=None)
        self.area1.bind(minimum_height=self.area1.setter("height"))
        self.area2 = BoxLayout(orientation="vertical", size_hint_y=None)
        self.area2.bind(minimum_height=self.area2.setter("height"))

        valor_card = Caixa(t["card"], 18, padding=(dp(14), dp(10)), spacing=dp(2))
        valor_card.add_widget(rotulo("Valor", 12, t["fraco"], alinhar="center"))
        self.lb_valor = rotulo(formatar(0), 34, t["texto"], negrito=True, alinhar="center")
        valor_card.add_widget(self.lb_valor)
        valor_card.add_widget(rotulo("Digite só os números: 21230 vira 212,30", 11, t["fraco2"],
                                     alinhar="center"))

        linha_data = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
        self.data = Campo(t, text=data_br(date.today()), hint_text="dd/mm/aaaa", input_filter=None)
        linha_data.add_widget(self.data)
        for rot, dias in (("Hoje", 0), ("Ontem", 1)):
            linha_data.add_widget(Botao(rot, cor_fundo=t["card2"], cor_texto=t["texto"], tam_texto=13,
                                        altura=46, raio=12, size_hint_x=None, width=dp(76),
                                        ao_tocar=lambda d=dias: self._data(d)))
        self.obs = Campo(t, hint_text="Observação (opcional)")

        for w in (self.lb1, self.area1, self.lb2, self.area2, valor_card,
                  rotulo("Data", 13, t["fraco"], negrito=True), linha_data, self.obs):
            self.form.add_widget(w)

        self.teclado = Teclado(t, self._valor_mudou, altura_tecla=46)
        raiz.add_widget(self.teclado)
        raiz.add_widget(Botao("Salvar lançamento", ao_tocar=self.salvar, cor_fundo=t["verde"],
                              cor_texto=(1, 1, 1, 1), altura=52, raio=16, tam_texto=16))
        self.add_widget(raiz)
        self.seg.escolher("ganho")
        self.mudar_tipo("ganho")

    def _data(self, dias):
        self.data.text = data_br(date.today() - timedelta(days=dias))

    def _valor_mudou(self, centavos):
        self.lb_valor.text = formatar(centavos)

    def mudar_tipo(self, tipo):
        t = self.app.tema
        self.tipo = tipo
        self.area_sub = None
        self.area1.clear_widgets()
        self.area2.clear_widgets()
        if tipo == "ganho":
            self.lb1.text, self.lb2.text = "Origem", "Caiu na conta"
            self.g1 = GrupoChips(ORIGENS, t, ao_mudar=self._origem_mudou)
            self.g2 = GrupoChips(CONTAS, t)
            self.g1.escolher("Uber")
            self.g2.escolher("Conta Uber")
            self.obs.hint_text = "Observação (opcional) — ex.: corridas da manhã"
        elif tipo == "transferencia":
            self.lb1.text, self.lb2.text = "De", "Para"
            self.g1 = GrupoChips(TRANSF_DE, t, ao_mudar=self._de_mudou)
            self.g2 = GrupoChips(TRANSF_PARA, t)
            self.g1.escolher("Carteira 99")
            self.g2.escolher("Conta Uber")
            self.obs.hint_text = "Observação (opcional)"
        else:
            self.lb1.text, self.lb2.text = "Saiu da conta", "Categoria"
            # categorias e subcategorias vêm do PC (cadastrar é lá)
            self.cats = dict(categorias_do_resumo(self.app.resumo.ler()))
            nomes = [n for n in self.cats if n != "Pagamento pendente"]
            self.g1 = GrupoChips(CONTAS, t)
            self.g2 = GrupoChips(nomes, t, ao_mudar=self._categoria_mudou)
            self.g1.escolher("Conta Uber")
            self.g2.escolher(nomes[0])
            self.obs.hint_text = "Observação (opcional) — ex.: posto da avenida"
        self.g3 = None
        self.area1.add_widget(self.g1)
        self.area2.add_widget(self.g2)
        if tipo == "saida":
            self.area_sub = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(6))
            self.area_sub.bind(minimum_height=self.area_sub.setter("height"))
            self.area2.add_widget(self.area_sub)
            self._categoria_mudou(self.g2.valor)

    SEM_SUB = "Nenhuma"

    def _categoria_mudou(self, categoria):
        """Mostra as subcategorias da categoria escolhida (opcional; some se não tiver)."""
        if getattr(self, "area_sub", None) is None:
            return
        t = self.app.tema
        self.area_sub.clear_widgets()
        self.g3 = None
        subs = self.cats.get(categoria, []) if hasattr(self, "cats") else []
        if subs:
            self.area_sub.add_widget(rotulo("Subcategoria (opcional)", 12, t["fraco"]))
            self.g3 = GrupoChips([self.SEM_SUB] + subs, t)
            self.g3.escolher(self.SEM_SUB)
            self.area_sub.add_widget(self.g3)

    def _sub_escolhida(self):
        if self.g3 is None or self.g3.valor in (None, self.SEM_SUB):
            return None
        return self.g3.valor

    def _origem_mudou(self, origem):
        self.g2.escolher(CONTA_DA_ORIGEM.get(origem, "Conta Pix"))

    def _de_mudou(self, de):
        if de == self.g2.valor:
            self.g2.escolher("Conta Uber" if de != "Conta Uber" else "Conta Pix")

    def preparar(self):
        """Chamado ao abrir a tela."""
        if not self.data.text:
            self._data(0)
        if getattr(self, "tipo", None) == "saida":       # pega as categorias mais novas do PC
            self.mudar_tipo("saida")

    def salvar(self):
        app = self.app
        if app.config_app.servico == "nenhum":
            app.avisar("Sincronização desligada", "Escolha OneDrive ou Dropbox nas Configurações para "
                       "poder lançar.")
            return
        try:
            if self.tipo == "ganho":
                lanc = criar_lancamento("ganho", self.teclado.centavos, self.data.text, self.obs.text,
                                        origem=self.g1.valor, conta=self.g2.valor)
            elif self.tipo == "transferencia":
                lanc = criar_lancamento("transferencia", self.teclado.centavos, self.data.text, self.obs.text,
                                        de=self.g1.valor, para=self.g2.valor)
            else:
                lanc = criar_lancamento("saida", self.teclado.centavos, self.data.text, self.obs.text,
                                        conta=self.g1.valor, categoria=self.g2.valor,
                                        subcategoria=self._sub_escolhida())
        except ValueError as e:
            app.avisar("Falta alguma coisa", str(e))
            return
        app.fila.adicionar(lanc)
        self.teclado.limpar()
        self.obs.text = ""
        app.ir("inicio")                                  # volta na hora
        app.mensagem(f"Lançamento salvo: {formatar(lanc['valor_centavos'])}")
        # o trabalho pesado vem depois de a tela já ter trocado
        Clock.schedule_once(lambda dt: self._depois_de_salvar(), 0.05)

    def _depois_de_salvar(self):
        self._data(0)
        self.app.atualizar_telas(so_a_visivel=True)
        self.app.enviar_em_segundo_plano()


# ---------------------------------------------------------------------------
class TelaHistorico(Screen):
    def __init__(self, app, **kw):
        super().__init__(name="historico", **kw)
        self.app = app
        t = app.tema
        raiz = BoxLayout(orientation="vertical")
        if TESTE:
            raiz.add_widget(barra_teste(t, f"VERSÃO DE TESTE · v{__version__}"))
        self.painel = PainelAtualizavel(t, ao_atualizar=lambda: app.sincronizar(manual=True))
        raiz.add_widget(self.painel)
        raiz.add_widget(navegacao(app, "historico"))
        self.add_widget(raiz)

    def atualizar(self):
        app, t, v = self.app, self.app.tema, self.app.visao
        c = self.painel.conteudo
        c.clear_widgets()
        c.add_widget(rotulo("Histórico", 20, t["texto"], negrito=True, altura=34))
        if v["ciclo"]:
            c.add_widget(rotulo(f"Ciclo {esc(v['ciclo'])}", 13, t["fraco"]))

        grade = GridLayout(cols=3, spacing=dp(8), size_hint_y=None, height=dp(64))
        for nome, valor, cor in (("Ganhos", v["total_ganhos"], t["verde_txt"]),
                                 ("Saídas", v["total_saidas"], t["laranja"]),
                                 ("Saldo", v["saldo_total"], t["pendente"] if v["n_pendentes"] else t["texto"])):
            cx = Caixa(t["card"], 12, padding=(dp(10), dp(8)), altura=64)
            cx.add_widget(rotulo_linha(nome, 11, t["fraco"]))
            cx.add_widget(rotulo_linha(formatar(valor), 13, cor, negrito=True))
            grade.add_widget(cx)
        c.add_widget(grade)

        if v["n_pendentes"]:
            av = Caixa(t["pendente_claro"], 12, padding=dp(12))
            av.add_widget(rotulo(f"{v['n_pendentes']} lançamento(s) aguardando o PC. Os valores em "
                                 "amarelo já entram no saldo, mas ainda não foram confirmados.", 12,
                                 t["pendente"]))
            c.add_widget(av)
        if v["n_erros"]:
            av = Caixa(t["erro_claro"], 12, padding=dp(12))
            av.add_widget(rotulo(f"{v['n_erros']} lançamento(s) recusado(s) pelo PC. Abra o programa no "
                                 "PC para ver o motivo (pasta pendentes/erros).", 12, t["erro"]))
            c.add_widget(av)

        itens = v["lancamentos"]
        if not itens:
            c.add_widget(rotulo("Nenhum lançamento neste ciclo ainda.", 14, t["fraco"], altura=60,
                                alinhar="center"))
            return
        dia_atual = None
        bloco = None
        for item in itens:
            dia = item.get("data")
            if dia != dia_atual:
                dia_atual = dia
                c.add_widget(rotulo(titulo_dia(dia), 12, t["fraco"], negrito=True, altura=26))
                bloco = Caixa(t["card"], 16, padding=(dp(12), dp(2)))
                c.add_widget(bloco)
            else:
                sep = Widget(size_hint_y=None, height=dp(1))
                fundo(sep, t["borda"], 0)
                bloco.add_widget(sep)
            if item.get("erro"):
                acao = self.remover_erro
            elif item.get("tipo") != "correcao":
                acao = self.editar
            else:
                acao = None
            bloco.add_widget(linha_lancamento(item, t, ao_editar=acao))

    def editar(self, item):
        Corrigir(self.app, item).open()

    def remover_erro(self, item):
        app = self.app
        app.perguntar("Recusado pelo PC",
                      "O PC não conseguiu aplicar este lançamento (veja o motivo no PC, na pasta "
                      "pendentes/erros). Ele não entrou no saldo. Quer tirar o aviso daqui?",
                      [("Tirar o aviso", lambda: (app.fila.enviados.esquecer(item["id"]), app.atualizar_telas()),
                        "principal"),
                       ("Manter", None, "normal")])


class Corrigir(ModalView):
    """Corrigir o valor ou excluir um lançamento."""

    def __init__(self, app, item, **kw):
        super().__init__(size_hint=(0.94, None), auto_dismiss=True, background_color=(0, 0, 0, 0),
                         overlay_color=(0, 0, 0, 0.55), **kw)
        self.app, self.item = app, item
        t = app.tema
        caixa = Caixa(t["card"], 20, padding=dp(16), spacing=dp(10))
        caixa.add_widget(rotulo("Corrigir lançamento", 17, t["texto"], negrito=True))
        try:
            quando = f"{date.fromisoformat(item['data']):%d/%m/%Y}"
        except (KeyError, ValueError):
            quando = ""
        caixa.add_widget(rotulo(f"{esc(item.get('descricao'))}\n{quando} · hoje: {formatar(item['valor_centavos'])}",
                                13, t["fraco"]))
        caixa.add_widget(rotulo("Valor certo", 12, t["fraco"], alinhar="center"))
        self.lb = rotulo(formatar(item["valor_centavos"]), 30, t["texto"], negrito=True, alinhar="center")
        caixa.add_widget(self.lb)
        self.teclado = Teclado(t, lambda c: setattr(self.lb, "text", formatar(c)), altura_tecla=42)
        self.teclado.definir(item["valor_centavos"])
        caixa.add_widget(self.teclado)
        caixa.add_widget(Botao("Salvar valor certo", ao_tocar=self.salvar, cor_fundo=t["verde"],
                               cor_texto=(1, 1, 1, 1), altura=48))
        self.bt_excluir = Botao("Excluir lançamento", ao_tocar=self.excluir, cor_fundo=t["erro_claro"],
                                cor_texto=t["erro"], altura=44)
        caixa.add_widget(self.bt_excluir)
        caixa.add_widget(Botao("Cancelar", ao_tocar=self.dismiss, cor_fundo=t["card2"],
                               cor_texto=t["texto"], altura=44))
        self._confirmar = False
        caixa.bind(height=lambda w, h: setattr(self, "height", h))
        self.add_widget(caixa)

    def salvar(self):
        novo = self.teclado.centavos
        try:
            self.app.corrigir(self.item, excluir=False, valor_certo=novo)
        except ValueError as e:
            self.app.avisar("Não deu para corrigir", str(e))
            return
        self.dismiss()

    def excluir(self):
        if not self._confirmar:
            self._confirmar = True
            self.bt_excluir.rotulo.text = "Toque de novo para excluir"
            return
        self.app.corrigir(self.item, excluir=True)
        self.dismiss()


# ---------------------------------------------------------------------------
class TelaConfig(Screen):
    def __init__(self, app, **kw):
        super().__init__(name="config", **kw)
        self.app = app
        self._cancelar_login = False
        t = app.tema
        raiz = BoxLayout(orientation="vertical")
        topo = BoxLayout(size_hint_y=None, height=dp(52), spacing=dp(4), padding=(dp(8), dp(4)))
        topo.add_widget(BotaoIcone("voltar", t["texto"], ao_tocar=self.voltar, area=40,
                                   pos_hint={"center_y": 0.5}))
        topo.add_widget(rotulo_linha("Configurações", 18, t["texto"], negrito=True))
        raiz.add_widget(topo)
        rol = ScrollView(do_scroll_x=False, bar_width=dp(3))
        self.c = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(10),
                           padding=(dp(16), dp(4), dp(16), dp(24)))
        self.c.bind(minimum_height=self.c.setter("height"))
        rol.add_widget(self.c)
        raiz.add_widget(rol)
        self.add_widget(raiz)
        self.instrucao = ""

    def voltar(self):
        self._cancelar_login = True
        self.app.ir("inicio")

    def atualizar(self, instrucao=None):
        app, t = self.app, self.app.tema
        if instrucao is not None:
            self.instrucao = instrucao
        c = self.c
        c.clear_widgets()

        # Sincronização
        c.add_widget(rotulo("Sincronização", 13, t["fraco"], negrito=True, altura=26))
        sec = Caixa(t["card"], 16, padding=dp(14), spacing=dp(10))
        servicos = GrupoChips([NOMES_SERVICO[s] for s in SERVICOS], t,
                              ao_mudar=lambda nome: self.escolher(
                                  {v: k for k, v in NOMES_SERVICO.items()}[nome]))
        servicos.escolher(NOMES_SERVICO[app.config_app.servico])
        sec.add_widget(servicos)
        s = app.config_app.servico
        if s == "nenhum":
            sec.add_widget(rotulo("Sincronização desligada. O app não deixa lançar.", 13, t["fraco"]))
        else:
            con = app.nuvem.conectado()
            sec.add_widget(rotulo(f"{NOMES_SERVICO[s]}: [b]{'conectado' if con else 'não conectado'}[/b]",
                                  14, t["verde_txt"] if con else t["pendente"]))
            sec.add_widget(Botao("Conectar de novo" if con else "Conectar", ao_tocar=self.conectar,
                                 cor_fundo=t["verde"], cor_texto=(1, 1, 1, 1), altura=46))
            if self.instrucao:
                sec.add_widget(rotulo(self.instrucao, 13, t["texto"]))
            if s == "dropbox" and not con:
                self.codigo = Campo(t, hint_text="Cole aqui o código do Dropbox")
                sec.add_widget(self.codigo)
                sec.add_widget(Botao("Confirmar código", ao_tocar=self.confirmar_dropbox,
                                     cor_fundo=t["card2"], cor_texto=t["texto"], altura=44))
            if con:
                sec.add_widget(Botao("Sair da conta", ao_tocar=self.sair_conta, cor_fundo=t["card2"],
                                     cor_texto=t["texto"], altura=44))
        sec.add_widget(rotulo(f"Pasta na nuvem: /{PASTA_REMOTA}", 12, t["fraco"]))
        c.add_widget(sec)

        # Tema
        c.add_widget(rotulo("Tema", 13, t["fraco"], negrito=True, altura=26))
        sec2 = Caixa(t["card"], 16, padding=dp(14), spacing=dp(8))
        temas = GrupoChips([NOMES_TEMA[x] for x in TEMAS], t,
                           ao_mudar=lambda nome: app.mudar_tema({v: k for k, v in NOMES_TEMA.items()}[nome]))
        temas.escolher(NOMES_TEMA[app.config_app.tema])
        sec2.add_widget(temas)
        sec2.add_widget(rotulo("Automático segue o tema do celular.", 12, t["fraco"]))
        c.add_widget(sec2)

        # Atualizações do app
        c.add_widget(rotulo("Atualizações do app", 13, t["fraco"], negrito=True, altura=26))
        sec4 = Caixa(t["card"], 16, padding=dp(14), spacing=dp(8))
        sec4.add_widget(rotulo("Procurar versão nova ao abrir o app", 14, t["texto"]))
        auto = GrupoChips(["Ligado", "Desligado"], t,
                          ao_mudar=lambda nome: self._mudar_auto(nome == "Ligado"))
        auto.escolher("Ligado" if app.config_app.atualizacao_auto else "Desligado")
        sec4.add_widget(auto)
        sec4.add_widget(Botao("Verificar atualização", ao_tocar=lambda: app.verificar_atualizacao(manual=True),
                              cor_fundo=t["card2"], cor_texto=t["texto"], altura=44))
        if getattr(app, "status_atualizacao", ""):
            sec4.add_widget(rotulo(app.status_atualizacao, 12, t["fraco"]))
        c.add_widget(sec4)

        # Novidades
        nov = NOVIDADES.get(__version__)
        if nov:
            c.add_widget(rotulo(f"Novidades da versão {__version__}", 13, t["fraco"], negrito=True, altura=26))
            sec3 = Caixa(t["card"], 16, padding=dp(14), spacing=dp(4))
            for n in nov:
                sec3.add_widget(rotulo(f"•  {n}", 13, t["texto"]))
            c.add_widget(sec3)

        # rodapé com a versão
        c.add_widget(Widget(size_hint_y=None, height=dp(10)))
        c.add_widget(rotulo(f"{'Ganhos App Teste' if TESTE else 'Ganhos App'} v{__version__}"
                            f"{'-teste' if TESTE else ''}", 11, t["fraco2"], alinhar="center"))

    def _mudar_auto(self, ligado):
        if ligado != self.app.config_app.atualizacao_auto:
            self.app.config_app.atualizacao_auto = ligado
            self.app.mensagem("Atualização automática " + ("ligada" if ligado else "desligada"))

    # -- troca de serviço ----------------------------------------------------
    def escolher(self, novo):
        app = self.app
        atual = app.config_app.servico
        if novo == atual:
            return
        n = app.fila.quantidade()
        if novo == "nenhum" and n:
            app.perguntar(
                "Desligar sincronização",
                f"Você tem {n} lançamento(s) que ainda não saíram do celular.",
                [("Enviar agora", lambda: app.sincronizar(depois=lambda: self._trocar("nenhum")
                                                           if not app.fila.quantidade() else
                                                           app.avisar("Não consegui enviar",
                                                                      "Tente de novo com internet.")),
                  "principal"),
                 ("Descartar", lambda: (app.fila.descartar_todos(), self._trocar("nenhum")), "perigo"),
                 ("Cancelar", self.atualizar, "normal")])
            return
        self._trocar(novo)

    def _trocar(self, novo):
        app = self.app
        self._cancelar_login = True
        app.nuvem.sair()
        app.config_app.servico = novo
        app.criar_nuvem()
        app.resumo.apagar()                 # o resumo era do outro serviço
        app.ultimo_erro = ""
        self.instrucao = ""
        app.atualizar_telas()

    # -- login ---------------------------------------------------------------
    def conectar(self):
        nuvem = self.app.nuvem
        self._cancelar_login = False
        self.atualizar("Abrindo…")
        threading.Thread(target=self._login, args=(nuvem,), daemon=True).start()

    def _login(self, nuvem):
        try:
            info = nuvem.iniciar_login()
            if isinstance(nuvem, arm.OneDrive):
                self._mostrar_codigo(info)
                nuvem.aguardar_login(info, cancelado=lambda: self._cancelar_login)
                self._fim_login("Conectado ao OneDrive!")
            else:
                self._abrir(info["site"], "Autorize no site do Dropbox, copie o código que aparecer e "
                                          "cole abaixo.")
        except arm.ErroArmazenamento as e:
            self._fim_login(str(e))
        except Exception as e:
            self._fim_login(f"Erro: {e}")

    @mainthread
    def _mostrar_codigo(self, info):
        Clipboard.copy(info["codigo"])
        self.atualizar(f"Código: [b]{info['codigo']}[/b] (já copiado)\nNo site da Microsoft, cole o código e "
                       "entre na sua conta. Depois volte para cá.")
        webbrowser.open(info["site"])

    @mainthread
    def _abrir(self, url, msg):
        self.atualizar(msg)
        webbrowser.open(url)

    @mainthread
    def _fim_login(self, msg):
        self.atualizar(msg)
        self.app.atualizar_telas()
        self.app.sincronizar()

    def confirmar_dropbox(self):
        codigo = self.codigo.text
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
        self.atualizar("Saiu da conta.")
        self.app.atualizar_telas()
