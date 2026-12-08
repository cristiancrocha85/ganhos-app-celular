# Versão do app do celular. O buildozer.spec lê este número (version.regex),
# então o APK e o que aparece no app são sempre iguais. Suba a cada mudança.
__version__ = "1.1.0"

NOVIDADES = {
    "1.1.0": [
        "Atualização automática: ao abrir, o app confere se há versão nova e pergunta se quer atualizar "
        "(o download abre no navegador; depois é só tocar em Instalar)",
        "Configurações: chave para ligar/desligar a procura automática e botão Verificar atualização",
        "Aviso de pagamento em atraso no Início, com há quantos dias e quanto falta (precisa do PC 2.6.0)",
        "Barra da meta dividida por conta, com o Pix a transferir em laranja",
        "Assinatura fixa: as próximas versões instalam por cima sem perder login nem lançamentos",
    ],
    "1.0.2": [
        "Corrigido de vez: texto dos campos Data e Observação na cor certa (claro no modo escuro)",
    ],
    "1.0.1": [
        "Campos Data e Observação com letra clara no modo escuro",
        "Logo com o círculo girando ao abrir o app (no lugar da tela preta)",
    ],
    "1.0.0": [
        "Tela nova: Início, Novo lançamento e Histórico",
        "Puxe a tela para baixo para atualizar",
        "Saldo atualizado na hora (em amarelo até o PC confirmar)",
        "Corrigir e excluir lançamentos pelo celular",
        "Carteira 99 nas saídas",
        "Tema claro, escuro e automático",
    ],
}
