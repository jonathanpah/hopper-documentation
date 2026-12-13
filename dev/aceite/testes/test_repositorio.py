"""Testes de aceite T54 e T55 (inventário e dados reais no repositório). Critério congelado de U2 (SPEC.md, seção 5.6
e Anexo C).

T54 compara os arquivos versionados com o inventário do Anexo C e ignora `execucao/**` em branches diferentes da
`main`. T55 procura em todos os arquivos versionados, inclusive nos bancos SQLite dos casos, os padrões proibidos do
Anexo C: e-mail fora de `example.com` e `example.org`, IPv4 fora de `127.0.0.1` e `0.0.0.0`, caminho `/Users/<nome>` ou
`/home/<nome>` com nome diferente de `user` e qualquer valor que a ocultação de R23 trocaria, pela cópia da ocultação
em `ocultacao_de_referencia.py`. As mensagens de falha trazem o arquivo, a linha e o tipo do padrão, nunca o valor,
para que um dado real não vá para o registro da verificação do GitHub.

O próprio teste fica fora da busca: este arquivo e `ocultacao_de_referencia.py`, que só T55 usa. Os casos B2 ficam
fora, e o valor sintético `Pl4nt@d4#2026` é aceito em `dev/aceite/casos/**` e `dev/aceite/roteiro.json`. No `SPEC.md`, a busca
cobre só e-mail, IP e caminhos.

Desde a marca `criterios-v3.0.0-11`, T55 também procura no texto inteiro de cada arquivo, e não só linha a linha, os
formatos de segredo que a ocultação do programa ganhou depois da 2.1.0 (chaves do GitLab, do Slack, do Stripe, do
Hugging Face e do npm, webhook do Slack, endereço com senha sem usuário e chave privada em várias linhas), por padrões
escritos aqui, sem importar o programa (G04). T54 também exige cada arquivo do inventário que não termina em `**`.

Prova de G04 em U2: copiar o repositório para uma pasta temporária, acrescentar 1 arquivo versionado com cada padrão
proibido e rodar este teste na cópia; T55 reprova com os 4 tipos.
"""
import fnmatch
import ipaddress
import os
import re
import sqlite3
import subprocess
import unittest
from pathlib import Path

import ocultacao_de_referencia
from apoio import RAIZ

PACOTE = "hopper-documentation"
INVENTARIO_RAIZ = """
.agents/plugins/marketplace.json
.github/CODE_OF_CONDUCT.md
.github/CONTRIBUTING.md
.github/ISSUE_TEMPLATE/bug-report.yml
.github/ISSUE_TEMPLATE/change-proposal.yml
.github/SECURITY.md
.github/pull_request_template.md
.github/workflows/verificar.yml
.gitignore
AGENTS.md
CHANGELOG.md
LICENSE
README.md
dev/SPEC.md
dev/aceite/MANIFESTO.sha256
dev/aceite/ambiente-u1.json
dev/aceite/avaliacoes.py
dev/aceite/conferir.py
dev/aceite/roteiro.json
dev/aceite/volume.py
dev/aceite/avaliacoes/**
dev/aceite/casos/**
dev/aceite/testes/**
dev/tests/**
docs/README.pt-br.md
docs/index.md
""".split()
INVENTARIO_PACOTE = """
.agents/plugins/marketplace.json
.antigravity-plugin/plugin.json
.claude-plugin/marketplace.json
.claude-plugin/plugin.json
.codex-plugin/plugin.json
.cursor-plugin/plugin.json
hooks.json
hooks/claude-code.json
hooks/codex.json
hooks/grok-build-editor.json
LICENSE
skills/hopper-documentation/LICENSE
skills/hopper-documentation/SKILL.md
skills/hopper-documentation/agents/openai.yaml
skills/hopper-documentation/modelos.md
skills/hopper-documentation/regras-de-escrita.md
skills/hopper-documentation/templates.md
skills/hopper-documentation/writing-rules.md
skills/hopper-documentation/scripts/hopper_documentation.py
skills/hopper-documentation/scripts/claude_code.py
skills/hopper-documentation/scripts/codex.py
skills/hopper-documentation/scripts/grok_build.py
skills/hopper-documentation/scripts/antigravity.py
""".split()
INVENTARIO = INVENTARIO_RAIZ + [PACOTE + "/" + p for p in INVENTARIO_PACOTE]

TESTE_T55 = ("dev/aceite/testes/test_repositorio.py", "dev/aceite/testes/ocultacao_de_referencia.py")
VALOR_SINTETICO = "Pl4nt@d4#2026"
DOMINIOS_DE_EXEMPLO = ("example.com", "example.org")
IPS_ACEITOS = ("127.0.0.1", "0.0.0.0")
EMAIL = re.compile(r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@((?:[A-Za-z0-9-]+\.)+[A-Za-z]{2,})(?![A-Za-z0-9-])")
IPV4 = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.])")
CAMINHO = re.compile(r"(?<![A-Za-z0-9_.-])/(?:Users|home)/([A-Za-z0-9._-]+)")
# Formatos de segredo procurados no texto inteiro (marcas `criterios-v3.0.0-11` e `-12`), com os mesmos tamanhos mínimos
# que a ocultação de R23 usa: 8 caracteres depois do prefixo, 30 no Hugging Face e 36 no npm, qualquer corpo depois do
# início de uma chave privada e 1 caractere de senha em um endereço. O prefixo vale também logo depois de uma quebra de
# linha escrita como `\n`, `\r` ou `\t`, como em um texto JSON.
SEGREDOS_NO_TEXTO_INTEIRO = [
    re.compile(r"(?i)(?:(?<![A-Za-z0-9])|(?<=\\[nrt]))(?:glpat|rk_live|rk_test|xapp|xox[baprs]|ghp|github_pat|sk)[-_][A-Za-z0-9_-]{8,}"),
    re.compile(r"(?i)(?:(?<![A-Za-z0-9])|(?<=\\[nrt]))(?:hf_[A-Za-z0-9]{30,}|npm_[A-Za-z0-9]{36,})"),
    re.compile(r"(?i)hooks\.slack\.com/(?:services|workflows|triggers)/[A-Za-z0-9_-]+"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY(?: BLOCK)?-----\s*[A-Za-z0-9+/=]"),
    re.compile(r"(?i)(?<![a-z0-9+.-])[a-z][a-z0-9+.-]*://[^\s:/@]*:[^\s@/]+@"),
]


def arquivos_versionados(raiz=RAIZ):
    saida = subprocess.run(["git", "ls-files", "-z"], cwd=str(raiz), capture_output=True, check=True).stdout
    return [c for c in saida.decode("utf-8").split("\0") if c]


def branch_atual(raiz=RAIZ):
    return (os.environ.get("GITHUB_HEAD_REF") or os.environ.get("GITHUB_REF_NAME")
            or subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=str(raiz), capture_output=True,
                              text=True).stdout.strip())


def no_inventario(caminho):
    for p in INVENTARIO:
        if p.endswith("/**"):
            if caminho.startswith(p[:-2]):
                return True
        elif fnmatch.fnmatchcase(caminho, p):
            return True
    return False


def dominio_de_exemplo(dominio):
    dominio = dominio.lower()
    return any(dominio == d or dominio.endswith("." + d) for d in DOMINIOS_DE_EXEMPLO)


def ip_proibido(texto):
    try:
        ipaddress.IPv4Address(texto)
    except ValueError:
        return False
    return texto not in IPS_ACEITOS


def achados_de_padroes(texto):
    """(linha, tipo) de cada e-mail, IP e caminho proibido."""
    achados = []
    for numero, linha in enumerate(texto.splitlines(), 1):
        if any(not dominio_de_exemplo(m.group(1)) for m in EMAIL.finditer(linha)):
            achados.append((numero, "e-mail"))
        if any(ip_proibido(m.group(0)) for m in IPV4.finditer(linha)):
            achados.append((numero, "endereço IP"))
        if any(m.group(1) != "user" for m in CAMINHO.finditer(linha)):
            achados.append((numero, "caminho com nome de usuário"))
    return achados


def achados_de_ocultacao(texto):
    """(linha, tipo) de cada linha que a ocultação de R23 trocaria. O marcador em inglês vale como o marcador em
    português, porque os 2 marcam um valor já ocultado. Os formatos novos são procurados no texto inteiro, porque um
    segredo pode ocupar várias linhas."""
    achados = []
    for numero, linha in enumerate(texto.replace("[hidden]", "[oculto]").splitlines(), 1):
        if ocultacao_de_referencia.ocultar(linha) != ocultacao_de_referencia.printable(linha):
            achados.append((numero, "valor que a ocultação trocaria"))
    for padrao in SEGREDOS_NO_TEXTO_INTEIRO:
        for m in padrao.finditer(texto):
            achados.append((texto.count("\n", 0, m.start()) + 1, "valor que a ocultação trocaria"))
    return achados


def textos_do_banco(caminho):
    """Valores de texto de todas as tabelas de um banco SQLite."""
    textos = []
    banco = sqlite3.connect("file:%s?mode=ro" % caminho, uri=True)
    try:
        tabelas = [t for (t,) in banco.execute("select name from sqlite_master where type = 'table'")]
        for tabela in tabelas:
            for linha in banco.execute('select * from "%s"' % tabela.replace('"', '""')):
                for valor in linha:
                    if isinstance(valor, bytes):
                        valor = valor.decode("utf-8", "replace")
                    if isinstance(valor, str):
                        textos.append(valor)
    finally:
        banco.close()
    return textos


def achados_do_arquivo(raiz, caminho):
    """Achados de T55 em 1 arquivo versionado, já com as exceções do Anexo C."""
    if caminho in TESTE_T55 or caminho.startswith("dev/aceite/casos/b2/"):
        return []
    dados = (Path(raiz) / caminho).read_bytes()
    sintetico_aceito = caminho.startswith("dev/aceite/casos/") or caminho == "dev/aceite/roteiro.json"
    so_padroes = caminho == "dev/SPEC.md"
    textos = []
    if dados.startswith(b"SQLite format 3\x00"):
        # Os valores das tabelas e os bytes do arquivo, que guardam também registros apagados.
        textos = [(None, t) for t in textos_do_banco(Path(raiz) / caminho)]
        textos.append(("bytes", dados.decode("utf-8", "replace")))
    else:
        try:
            textos = [(None, dados.decode("utf-8"))]
        except UnicodeDecodeError:
            textos = [("bytes", dados.decode("latin-1"))]
    achados = []
    for origem, texto in textos:
        if sintetico_aceito:
            texto = texto.replace(VALOR_SINTETICO, "[oculto]")
        encontrados = achados_de_padroes(texto)
        if not so_padroes and origem is None:
            encontrados += achados_de_ocultacao(texto)
        if origem == "bytes" or (origem is None and len(textos) > 1):
            encontrados = [(None, tipo) for _, tipo in encontrados]
        achados += encontrados
    return sorted({(caminho, linha or 0, tipo) for linha, tipo in achados})


class Repositorio(unittest.TestCase):
    maxDiff = None

    def test_R54_inventario_da_main(self):
        """T54: os arquivos versionados são só os do inventário do Anexo C; `execucao/**` vale fora da `main`."""
        fora_da_main = branch_atual() != "main"
        versionados = arquivos_versionados()
        indevidos = [c for c in versionados
                     if not no_inventario(c) and not (fora_da_main and c.startswith("execucao/"))]
        self.assertEqual(indevidos, [], "R54: arquivos fora do inventário do Anexo C")
        # O inventário também é completo: cada arquivo sem `**` existe, e as pastas de testes têm testes (C17).
        faltam = [p for p in INVENTARIO if not p.endswith("/**") and p not in versionados]
        self.assertEqual(faltam, [], "R54: arquivos do inventário do Anexo C ausentes")
        for pasta in ("dev/tests/test_", "dev/aceite/testes/test_"):
            self.assertTrue(any(c.startswith(pasta) and c.endswith(".py") for c in versionados),
                            "R54: sem testes em " + pasta.rsplit("/", 1)[0])

    def test_R55_formatos_do_texto_inteiro_em_casos_comuns(self):
        """T55 (marca `criterios-v3.0.0-12`): os formatos procurados no texto inteiro acham o valor que a ocultação de R23
        troca e deixam o texto que só cita o formato, com o resultado esperado escrito à mão em cada caso. Os valores são
        montados na hora, para este arquivo não guardar um valor que pareça real."""
        corpo = "QUJD" + "REVG"
        casos = [
            ("-----BEGIN " + "PRIVATE KEY-----\nQ\n-----END PRIVATE KEY-----", True),
            ("redis://:" + "x" + "@cache.example.com", True),
            ("postgres://usuario:" + "s" + "@db.example.com/base", True),
            ("sk" + "-" + corpo, True),
            ("glpat" + "-" + corpo, True),
            ("xoxb" + "-" + corpo, True),
            ("hf_" + corpo * 4, True),
            ("npm_" + corpo * 5, True),
            ("https://hooks.slack.com/services/" + "T0" + corpo, True),
            ("a chave começa com `sk-` e o token com `xoxb-`", False),
            ("redis://cache.example.com:6379/0", False),
            ("https://hooks.slack.com/services/", False),
            ("-----BEGIN " + "PRIVATE KEY----- ...", False),
            ("sk" + "-" + "abc", False),
            ("linha\\n" + "glpat" + "-" + corpo, True),
            ("um" + "sk" + "-" + corpo, False),
        ]
        for texto, acha in casos:
            with self.subTest(texto=texto[:30]):
                self.assertIs(any(p.search(texto) for p in SEGREDOS_NO_TEXTO_INTEIRO), acha)

    def test_R55_sem_dados_reais_nos_arquivos_versionados(self):
        """T55: nenhum arquivo versionado tem e-mail, IP, caminho com nome de usuário real ou valor que a ocultação de
        R23 trocaria, com as exceções do Anexo C."""
        arquivos = arquivos_versionados()
        self.assertTrue(arquivos, "R55: nenhum arquivo versionado")
        achados = []
        for caminho in arquivos:
            if (RAIZ / caminho).is_file():
                achados += achados_do_arquivo(RAIZ, caminho)
        self.assertEqual(["%s:%s: %s" % a for a in achados], [], "R55: padrões proibidos do Anexo C")


if __name__ == "__main__":
    unittest.main()
