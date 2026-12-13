"""Roda o programa do pacote em teste com as trocas dos testes (C31). O programa não lê nenhuma destas variáveis: este
arquivo carrega o programa como módulo, troca as constantes e chama `main`, como faria o gatilho.

- `HOPPER_DOCUMENTATION_PACOTE`: pasta do pacote em teste, com padrão `hopper-documentation`.
- `HOPPER_DOCUMENTATION_ESCALA_DE_TEMPO`: número, padrão 1, que multiplica todas as esperas e tempos-limite.
- `HOPPER_DOCUMENTATION_LIMITE_DA_PARTE` e `HOPPER_DOCUMENTATION_ORCAMENTO`: caracteres, para os limites de R43.
- `HOPPER_DOCUMENTATION_INTERROMPER_EM`: `meio-da-copia`, `depois-da-copia`, `depois-do-diario`, `meio-da-gravacao` ou
  `antes-do-indice`. O programa sai com código 1 nessa etapa, como se o processo tivesse sido encerrado ali.

A verificação que o gatilho inicia passa de novo por este arquivo, porque o gatilho chama o mesmo caminho com que foi
chamado.
"""
import importlib.util
import os
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]
PROGRAMA_REL = Path("skills") / "hopper-documentation" / "scripts" / "hopper_documentation.py"


def numero(nome, padrao):
    try:
        valor = float(os.environ.get(nome, padrao))
    except ValueError:
        return padrao
    return valor if valor >= 0 and valor != float("inf") else padrao


def inteiro(nome):
    try:
        valor = int(os.environ.get(nome, ""))
    except ValueError:
        return None
    return valor if valor > 0 else None


def sair(etapa):
    sys.stderr.write("interrompido em %s\n" % etapa)
    sys.stderr.flush()
    os._exit(1)


def depois(nucleo, nome, condicao=lambda *_: True):
    """Troca a função `nome` do programa por uma que a chama e sai quando a condição vale."""
    original = getattr(nucleo, nome)

    def trocada(*args, **kw):
        valor = original(*args, **kw)
        if condicao(*args, **kw):
            sair(os.environ["HOPPER_DOCUMENTATION_INTERROMPER_EM"])
        return valor

    setattr(nucleo, nome, trocada)


def interromper(nucleo, etapa):
    if etapa == "depois-da-copia":
        depois(nucleo, "copiar")
    elif etapa == "depois-do-diario":
        depois(nucleo, "gravar_atomico", lambda caminho, _: Path(caminho).parent.name == "diarios")
    elif etapa == "meio-da-gravacao":
        depois(nucleo, "gravar_documento_3")
    elif etapa == "antes-do-indice":
        # A rodada para com os documentos 3 a 7 e a linha final gravados, antes de reescrever o documento 1.
        nucleo.gravar_documento_1 = lambda *args, **kw: sair(etapa)
    elif etapa == "meio-da-copia":
        # O documento 2 fica gravado só com a 1ª mensagem nova da cópia.
        documento2, acrescentar = nucleo.Documento2, nucleo.acrescentar_bloco
        abertos = []

        class Documento2(documento2):
            def __init__(self, caminho):
                abertos.append(caminho)
                super().__init__(caminho)

        def acrescentar_bloco(texto, bloco):
            texto = acrescentar(texto, bloco)
            nucleo.gravar_atomico(abertos[-1], texto)
            sair(etapa)

        nucleo.Documento2, nucleo.acrescentar_bloco = Documento2, acrescentar_bloco


def preparar_adaptadores(nucleo, escala):
    """Escala os prazos dos adaptadores quando o programa os carrega, para o gatilho não pagar a importação."""
    carregar_adaptador, prontos = nucleo.carregar_adaptador, set()

    def carregar(superficie):
        modulo = carregar_adaptador(superficie)
        if modulo.__name__ not in prontos:
            prontos.add(modulo.__name__)
            if modulo.__name__ == "codex":
                # Os prazos do app-server têm piso, porque a partida do simulado leva segundos em máquina lenta.
                modulo.PRAZO_DA_PARTIDA = max(10.0, modulo.PRAZO_DA_PARTIDA * escala)
                modulo.PRAZO_DO_PEDIDO = max(3.0, modulo.PRAZO_DO_PEDIDO * escala)
                modulo.PRAZO_DO_FIM = max(1.0, modulo.PRAZO_DO_FIM * escala)
            elif modulo.__name__ == "grok_build":
                modulo.TEMPO_DA_TRAVA *= escala
        return modulo

    nucleo.carregar_adaptador = carregar


def preparar(nucleo):
    """Aplica as trocas das variáveis ao programa já carregado."""
    escala = numero("HOPPER_DOCUMENTATION_ESCALA_DE_TEMPO", 1.0)
    for nome in ("ESPERA_DA_TRAVA", "ESPERA_DO_HISTORICO", "HISTORICO_PARADO", "PAUSA_DEPOIS_DE_FALHA"):
        setattr(nucleo, nome, getattr(nucleo, nome) * escala)
    nucleo.PAUSA_DA_TRAVA = max(0.005, min(nucleo.PAUSA_DA_TRAVA * escala, nucleo.PAUSA_DA_TRAVA))
    nucleo.PAUSA_DO_HISTORICO = max(0.005, nucleo.PAUSA_DO_HISTORICO * escala)
    nucleo.TEMPO_DO_REDATOR = nucleo.TEMPO_DO_REDATOR * escala or None
    preparar_adaptadores(nucleo, escala)
    orcamento = inteiro("HOPPER_DOCUMENTATION_ORCAMENTO")
    if orcamento:
        nucleo.ORCAMENTOS = {fabricante: orcamento for fabricante in nucleo.ORCAMENTOS}
    nucleo.LIMITE_DA_PARTE = inteiro("HOPPER_DOCUMENTATION_LIMITE_DA_PARTE") or nucleo.LIMITE_DA_PARTE
    etapa = os.environ.get("HOPPER_DOCUMENTATION_INTERROMPER_EM")
    if etapa:
        interromper(nucleo, etapa)


def carregar():
    pacote = Path(os.environ.get("HOPPER_DOCUMENTATION_PACOTE", "hopper-documentation"))
    programa = (pacote if pacote.is_absolute() else RAIZ / pacote) / PROGRAMA_REL
    especificacao = importlib.util.spec_from_file_location("hopper_documentation", str(programa))
    nucleo = importlib.util.module_from_spec(especificacao)
    sys.modules["hopper_documentation"] = nucleo
    especificacao.loader.exec_module(nucleo)
    return nucleo


if __name__ == "__main__":
    sys.dont_write_bytecode = True
    NUCLEO = carregar()
    preparar(NUCLEO)
    sys.exit(NUCLEO.main(sys.argv[1:]))
