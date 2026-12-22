import unittest
from datetime import date, timedelta

from ingestao.extrair import data_ibge, janelas, ler_bcb, ler_ibge


class TesteJanelas(unittest.TestCase):
    def test_cobre_tudo_sem_buraco_nem_sobreposicao(self):
        blocos = list(janelas(date(2012, 1, 1), date(2026, 12, 22)))
        self.assertEqual(blocos[0][0], date(2012, 1, 1))
        self.assertEqual(blocos[-1][1], date(2026, 12, 22))
        for (_, fim), (proximo, _) in zip(blocos, blocos[1:]):
            self.assertEqual(proximo, fim + timedelta(days=1))
        for de, ate in blocos:
            self.assertLess((ate - de).days, 3653)


class TesteDatasIbge(unittest.TestCase):
    def test_mensal(self):
        self.assertEqual(data_ibge("202603", "mensal"), date(2026, 3, 1))

    def test_trimestral_nao_e_mes(self):
        self.assertEqual(data_ibge("202603", "trimestral"), date(2026, 7, 1))

    def test_trimestre_invalido(self):
        with self.assertRaises(ValueError):
            data_ibge("202605", "trimestral")


class TesteLeitura(unittest.TestCase):
    def test_bcb_descarta_futuro_passado_e_vazio(self):
        registros = [{"data": "31/12/2011", "valor": "11"}, {"data": "22/12/2026", "valor": "13.75"},
                     {"data": "27/01/2027", "valor": "13.75"}, {"data": "02/01/2020", "valor": ""}]
        saida = list(ler_bcb(registros, date(2012, 1, 1), date(2026, 12, 22)))
        self.assertEqual(saida, [(date(2026, 12, 22), 13.75)])

    def test_ibge_ignora_marcas_sem_valor(self):
        resposta = [{"resultados": [{"series": [{"localidade": {"nome": "Goiás"},
                                                 "serie": {"202601": "101.5", "202602": "..."}}]}]}]
        saida = list(ler_ibge(resposta, "mensal", date(2012, 1, 1)))
        self.assertEqual(saida, [("Goiás", date(2026, 1, 1), 101.5)])


if __name__ == "__main__":
    unittest.main()
