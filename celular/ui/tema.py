"""Cores do app (claro e escuro) e detecção do tema do celular."""

from kivy.utils import get_color_from_hex as hexa

CLARO = {
    "fundo": "#F4F6F3", "card": "#FFFFFF", "card2": "#EEF1ED", "borda": "#E1E6E0",
    "texto": "#16201A", "fraco": "#5B6660", "fraco2": "#7A847F",
    "verde": "#0F7A4A", "verde_txt": "#0F7A4A", "verde_claro": "#E3F3EA",
    "azul": "#1D5FB8", "azul_claro": "#E4EDFA",
    "laranja": "#A8480A", "laranja_claro": "#FBEBDD",
    "pendente": "#9A5B00", "pendente_claro": "#FFF4D6", "pendente_no_verde": "#FFD66B",
    "erro": "#B42318", "erro_claro": "#FDECEA",
    "teste": "#C0392B", "sobre_verde": "#FFFFFF", "barra_meta": "#FFD66B",
    "tecla": "#FFFFFF", "nav": "#FFFFFF",
}

ESCURO = {
    "fundo": "#101412", "card": "#1A201D", "card2": "#232A27", "borda": "#2B3330",
    "texto": "#E8EEEA", "fraco": "#A3ADA8", "fraco2": "#87918C",
    "verde": "#12814F", "verde_txt": "#4CC38A", "verde_claro": "#173A2A",
    "azul": "#78A9F0", "azul_claro": "#1B2A40",
    "laranja": "#F09A5F", "laranja_claro": "#3A2516",
    "pendente": "#F2B84B", "pendente_claro": "#3A2E12", "pendente_no_verde": "#FFE08A",
    "erro": "#F28B82", "erro_claro": "#3B1A18",
    "teste": "#D9534F", "sobre_verde": "#FFFFFF", "barra_meta": "#FFD66B",
    "tecla": "#1F2623", "nav": "#161B19",
}


class Tema:
    def __init__(self, escolha: str):
        self.escuro = (escolha == "escuro") or (escolha == "automatico" and celular_no_modo_escuro())
        self.hex = ESCURO if self.escuro else CLARO

    def __getitem__(self, chave):
        return hexa(self.hex[chave])

    def h(self, chave):
        return self.hex[chave]


def celular_no_modo_escuro() -> bool:
    """Lê o 'tema escuro' do Android. Fora do Android (ou se der erro): claro."""
    try:
        from jnius import autoclass
        atividade = autoclass("org.kivy.android.PythonActivity").mActivity
        modo = atividade.getResources().getConfiguration().uiMode
        return (modo & 0x30) == 0x20          # UI_MODE_NIGHT_MASK / UI_MODE_NIGHT_YES
    except Exception:
        return False


def pintar_barras_do_android(tema: Tema) -> None:
    """Barra de status e de navegação na cor do app (se o Android deixar)."""
    try:
        from android.runnable import run_on_ui_thread
        from jnius import autoclass
    except Exception:
        return

    @run_on_ui_thread
    def aplicar():
        try:
            Cor = autoclass("android.graphics.Color")
            View = autoclass("android.view.View")
            janela = autoclass("org.kivy.android.PythonActivity").mActivity.getWindow()
            janela.setStatusBarColor(Cor.parseColor(tema.h("fundo")))
            janela.setNavigationBarColor(Cor.parseColor(tema.h("nav")))
            flags = 0 if tema.escuro else (View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR | 0x10)
            janela.getDecorView().setSystemUiVisibility(flags)
        except Exception:
            pass

    try:
        aplicar()
    except Exception:
        pass
