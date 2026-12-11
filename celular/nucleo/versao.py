# Versão do app do celular. O buildozer.spec lê este número (version.regex),
# então o APK e o que aparece no app são sempre iguais. Suba a cada mudança.
__version__ = "1.2.0"

NOVIDADES = {
    "1.2.0": [
        "Categorias e subcategorias de saída vêm do PC (cadastrar é no PC, em Configurações)",
        "Ao lançar uma saída, escolha a subcategoria (opcional) logo abaixo da categoria",
        "Histórico mostra a saída com a subcategoria (ex.: Manutenção › Pneu)",
    ],
    "1.1.5": [
        "O app não atualiza mais sozinho: o resumo do PC só é buscado quando você puxa a tela para baixo",
        "Os lançamentos continuam indo para o PC por trás, sem girar nada e sem recarregar a tela",
        "Salvar ficou mais rápido: volta para o Início na hora e o resto é feito depois",
    ],
    "1.1.4": [
        "Pendente maior que o saldo: mostra quanto já está separado e quanto falta para completá-lo, "
        "sem valor livre negativo",
        "O saldo de cada conta passa de um ciclo para o outro (precisa do PC 2.6.4)",
        "O pendente sem data não soma mais no \"Faltam\" da meta",
    ],
    "1.1.3": [
        "O app avisa sozinho quando o dia do pagamento já passou e falta dinheiro, mesmo antes de o PC "
        "mandar o atraso (quem decide o que fazer continua sendo o PC)",
        "Se a meta foi batida e o dia do pagamento passou, avisa para abrir o PC e fechar o ciclo",
    ],
    "1.1.2": [
        "Correção: os APKs agora saem mesmo com a assinatura fixa (antes cada versão saía com uma "
        "assinatura diferente e o Android recusava instalar por cima)",
    ],
    "1.1.1": [
        "Pendente sem data: quando parte de um pagamento fica em aberto, o Início mostra o aviso do "
        "pendente e quanto do saldo está separado para ele e quanto está livre para a meta "
        "(precisa do PC 2.6.1)",
        "A barra e o \"Faltam\" contam só o que está livre para a meta",
        "APKs com nomes novos: Ganhos_App_Oficial.apk e Ganhos_App_Teste.apk",
    ],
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
