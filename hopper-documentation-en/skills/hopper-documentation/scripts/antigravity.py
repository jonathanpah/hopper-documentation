"""Adaptador do Antigravity (S5). A leitura e o redator entram em U7; até lá, o histórico fica como formato não reconhecido."""
N = None


def configurar(nucleo):
    global N
    N = nucleo


def ler(ident, posicao, estado):
    raise N.FormatoNaoReconhecido()


def registros_da_copia(ctx):
    raise N.FormatoNaoReconhecido()


def mensagens_da_copia(registros, ctx):
    return []
