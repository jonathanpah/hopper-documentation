"""Adaptador do Grok Build (S3 e S4). A leitura e o redator entram em U6; até lá, o histórico fica como formato não reconhecido."""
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
