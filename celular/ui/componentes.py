"""Peças da tela: cartões, botões, chips, ícones, teclado de valor e o 'puxar para atualizar'."""

import os

from kivy.animation import Animation
from kivy.clock import Clock
from kivy.graphics import Color, InstructionGroup, Line, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.properties import BooleanProperty, NumericProperty
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.image import Image
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView
from kivy.uix.stacklayout import StackLayout
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget

from nucleo.valores import formatar

PASTA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FONTE = "Inter"


def caminho(*partes):
    return os.path.join(PASTA, "assets", *partes)


def fundo(widget, cor, raio=0, borda=None, largura_borda=1, no_inicio=False):
    """
    Pinta um fundo arredondado atrás do widget (e acompanha posição/tamanho).
    no_inicio=True: desenha ANTES do que o próprio widget já desenha. É o caso dos campos de
    texto: o Kivy deixa a cor do texto como última cor do fundo; se o nosso fundo viesse depois,
    o texto saía na cor da borda (escuro no tema escuro).
    """
    grupo = InstructionGroup()
    cor_i = Color(*cor)
    ret = RoundedRectangle(pos=widget.pos, size=widget.size, radius=[raio])
    grupo.add(cor_i)
    grupo.add(ret)
    linha = None
    if borda is not None:
        grupo.add(Color(*borda))
        linha = Line(rounded_rectangle=(widget.x, widget.y, widget.width, widget.height, raio),
                     width=largura_borda)
        grupo.add(linha)
    if no_inicio:
        widget.canvas.before.insert(0, grupo)
    else:
        widget.canvas.before.add(grupo)

    def atualizar(*_):
        ret.pos, ret.size = widget.pos, widget.size
        if linha is not None:
            linha.rounded_rectangle = (widget.x + 0.5, widget.y + 0.5,
                                       max(widget.width - 1, 1), max(widget.height - 1, 1), raio)

    widget.bind(pos=atualizar, size=atualizar)
    return cor_i


def rotulo(texto="", tam=14, cor=(0, 0, 0, 1), negrito=False, alinhar="left", altura=None,
           quebra=True, **kw):
    lb = Label(text=texto, font_size=sp(tam), color=cor, bold=negrito, font_name=FONTE,
               halign=alinhar, valign="middle", size_hint_y=None, markup=True, **kw)
    if quebra:
        lb.bind(width=lambda w, v: setattr(w, "text_size", (v, None)))
    else:
        lb.bind(size=lambda w, v: setattr(w, "text_size", v))
        lb.shorten = True
        lb.shorten_from = "right"
    if altura:
        lb.height = dp(altura)
    else:
        lb.bind(texture_size=lambda w, v: setattr(w, "height", max(v[1], dp(16))))
    return lb


def rotulo_linha(texto="", tam=14, cor=(0, 0, 0, 1), negrito=False, alinhar="left", **kw):
    """Rótulo de uma linha só, que ocupa a largura que sobrar (corta com '…')."""
    lb = Label(text=texto, font_size=sp(tam), color=cor, bold=negrito, font_name=FONTE,
               halign=alinhar, valign="middle", markup=True, shorten=True, shorten_from="right", **kw)
    lb.bind(size=lambda w, v: setattr(w, "text_size", v))
    return lb


class Icone(Image):
    def __init__(self, nome, cor, tam=22, **kw):
        kw.setdefault("size_hint", (None, None))
        super().__init__(source=caminho("icones", f"{nome}.png"), color=cor,
                         size=(dp(tam), dp(tam)), fit_mode="contain", **kw)


class Caixa(BoxLayout):
    """BoxLayout com fundo arredondado. Altura automática quando altura=None."""

    def __init__(self, cor=None, raio=16, borda=None, altura=None, **kw):
        kw.setdefault("orientation", "vertical")
        kw.setdefault("size_hint_y", None)
        super().__init__(**kw)
        if cor is not None:
            fundo(self, cor, dp(raio), borda)
        if altura is not None:
            self.height = dp(altura)
        elif self.size_hint_y is None:
            self.bind(minimum_height=self.setter("height"))


class Botao(ButtonBehavior, BoxLayout):
    """Botão com fundo arredondado, texto e/ou ícone. Escurece ao tocar."""

    def __init__(self, texto="", ao_tocar=None, cor_fundo=(0, 0, 0, 0), cor_texto=(1, 1, 1, 1),
                 icone=None, tam_icone=22, raio=14, altura=48, tam_texto=15, negrito=True,
                 borda=None, **kw):
        kw.setdefault("size_hint_y", None)
        kw.setdefault("spacing", dp(8))
        kw.setdefault("padding", (dp(12), 0))
        super().__init__(**kw)
        self.height = dp(altura)
        self._cor = fundo(self, cor_fundo, dp(raio), borda)
        self._rgba = list(cor_fundo)
        if icone:
            self.add_widget(Widget())
            self.add_widget(Icone(icone, cor_texto, tam_icone, pos_hint={"center_y": 0.5}))
        if texto:
            lb = Label(text=texto, color=cor_texto, font_name=FONTE, bold=negrito,
                       font_size=sp(tam_texto), halign="center", valign="middle")
            if icone:
                lb.size_hint_x = None
                lb.bind(texture_size=lambda w, v: setattr(w, "width", v[0]))
            else:
                lb.bind(size=lambda w, v: setattr(w, "text_size", v))
            self.add_widget(lb)
            self.rotulo = lb
        if icone:
            self.add_widget(Widget())
        if ao_tocar:
            self.bind(on_release=lambda *_: ao_tocar())

    def on_state(self, _inst, estado):
        r, g, b, a = self._rgba
        if a == 0:
            self._cor.rgba = (0.5, 0.5, 0.5, 0.15) if estado == "down" else (r, g, b, a)
        else:
            f = 0.85 if estado == "down" else 1
            self._cor.rgba = (r * f, g * f, b * f, a)


class BotaoIcone(ButtonBehavior, Image):
    def __init__(self, nome, cor, ao_tocar=None, tam=24, area=44, **kw):
        kw.setdefault("size_hint", (None, None))
        super().__init__(source=caminho("icones", f"{nome}.png"), color=cor, fit_mode="scale-down",
                         size=(dp(area), dp(area)), **kw)
        self._tam = tam
        if ao_tocar:
            self.bind(on_release=lambda *_: ao_tocar())

    def on_state(self, _i, estado):
        self.opacity = 0.5 if estado == "down" else 1


class Chip(ButtonBehavior, BoxLayout):
    """Opção que fica marcada (ex.: Uber / 99 / Particular)."""
    marcado = BooleanProperty(False)

    def __init__(self, texto, tema, ao_tocar=None, **kw):
        kw.setdefault("size_hint", (None, None))
        super().__init__(padding=(dp(14), 0), **kw)
        self.tema = tema
        self.height = dp(40)
        with self.canvas.before:
            self._fundo_cor = Color(*tema["card"])
            self._fundo = RoundedRectangle(radius=[dp(20)])
            self._borda_cor = Color(*tema["borda"])
            self._borda = Line(width=dp(1))
        self.lb = Label(text=texto, font_name=FONTE, bold=True, font_size=sp(14), color=tema["texto"])
        self.lb.bind(texture_size=self._medir)
        self.add_widget(self.lb)
        self.bind(pos=self._desenhar, size=self._desenhar, marcado=self._desenhar)
        if ao_tocar:
            self.bind(on_release=lambda *_: ao_tocar())

    def _medir(self, _w, tamanho):
        self.width = tamanho[0] + dp(28)

    def _desenhar(self, *_):
        t = self.tema
        self._fundo.pos, self._fundo.size = self.pos, self.size
        self._borda.rounded_rectangle = (self.x + 1, self.y + 1, self.width - 2, self.height - 2, dp(19))
        if self.marcado:
            self._fundo_cor.rgba = t["verde_claro"]
            self._borda_cor.rgba = t["verde_txt"]
            self._borda.width = dp(1.6)
            self.lb.color = t["verde_txt"]
        else:
            self._fundo_cor.rgba = t["card"]
            self._borda_cor.rgba = t["borda"]
            self._borda.width = dp(1)
            self.lb.color = t["texto"]


class GrupoChips(StackLayout):
    """Linha de chips (quebra linha sozinha). Só um marcado por vez."""

    def __init__(self, opcoes, tema, ao_mudar=None, **kw):
        kw.setdefault("size_hint_y", None)
        super().__init__(spacing=dp(8), **kw)
        self.bind(minimum_height=self.setter("height"))
        self.ao_mudar = ao_mudar
        self.chips = {}
        self.valor = None
        for op in opcoes:
            c = Chip(op, tema, ao_tocar=lambda o=op: self.escolher(o, avisar=True))
            self.chips[op] = c
            self.add_widget(c)

    def escolher(self, opcao, avisar=False):
        self.valor = opcao
        for nome, c in self.chips.items():
            c.marcado = nome == opcao
        if avisar and self.ao_mudar:
            self.ao_mudar(opcao)


class Segmentado(BoxLayout):
    """Três botões grudados (Ganho / Transferência / Saída)."""

    def __init__(self, opcoes, tema, ao_mudar, **kw):
        super().__init__(size_hint_y=None, height=dp(48), padding=dp(4), spacing=dp(4), **kw)
        fundo(self, tema["card2"], dp(14))
        self.tema = tema
        self.ao_mudar = ao_mudar
        self.botoes = {}
        for chave, nome in opcoes:
            b = ButtonLabel(text=nome, font_name=FONTE, bold=True, font_size=sp(14))
            b._cor = fundo(b, (0, 0, 0, 0), dp(10))
            b.bind(on_release=lambda _b, c=chave: self.escolher(c, avisar=True))
            self.botoes[chave] = b
            self.add_widget(b)
        self.valor = None

    def escolher(self, chave, avisar=False):
        self.valor = chave
        for c, b in self.botoes.items():
            if c == chave:
                b._cor.rgba = self.tema["card"]
                b.color = self.tema["verde_txt"]
            else:
                b._cor.rgba = (0, 0, 0, 0)
                b.color = self.tema["fraco"]
        if avisar:
            self.ao_mudar(chave)


class ButtonLabel(ButtonBehavior, Label):
    pass


class Campo(TextInput):
    """Campo de texto no estilo do app."""

    def __init__(self, tema, **kw):
        kw.setdefault("multiline", False)
        kw.setdefault("size_hint_y", None)
        super().__init__(font_name=FONTE, font_size=sp(15), foreground_color=tema["texto"],
                         hint_text_color=tema["fraco2"], cursor_color=tema["verde_txt"],
                         background_normal="", background_active="", background_color=(0, 0, 0, 0),
                         padding=(dp(12), dp(12)), write_tab=False, **kw)
        self.height = dp(46)
        # aplica de novo depois de criar: no modo escuro o estilo padrão do Kivy deixava o texto escuro
        self.foreground_color = tema["texto"]
        self.disabled_foreground_color = tema["fraco"]
        self.hint_text_color = tema["fraco2"]
        self.cursor_color = tema["verde_txt"]
        self.selection_color = (*tema["verde_txt"][:3], 0.35)
        fundo(self, tema["card"], dp(12), tema["borda"], no_inicio=True)


class Teclado(GridLayout):
    """Teclado de números. Digitar 2 1 2 3 0 dá R$ 212,30 (sem vírgula)."""

    def __init__(self, tema, ao_mudar, altura_tecla=48, **kw):
        super().__init__(cols=3, spacing=dp(6), size_hint_y=None, **kw)
        self.height = dp(altura_tecla) * 4 + dp(6) * 3
        self.digitos = ""
        self.ao_mudar = ao_mudar
        for t in ("1", "2", "3", "4", "5", "6", "7", "8", "9", "00", "0", "<"):
            if t == "<":
                b = Botao(icone="apagar", cor_fundo=tema["tecla"], cor_texto=tema["texto"], raio=12,
                          altura=altura_tecla, ao_tocar=self.apagar)
            else:
                b = Botao(t, cor_fundo=tema["tecla"], cor_texto=tema["texto"], raio=12,
                          altura=altura_tecla, tam_texto=20, ao_tocar=lambda d=t: self.digitar(d))
            self.add_widget(b)

    @property
    def centavos(self):
        return int(self.digitos or 0)

    def digitar(self, d):
        self.digitos = (self.digitos + d).lstrip("0")[:10]
        self.ao_mudar(self.centavos)

    def apagar(self):
        self.digitos = self.digitos[:-1]
        self.ao_mudar(self.centavos)

    def limpar(self):
        self.digitos = ""
        self.ao_mudar(0)

    def definir(self, centavos):
        self.digitos = str(int(centavos)) if centavos else ""
        self.ao_mudar(self.centavos)


def texto_valor(centavos):
    return formatar(centavos)


# ---------------------------------------------------------------------------
# Puxar para atualizar
# ---------------------------------------------------------------------------
class Girador(Widget):
    """Logo do app num círculo, com um arco girando em volta."""
    angulo = NumericProperty(0)
    progresso = NumericProperty(0)      # 0..1 enquanto puxa

    def __init__(self, tema, **kw):
        super().__init__(size_hint=(None, None), size=(dp(52), dp(52)), **kw)
        self.tema = tema
        with self.canvas:
            Color(*tema["card"])
            self._circulo = RoundedRectangle(radius=[dp(26)])
            Color(*tema["borda"])
            self._contorno = Line(width=dp(1))
            Color(*tema["verde_txt"])
            self._arco = Line(width=dp(2.6), cap="round")
        self.logo = Image(source=caminho("logo.png"), fit_mode="contain", size_hint=(None, None),
                          size=(dp(26), dp(26)))
        self.add_widget(self.logo)
        self._evento = None
        self.bind(pos=self._desenhar, size=self._desenhar, angulo=self._desenhar, progresso=self._desenhar)

    def _desenhar(self, *_):
        cx, cy = self.center
        r = self.width * 0.385
        self._circulo.pos, self._circulo.size = self.pos, self.size
        self._circulo.radius = [self.width / 2]
        self._contorno.circle = (cx, cy, self.width / 2 - dp(0.5))
        self.logo.center = self.center
        if self._evento:                                   # girando
            ini = self.angulo
            self._arco.circle = (cx, cy, r, ini, ini + 270)
        elif self.progresso > 0.02:
            self._arco.circle = (cx, cy, r, 0, 360 * min(self.progresso, 0.99))
        else:
            self._arco.circle = (cx, cy, r, 0, 1)

    def girar(self):
        if self._evento is None:
            self._evento = Clock.schedule_interval(self._passo, 1 / 60)

    def parar(self):
        if self._evento is not None:
            self._evento.cancel()
            self._evento = None
        self.progresso = 0

    def _passo(self, dt):
        self.angulo = (self.angulo + 360 * dt) % 360


class PainelAtualizavel(FloatLayout):
    """
    Tela com rolagem: puxe para baixo (estando no topo) e solte para atualizar.
    Aparece o logo com o círculo girando enquanto sincroniza.
    """
    LIMITE = 90       # dp que precisa puxar

    def __init__(self, tema, ao_atualizar, **kw):
        super().__init__(**kw)
        self.ao_atualizar = ao_atualizar
        self.rolagem = ScrollView(do_scroll_x=False, bar_width=dp(3), size_hint=(1, 1),
                                  pos_hint={"x": 0, "y": 0})
        self.conteudo = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(12),
                                  padding=(dp(16), dp(12), dp(16), dp(24)))
        self.conteudo.bind(minimum_height=self.conteudo.setter("height"))
        self.rolagem.add_widget(self.conteudo)
        self.add_widget(self.rolagem)
        self.girador = Girador(tema)
        self.girador.opacity = 0
        self.add_widget(self.girador)
        self._atualizando = False
        self.bind(pos=self._posicionar, size=self._posicionar)

    def _posicionar(self, *_, deslocamento=None):
        if deslocamento is None:
            deslocamento = dp(16) if self._atualizando else -dp(60)
        self.girador.center_x = self.center_x
        self.girador.top = self.top - deslocamento

    def no_topo(self):
        return self.rolagem.scroll_y >= 0.995 or self.conteudo.height <= self.rolagem.height

    def on_touch_down(self, touch):
        if self.collide_point(*touch.pos) and not self._atualizando and self.no_topo():
            touch.ud["puxar_de"] = touch.y
        return super().on_touch_down(touch)

    def on_touch_move(self, touch):
        inicio = touch.ud.get("puxar_de")
        if inicio is not None and not self._atualizando:
            dist = inicio - touch.y
            if dist > 0:
                lim = dp(self.LIMITE)
                self.girador.opacity = min(dist / lim, 1)
                self.girador.progresso = min(dist / lim, 1)
                self._posicionar(deslocamento=-dp(60) + min(dist * 0.6, dp(76)))
        return super().on_touch_move(touch)

    def on_touch_up(self, touch):
        inicio = touch.ud.pop("puxar_de", None)
        if inicio is not None and not self._atualizando:
            if inicio - touch.y >= dp(self.LIMITE):
                self.comecar()
                self.ao_atualizar()
            else:
                self._esconder()
        return super().on_touch_up(touch)

    def comecar(self):
        """Mostra o logo girando (também usado quando a sincronização começa sozinha)."""
        self._atualizando = True
        self.girador.opacity = 1
        self._posicionar()
        self.girador.girar()

    def terminar(self):
        self._atualizando = False
        self.girador.parar()
        self._esconder()

    def _esconder(self):
        Animation.cancel_all(self.girador)
        anim = Animation(opacity=0, top=self.top + dp(10), duration=0.25)
        anim.bind(on_complete=lambda *_: self._posicionar())
        anim.start(self.girador)


class TelaCarregando(FloatLayout):
    """Aparece logo ao abrir, enquanto o app monta as telas (no lugar da tela preta)."""

    def __init__(self, tema, **kw):
        super().__init__(**kw)
        fundo(self, tema["fundo"], 0)
        self.girador = Girador(tema)
        self.girador.size = (dp(72), dp(72))
        self.girador.logo.size = (dp(38), dp(38))
        self.add_widget(self.girador)
        self.bind(pos=self._centro, size=self._centro)
        self.girador.girar()

    def _centro(self, *_):
        self.girador.center = self.center

    def parar(self):
        self.girador.parar()
