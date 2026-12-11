"""
Junta o resumo do PC com o que o celular lançou e o PC ainda não confirmou.
O resultado é o que as telas mostram. Itens "pendentes" aparecem em outra cor.
"""

from datetime import date

from .config import CONTAS


def efeito(item: dict) -> dict:
    """Quanto um lançamento muda cada conta (em centavos). Chave "_total" = saldo total."""
    v = int(item.get("valor_centavos", 0))
    tipo = item.get("tipo")
    if tipo == "ganho":
        return {item.get("conta") or "Conta Uber": v, "_total": v}
    if tipo == "saida":
        return {item.get("conta") or "Conta Uber": -v, "_total": -v}
    if tipo == "transferencia":
        return {item.get("de") or "Carteira 99": -v, item.get("para") or "Conta Uber": v, "_total": 0}
    return {"_total": 0}


def efeito_correcao(corr: dict) -> dict:
    alvo = dict(corr.get("alvo") or {})
    if not alvo:
        return {"_total": 0}
    antes = efeito(alvo)
    if corr.get("acao") == "excluir":
        return {k: -v for k, v in antes.items()}
    alvo["valor_centavos"] = corr.get("valor_certo", 0)
    depois = efeito(alvo)
    return {k: depois.get(k, 0) - antes.get(k, 0) for k in set(antes) | set(depois)}


def descricao_app(item: dict) -> str:
    tipo = item.get("tipo")
    if tipo == "ganho":
        return f"Ganho {item.get('origem') or ''}".strip()
    if tipo == "saida":
        d = f"Saída · {item.get('categoria') or 'Outros'}"
        if item.get("subcategoria"):
            d += f" › {item['subcategoria']}"
        return d + (f" ({item['descricao']})" if item.get("descricao") else "")
    return f"{item.get('de')} → {item.get('para')}"


def _lancamentos_do_resumo(resumo: dict) -> list:
    lista = resumo.get("lancamentos")
    if lista is None:                      # PC antigo: só "ultimos"
        lista = resumo.get("ultimos", [])
    saida = []
    for x in lista:
        item = dict(x)
        item.setdefault("descricao", "")
        item["pendente"] = False
        item["origem_item"] = "pc"
        saida.append(item)
    return saida


def montar(resumo: dict | None, na_fila: list, enviados: list, hoje: date | None = None) -> dict:
    hoje = hoje or date.today()
    resumo = resumo or {}
    contas_pc = dict(resumo.get("contas", {}))
    contas = {c: contas_pc.get(c, 0) for c in CONTAS}
    for c, v in contas_pc.items():
        contas.setdefault(c, v)
    contas_pendentes = set()
    total = resumo.get("saldo_total_centavos", 0)

    erros = set(resumo.get("app_erros", []))
    lancamentos = _lancamentos_do_resumo(resumo)
    n_pendentes = 0
    vistos = set()

    for origem, itens in (("fila", na_fila), ("enviado", enviados)):
        for item in itens:
            if item.get("id") in vistos:
                continue
            vistos.add(item.get("id"))
            com_erro = item.get("id") in erros
            if item.get("acao", "novo") == "novo":
                ef = efeito(item)
                linha = {
                    "id": item.get("id"), "tipo": item.get("tipo"), "data": item.get("data"),
                    "valor_centavos": item.get("valor_centavos", 0),
                    "descricao": descricao_app(item),
                    "conta": item.get("conta"), "de": item.get("de"), "para": item.get("para"),
                    "categoria": item.get("categoria"), "origem": item.get("origem"),
                    "pendente": True, "erro": com_erro, "origem_item": origem,
                }
            else:
                ef = efeito_correcao(item)
                alvo = item.get("alvo") or {}
                if item.get("acao") == "excluir":
                    texto = f"Excluir: {alvo.get('descricao') or alvo.get('tipo')}"
                else:
                    texto = f"Corrigir: {alvo.get('descricao') or alvo.get('tipo')}"
                linha = {
                    "id": item.get("id"), "tipo": "correcao", "acao": item.get("acao"),
                    "data": item.get("data"), "valor_centavos": item.get("valor_certo", 0),
                    "valor_errado": item.get("valor_errado", 0), "descricao": texto,
                    "pendente": True, "erro": com_erro, "origem_item": origem,
                }
            if com_erro:
                lancamentos.append(linha)
                continue                    # o PC recusou: não entra no saldo
            n_pendentes += 1
            for k, v in ef.items():
                if k == "_total":
                    total += v
                elif v:
                    contas[k] = contas.get(k, 0) + v
                    contas_pendentes.add(k)
            lancamentos.append(linha)

    lancamentos.sort(key=lambda x: (x.get("data") or "", 1 if x.get("pendente") else 0), reverse=True)

    meta = resumo.get("meta_centavos", 0)
    # pagamento que ficou em aberto, sem data (PC 2.6.1): separado do saldo, fora da meta
    em_aberto = int(resumo.get("pendente_centavos") or 0)
    livre = total - em_aberto
    ganhos = sum(x["valor_centavos"] for x in lancamentos if x.get("tipo") == "ganho" and not x.get("erro"))
    saidas = sum(x["valor_centavos"] for x in lancamentos if x.get("tipo") == "saida" and not x.get("erro"))
    mostrar = [c for c in contas if contas[c] or c in ("Conta Uber", "Conta Pix") or c in contas_pendentes]
    # o pendente nunca entra na meta: enquanto o saldo não cobre o pendente, o livre fica em zero
    faltam = max(meta - max(livre, 0), 0) if meta else 0
    # O app também percebe sozinho que o dia do pagamento já passou (mesmo que o PC ainda
    # não tenha mandado o atraso). Quem decide o que fazer continua sendo o PC.
    atrasado = bool(resumo.get("atrasado"))
    dias_atraso = int(resumo.get("dias_atraso") or 0)
    vencido = False
    if not atrasado and resumo.get("pagamento"):
        try:
            venc = date.fromisoformat(resumo["pagamento"])
        except ValueError:
            venc = None
        if venc and hoje > venc:
            vencido = True
            dias_atraso = (hoje - venc).days
    return {
        "tem_resumo": bool(resumo),
        "gerado_em": resumo.get("gerado_em"),
        "ciclo": resumo.get("mes", ""),
        "pagamento": resumo.get("pagamento"),
        # pagamento atrasado (PC 2.6.0 em diante; PC antigo não manda e fica como antes)
        "atrasado": atrasado,
        "vencido": vencido,          # o dia do pagamento passou e o PC ainda não fechou o ciclo
        "dias_atraso": dias_atraso,
        "vencimento": resumo.get("vencimento"),
        "faltou_anterior": resumo.get("faltou_anterior_centavos", 0),
        "meta": meta,
        "saldo_total": total,
        "saldo_pc": resumo.get("saldo_total_centavos", 0),
        "em_aberto": em_aberto,
        "livre": livre,
        "pendencias": [p for p in resumo.get("pendencias", []) if p.get("falta_centavos")],
        "faltam": faltam,
        "porcentagem": max(0, min(100, int(max(livre, 0) * 100 / meta))) if meta else 0,
        "contas": [(c, contas[c], c in contas_pendentes) for c in mostrar],
        "dinheiro_futuro": resumo.get("dinheiro_futuro_centavos", 0),
        "lancamentos": lancamentos,
        "n_pendentes": n_pendentes,
        "n_erros": sum(1 for x in lancamentos if x.get("erro")),
        "aguardando_pc": resumo.get("pendentes_aguardando", 0),
        "total_ganhos": ganhos,
        "total_saidas": saidas,
    }
