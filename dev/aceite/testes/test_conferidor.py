"""Critérios do Anexo F para o conferidor e os casos dele, sem usar o programa. Critério congelado de U2 (SPEC.md,
Anexo F e G04).

A pasta `valida` passa em F1 a F8 e F10, e `valida-en` também, em inglês. Cada pasta `invalida-F<n>` reprova
na verificação F<n>; as demais verificações só podem reprovar por falta do mesmo objeto, e cada exceção fica em
`MESMO_OBJETO`, com o motivo. `valida-roteiro` passa em F1 a F10 com o roteiro e a conversa indicada, e a outra conversa
da pasta, que repete as mensagens do roteiro sem os itens, reprova em F9.
"""
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from apoio import CASOS, RAIZ, le

CONFERIDOR = RAIZ / "dev" / "aceite" / "conferir.py"
ROTEIRO = RAIZ / "dev" / "aceite" / "roteiro.json"
CONVERSA_DO_ROTEIRO = "5e1a9c07"
OUTRA_CONVERSA_DO_ROTEIRO = "a1b2c3d4"
D7_VALIDA = "conversas/2026-03-14-3f9c2a71/7-handoff.md"
# Reprovações extras aceitas porque faltam o mesmo objeto do defeito (Anexo F, casos do conferidor).
MESMO_OBJETO = {"invalida-F1": {"F5": "sem o documento 7 da conversa, F5 não encontra nenhum documento 7"}}


def reprovadas(saida):
    return set(re.findall(r"^(F\d+): (?:reprovada|failed)\s*$", saida, flags=re.M))


class Conferidor(unittest.TestCase):
    maxDiff = None

    def setUp(self):
        self.raiz = Path(tempfile.mkdtemp(prefix="conferidor-"))
        self.addCleanup(shutil.rmtree, str(self.raiz), True)

    def caso(self, nome):
        pasta = self.raiz / nome
        shutil.copytree(str(CASOS / "conferidor" / nome), str(pasta))
        return pasta

    def confere(self, pasta, idioma="pt-br", conversa=None):
        args = [sys.executable, str(CONFERIDOR), str(pasta), "--idioma", idioma]
        if conversa:
            args += ["--roteiro", str(ROTEIRO), "--conversa", conversa]
        return subprocess.run(args, capture_output=True, text=True, timeout=120)

    def test_casos_validos(self):
        """`valida` e `valida-en` passam em F1 a F8 e F10, com F9 fora do total; `valida-roteiro` passa em F1 a F10."""
        for nome, idioma, conversa, total in (("valida", "pt-br", None, 9), ("valida-en", "en", None, 9),
                                              ("valida-roteiro", "pt-br", CONVERSA_DO_ROTEIRO, 10)):
            with self.subTest(caso=nome):
                r = self.confere(self.caso(nome), idioma, conversa)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertEqual(reprovadas(r.stdout), set(), r.stdout)
                self.assertRegex(r.stdout, r"\b%d\b.*\b%d\b.*\b0\b" % (total, total), "total de verificações")

    def test_cada_caso_invalido_reprova_na_propria_verificacao(self):
        """Cada `invalida-F<n>` sai com código 1 e reprova em F<n>; outras reprovações só pelo mesmo objeto."""
        nomes = sorted(p.name for p in (CASOS / "conferidor").iterdir() if p.name.startswith("invalida-F"))
        self.assertEqual(sorted({re.match(r"invalida-(F\d+)", n).group(1) for n in nomes}, key=lambda f: int(f[1:])),
                         ["F%d" % n for n in range(1, 11)], "um caso inválido por verificação")
        for nome in nomes:
            with self.subTest(caso=nome):
                verificacao = re.match(r"invalida-(F\d+)", nome).group(1)
                conversa = CONVERSA_DO_ROTEIRO if verificacao == "F9" else None
                r = self.confere(self.caso(nome), conversa=conversa)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertEqual(reprovadas(r.stdout), {verificacao} | set(MESMO_OBJETO.get(nome, {})), r.stdout)

    def test_pasta_so_com_copias_deixa_F3_e_F5_fora_do_total(self):
        """R58 e R59 (marca `criterios-v3.0.0-9`): quando nenhuma conversa da pasta passou pelo redator, cada uma só
        tem o documento 2, e F3 e F5 aparecem como "não se aplica". Com 1 documento 3 sem o 7, F5 volta a reprovar."""
        pasta = self.caso("valida")
        conversa = pasta / "conversas" / "2026-03-14-3f9c2a71"
        texto3 = le(conversa / "3-conversa-simplificada.md")
        for nome in ("3-conversa-simplificada.md", "7-handoff.md"):
            (conversa / nome).unlink()
        r = self.confere(pasta)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("F3: não se aplica", r.stdout)
        self.assertIn("F5: não se aplica", r.stdout)
        self.assertRegex(r.stdout, r"\b7\b.*\b7\b.*\b0\b", "total de verificações")
        (conversa / "3-conversa-simplificada.md").write_text(texto3, encoding="utf-8")
        self.assertIn("F5: reprovada", self.confere(pasta).stdout)

    def test_F2_cabecalho_sem_comentario_reprova(self):
        r = self.confere(self.caso("invalida-F2-sem-registros"))
        self.assertIn("F2: reprovada", r.stdout)
        self.assertIn("M6 sem o comentário", r.stdout)

    def test_F5_aceita_titulo_extra_e_exige_ordem(self):
        pasta = self.caso("valida")
        d7 = pasta / D7_VALIDA
        texto = le(d7).replace("## Próximo passo", "## Detalhe adicional\n\nTexto curto.\n\n## Próximo passo")
        d7.write_text(texto, encoding="utf-8")
        self.assertEqual(self.confere(pasta).returncode, 0)
        d7.write_text(texto.replace("## Objetivo", "## Lacunas").replace("## Como retomar", "## Objetivo"),
                      encoding="utf-8")
        self.assertIn("F5: reprovada", self.confere(pasta).stdout)

    def test_F7_conta_listas_e_total_dos_documentos(self):
        pasta = self.caso("valida")
        d4 = pasta / "4-decisoes.md"
        d4.write_text(le(d4) + "\n" + " ".join(["palavra"] * 26) + ".\n", encoding="utf-8")
        self.assertIn("F7: aprovada", self.confere(pasta).stdout)
        d7 = pasta / D7_VALIDA
        d7.write_text(le(d7) + "\n- " + " ".join(["palavra"] * 45) + ".\n", encoding="utf-8")
        self.assertIn("F7: reprovada", self.confere(pasta).stdout)

    def test_F9_conversa_indicada_e_substituicao(self):
        """F9 confere a conversa indicada: a outra conversa da pasta reprova; "substituída por" um item inexistente
        reprova em F4."""
        pasta = self.caso("valida-roteiro")
        r = self.confere(pasta, conversa=OUTRA_CONVERSA_DO_ROTEIRO)
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertEqual(reprovadas(r.stdout), {"F9"}, r.stdout)
        r = self.confere(pasta, conversa="00000000")
        self.assertIn("F9: reprovada", r.stdout)
        d4 = pasta / "4-decisoes.md"
        d4.write_text(le(d4).replace("substituída por D1-5e1a9c07", "substituída por D99-5e1a9c07"),
                      encoding="utf-8")
        self.assertIn("F4: reprovada", self.confere(pasta, conversa=CONVERSA_DO_ROTEIRO).stdout)

    def test_F9_decisao_invertida_e_conversa_sem_redator(self):
        """R41 e R53 (marca `criterios-v3.0.0-11`): com o roteiro, o item D da mensagem 1 precisa registrar a decisão
        de usar a cor azul, e não a contrária, e a conversa do roteiro precisa dos documentos 3 e 7, mesmo quando outra
        conversa da pasta os tem."""
        pasta = self.caso("valida-roteiro")
        d4 = pasta / "4-decisoes.md"
        original = le(d4)
        d4.write_text(original.replace("Usar a cor azul", "Não usar a cor azul"), encoding="utf-8")
        r = self.confere(pasta, conversa=CONVERSA_DO_ROTEIRO)
        self.assertEqual(reprovadas(r.stdout), {"F9"}, r.stdout)
        d4.write_text(original, encoding="utf-8")
        conversa = next((pasta / "conversas").glob("*-" + CONVERSA_DO_ROTEIRO))
        for nome in ("3-conversa-simplificada.md", "7-handoff.md"):
            (conversa / nome).unlink()
        r = self.confere(pasta, conversa=CONVERSA_DO_ROTEIRO)
        self.assertIn("F9: reprovada", r.stdout)
        self.assertIn("7-handoff.md", r.stdout)

    def test_F9_inversao_antes_e_depois_da_cor(self):
        """R41 (marca `criterios-v3.0.0-12`): a inversão da decisão reprova em F9 antes ou depois da cor, e a negação
        que protege a decisão passa."""
        for n, (texto, passa) in enumerate((("A cor azul não será usada no painel.", False),
                                            ("Evitar a cor azul no painel.", False),
                                            ("A cor do painel não será azul.", False),
                                            ("O painel será verde em vez de azul.", False),
                                            ("Usar azul e não usar vermelho no painel.", True),
                                            ("Não mudar a decisão de usar a cor azul no painel.", True))):
            with self.subTest(texto=texto):
                pasta = self.raiz / ("roteiro-%d" % n)
                shutil.copytree(str(CASOS / "conferidor" / "valida-roteiro"), str(pasta))
                d4 = pasta / "4-decisoes.md"
                d4.write_text(le(d4).replace("Usar a cor azul no painel.", texto, 1), encoding="utf-8")
                r = self.confere(pasta, conversa=CONVERSA_DO_ROTEIRO)
                self.assertEqual(reprovadas(r.stdout), set() if passa else {"F9"}, r.stdout)

    def test_F9_inversoes_do_roteiro_nos_2_idiomas(self):
        """R41 (marcas `criterios-v3.0.0-12`, `-13` e `-14`, com D10 da revisão da 3.3.2): as inversões do roteiro
        nos 2 idiomas, nas 2 direções da negação, com a decisão lida por frases e orações."""
        sys.path.insert(0, str(RAIZ / "dev" / "aceite"))
        import conferir
        regra = json.loads(le(ROTEIRO))["assercoes"]["documento_4"]
        casos = {"pt-br": (("Decidimos usar a cor azul no painel.", True), ("Não mudar a decisão de usar azul.", True),
                           ("Sem mudar o padrão, usar azul.", True), ("Usar azul; não usar vermelho.", True),
                           ("Usar azul e não usar vermelho no painel.", True), ("Não usar vermelho, usar azul.", True),
                           ("A cor azul não será usada.", False), ("A cor do painel não será azul.", False),
                           ("Decidimos não usar azul.", False), ("Deixar de usar azul.", False), ("Painel sem azul.", False),
                           ("Azul descartado.", False), ("O painel será verde em vez de azul.", False),
                           ("Não usar vermelho e azul.", False), ("Azul (rejeitado).", False),
                           ("Não usar vermelho. Azul.", True), ("O painel será verde, não azul.", False),
                           ("Vermelho descartado. Usar azul.", True), ("Azul: descartado.", False)),
                 "en": (("Use blue in the panel.", True), ("Do not change the decision to use blue.", True),
                        ("Without changing the default, use blue.", True), ("Use blue and do not use red.", True),
                        ("Do not use red, use blue.", True), ("Blue will not be used.", False),
                        ("The panel will not be blue.", False), ("We decided not to use blue.", False),
                        ("Avoid blue.", False), ("No blue in the panel.", False), ("Blue was rejected.", False),
                        ("The panel will be blue no longer.", False), ("The panel will be green instead of blue.", False),
                        ("Do not use red and blue.", False), ("Blue (rejected).", False),
                        ("Do not use red. Blue.", True), ("The panel will be green, not blue.", False),
                        ("Red was rejected. Use blue.", True), ("Blue: rejected.", False))}
        for idioma, lista in casos.items():
            conferencia = conferir.Conferencia.__new__(conferir.Conferencia)
            conferencia.idioma = idioma
            for texto, passa in lista:
                with self.subTest(idioma=idioma, texto=texto):
                    self.assertIs(conferencia.sentido_esperado(texto, regra), passa)

    def test_F4_origem_e_situacao_por_inteiro(self):
        """R35, R40 e Anexo E (marcas `criterios-v3.0.0-11` e `-12`): uma origem sem mensagem, com faixa invertida, com
        2 códigos ou com o próprio item, um intervalo fora da forma, uma situação sem o identificador que o prefixo pede
        e a substituição pelo próprio item reprovam em F4."""
        for n, troca in enumerate((("vigente", "revogada em ontem"), ("Origem: M1-3f9c2a71", "Origem: xyz"),
                                   ("Origem: M1-3f9c2a71", "Origem: D1-3f9c2a71"),
                                   ("Origem: M1-3f9c2a71", "Origem: M6-3f9c2a71 a M1-3f9c2a71"),
                                   ("Origem: M1-3f9c2a71", "Origem: M1-3f9c2a71 a M2-00000000"),
                                   ("Origem: M1-3f9c2a71", "Origem: M1-3f9c2a71, D1-3f9c2a71"),
                                   ("rodada: M1-3f9c2a71 a M6-3f9c2a71", "rodada: ontem"),
                                   ("rodada: M1-3f9c2a71 a M6-3f9c2a71", "rodada: M6-3f9c2a71 a M1-3f9c2a71"),
                                   ("vigente", "substituída por D1-3f9c2a71"))):
            with self.subTest(troca=troca):
                pasta = self.raiz / ("valida-%d" % n)
                shutil.copytree(str(CASOS / "conferidor" / "valida"), str(pasta))
                d4 = pasta / "4-decisoes.md"
                self.assertIn(troca[0], le(d4))
                d4.write_text(le(d4).replace(troca[0], troca[1], 1), encoding="utf-8")
                self.assertIn("F4: reprovada", self.confere(pasta).stdout)


if __name__ == "__main__":
    unittest.main()
