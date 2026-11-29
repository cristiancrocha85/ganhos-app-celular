"""Ganhos App - celular. Abre a tela; se algo der errado, mostra o erro em vez de fechar."""

import traceback

try:
    from tela import GanhosApp
except Exception:
    _ERRO = traceback.format_exc()

    from kivy.app import App
    from kivy.metrics import dp, sp
    from kivy.uix.label import Label
    from kivy.uix.scrollview import ScrollView

    class GanhosApp(App):
        def build(self):
            rolagem = ScrollView()
            lb = Label(text="O app encontrou um erro ao abrir. Tire um print e mande:\n\n" + _ERRO,
                       font_size=sp(12), size_hint_y=None, halign="left", valign="top")
            lb.bind(width=lambda w, v: setattr(w, "text_size", (v - dp(16), None)))
            lb.bind(texture_size=lambda w, v: setattr(w, "height", v[1] + dp(40)))
            rolagem.add_widget(lb)
            return rolagem

if __name__ == "__main__":
    GanhosApp().run()
