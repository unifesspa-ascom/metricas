"""CODEOWNERS: sintaxe, cobertura das áreas sensíveis e proteção do próprio arquivo."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ARQUIVO = ROOT / ".github" / "CODEOWNERS"
OBRIGATORIOS = {"/.github/", "/.github/CODEOWNERS", "/scripts/", "/sincronizacao/",
                "/institucional/", "/historico/interface/", "/tests/"}


def linhas():
    for bruta in ARQUIVO.read_text(encoding="utf-8").splitlines():
        texto = bruta.split("#", 1)[0].strip()
        if texto:
            yield texto.split()


class Codeowners(unittest.TestCase):
    def test_cobertura_e_proprio_arquivo(self):
        padroes = {p[0] for p in linhas()}
        self.assertFalse(OBRIGATORIOS - padroes, OBRIGATORIOS - padroes)

    def test_formato_dos_responsaveis(self):
        for partes in linhas():
            self.assertGreaterEqual(len(partes), 2, partes)
            for dono in partes[1:]:
                self.assertRegex(dono, r"^@[A-Za-z0-9][A-Za-z0-9-]*(/[A-Za-z0-9._-]+)?$")

    def test_caminhos_existem(self):
        for partes in linhas():
            alvo = ROOT / partes[0].lstrip("/")
            self.assertTrue(alvo.exists(), partes[0])

    def test_dados_nao_listados(self):
        for partes in linhas():
            self.assertFalse(re.match(r"^/(dados|historico/data)", partes[0]), partes[0])


if __name__ == "__main__":
    unittest.main()
