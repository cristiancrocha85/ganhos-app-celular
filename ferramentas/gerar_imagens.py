"""
Gera as imagens do app do celular (rode no PC ou aqui; precisa de Pillow e rsvg-convert
para os ícones; o logo usa só o Pillow):

    python ferramentas/gerar_imagens.py

- Logo: se existir celular/assets/logo_origem.png (o icone.png do programa do PC),
  ele é usado. Senão, desenha o logo "estrada até a bandeira".
- Gera: ícone oficial e de teste (com faixa TESTE), tela de abertura (presplash)
  oficial e de teste, e os ícones da interface (brancos; o app pinta na cor do tema).
"""

import shutil
import subprocess
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parent.parent
ASSETS = RAIZ / "celular" / "assets"
ICONES = ASSETS / "icones"
FONTE = ASSETS / "fontes" / "Inter-SemiBold.ttf"
VERDE = "#0F7A4A"
AMARELO = "#FFD66B"
VERMELHO = "#C0392B"

LOGO_SVG = f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 32 32">
<rect width="32" height="32" rx="7" fill="{VERDE}"/>
<path d="M9 26 L14 8 M23 26 L18 8" stroke="#fff" stroke-width="2" stroke-linecap="round" fill="none"/>
<path d="M16 24v-3M16 17v-2.5M16 11.5v-1.5" stroke="#fff" stroke-width="1.6" stroke-linecap="round" fill="none"/>
<path d="M19 4.5v6.5" stroke="{AMARELO}" stroke-width="1.6" stroke-linecap="round" fill="none"/>
<path d="M19 4.5h5l-1.6 1.6L24 7.7h-5z" fill="{AMARELO}" stroke="{AMARELO}" stroke-width="1" stroke-linejoin="round"/>
</svg>"""

# Ícones da interface (traço, viewBox 24)
ICONES_SVG = {
    "inicio": '<path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/>',
    "historico": '<path d="M4 6h16M4 12h16M4 18h10"/>',
    "mais": '<path d="M12 5v14M5 12h14"/>',
    "config": '<path d="M10.325 4.317c.426-1.756 2.924-1.756 3.35 0a1.724 1.724 0 0 0 2.573 1.066c1.543-.94 3.31.826 2.37 2.37a1.724 1.724 0 0 0 1.065 2.572c1.756.426 1.756 2.924 0 3.35a1.724 1.724 0 0 0-1.066 2.573c.94 1.543-.826 3.31-2.37 2.37a1.724 1.724 0 0 0-2.572 1.065c-.426 1.756-2.924 1.756-3.35 0a1.724 1.724 0 0 0-2.573-1.066c-1.543.94-3.31-.826-2.37-2.37a1.724 1.724 0 0 0-1.065-2.572c-1.756-.426-1.756-2.924 0-3.35a1.724 1.724 0 0 0 1.066-2.573c-.94-1.543.826-3.31 2.37-2.37c1 .608 2.296.07 2.572-1.065z"/><circle cx="12" cy="12" r="3"/>',
    "voltar": '<path d="M15 6l-6 6 6 6"/>',
    "avancar": '<path d="M9 6l6 6-6 6"/>',
    "editar": '<path d="M4 20h4L19 9l-4-4L4 16z"/>',
    "lixeira": '<path d="M4 7h16M10 11v6M14 11v6M5 7l1 12a2 2 0 0 0 2 2h8a2 2 0 0 0 2-2l1-12M9 7V4h6v3"/>',
    "nuvem_ok": '<path d="M7 18a5 5 0 0 1-.6-9.96A6 6 0 0 1 18 9a4.5 4.5 0 0 1-.5 9H7z"/><path d="M9.5 13l2 2 3.5-3.5"/>',
    "nuvem_off": '<path d="M7 18a5 5 0 0 1-.6-9.96A6 6 0 0 1 18 9a4.5 4.5 0 0 1-.5 9H7z"/><path d="M4 4l16 16"/>',
    "seta_cima": '<path d="M12 19V5M6 11l6-6 6 6"/>',
    "seta_baixo": '<path d="M12 5v14M6 13l6 6 6-6"/>',
    "transferir": '<path d="M4 9h14l-4-4M20 15H6l4 4"/>',
    "relogio": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "apagar": '<path d="M21 5H9l-6 7 6 7h12z"/><path d="M17 9l-5 6M12 9l5 6"/>',
    "alerta": '<path d="M10.3 3.9L1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/><path d="M12 9v4M12 17h.01"/>',
    "check": '<path d="M5 12l5 5L20 7"/>',
}


def svg_para_png(svg: str, destino: Path, largura: int) -> None:
    tmp = destino.with_suffix(".svg")
    tmp.write_text(svg, encoding="utf-8")
    subprocess.run(["rsvg-convert", "-w", str(largura), "-h", str(largura), "-o", str(destino), str(tmp)],
                   check=True)
    tmp.unlink()


def logo_base(tamanho: int) -> Image.Image:
    origem = ASSETS / "logo_origem.png"
    if origem.exists():
        img = Image.open(origem).convert("RGBA")
        return img.resize((tamanho, tamanho), Image.LANCZOS)
    tmp = ASSETS / "_logo_tmp.png"
    svg_para_png(LOGO_SVG, tmp, tamanho)
    img = Image.open(tmp).convert("RGBA")
    img.load()
    tmp.unlink()
    return img


def com_faixa_teste(img: Image.Image) -> Image.Image:
    img = img.copy()
    w, h = img.size
    d = ImageDraw.Draw(img)
    altura = int(h * 0.26)
    d.rectangle([0, h - altura, w, h], fill=VERMELHO)
    f = ImageFont.truetype(str(FONTE), int(altura * 0.62))
    txt = "TESTE"
    bx = d.textbbox((0, 0), txt, font=f)
    d.text(((w - (bx[2] - bx[0])) / 2 - bx[0], h - altura + (altura - (bx[3] - bx[1])) / 2 - bx[1]),
           txt, fill="white", font=f)
    # cantos arredondados para a faixa acompanhar o ícone
    mascara = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mascara).rounded_rectangle([0, 0, w - 1, h - 1], radius=int(w * 7 / 32), fill=255)
    fundo = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    fundo.paste(img, (0, 0), mascara)
    return fundo


def presplash(logo: Image.Image, teste: bool) -> Image.Image:
    w, h = 720, 720
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    lado = 300
    img.paste(logo.resize((lado, lado), Image.LANCZOS), ((w - lado) // 2, 150), logo.resize((lado, lado)))
    d = ImageDraw.Draw(img)
    f = ImageFont.truetype(str(FONTE), 56)
    txt = "Ganhos App"
    bx = d.textbbox((0, 0), txt, font=f)
    d.text(((w - (bx[2] - bx[0])) / 2, 490), txt, fill="#16201A", font=f)
    if teste:
        f2 = ImageFont.truetype(str(FONTE), 30)
        t2 = "VERSÃO DE TESTE"
        bx = d.textbbox((0, 0), t2, font=f2)
        largura = bx[2] - bx[0] + 40
        x0 = (w - largura) // 2
        d.rounded_rectangle([x0, 575, x0 + largura, 625], radius=10, fill=VERMELHO)
        d.text((x0 + 20 - bx[0], 600 - (bx[3] + bx[1]) / 2), t2, fill="white", font=f2)
    return img


def main():
    ICONES.mkdir(parents=True, exist_ok=True)
    logo = logo_base(512)
    logo.save(ASSETS / "logo.png")
    logo.save(ASSETS / "icone_oficial.png")
    com_faixa_teste(logo).save(ASSETS / "icone_teste.png")
    presplash(logo, False).save(ASSETS / "abertura_oficial.png")
    presplash(logo, True).save(ASSETS / "abertura_teste.png")
    for nome, corpo in ICONES_SVG.items():
        svg = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="#fff" '
               'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">' + corpo + "</svg>")
        svg_para_png(svg, ICONES / f"{nome}.png", 96)
    print("Imagens geradas em", ASSETS)


if __name__ == "__main__":
    main()
