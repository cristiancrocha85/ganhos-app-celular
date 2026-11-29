"""Valores em centavos: 21230 -> 'R$ 212,30', sem precisar digitar vírgula."""

from datetime import date


def digitos_para_centavos(texto: str) -> int:
    so_digitos = "".join(c for c in (texto or "") if c.isdigit())[:11]
    return int(so_digitos) if so_digitos else 0


def formatar(centavos: int, com_sinal: bool = False) -> str:
    negativo = centavos < 0
    centavos = abs(int(centavos))
    reais, cent = divmod(centavos, 100)
    inteiro = f"{reais:,}".replace(",", ".")
    texto = f"R$ {inteiro},{cent:02d}"
    if negativo:
        return "− " + texto
    if com_sinal and centavos:
        return "+ " + texto
    return texto


def ler_data(texto: str) -> date:
    """Aceita 28/11/2026, 28/11/26, 28112026 ou 2026-11-28."""
    t = (texto or "").strip()
    if "-" in t:
        return date.fromisoformat(t)
    d = "".join(c for c in t if c.isdigit())
    if len(d) == 8:
        return date(int(d[4:]), int(d[2:4]), int(d[:2]))
    if len(d) == 6:
        return date(2000 + int(d[4:]), int(d[2:4]), int(d[:2]))
    raise ValueError("data inválida")


def data_br(d: date) -> str:
    return d.strftime("%d/%m/%Y")
