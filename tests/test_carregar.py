import unittest

from ingestao.carregar import SCHEMA
from ingestao.extrair import COLUNAS


class TesteSchema(unittest.TestCase):
    def test_schema_segue_o_csv(self):
        self.assertEqual([campo.name for campo in SCHEMA], COLUNAS)


if __name__ == "__main__":
    unittest.main()
