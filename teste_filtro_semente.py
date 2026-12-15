import threading
import unittest
from unittest.mock import patch

import descoberta as d


class Ctx:
    def rel(self, s=None):
        return 0

    def ev(self, *args):
        pass


class Jev:
    def ask(self, state, questions):
        return {"fit": {"noul": 0.8}}


def vaga(titulo, fonte, n):
    return {"title": titulo, "company": f"Empresa {n}", "location": "Cidade", "url": f"https://exemplo/{n}",
            "snippet": "", "source": fonte, "new_source": False, "rank": n}


class FiltroSementeTest(unittest.TestCase):
    def setUp(self):
        self.patches = [
            patch.object(d, "local_check", return_value=(True, True)),
            patch.object(d, "area_hit", side_effect=lambda titulo, stems: "AREA" in titulo),
            patch.object(d, "pre_filtro", return_value=None),
            patch.object(d, "abaixo_do_patamar", return_value=False),
            patch.object(d, "SYN_FIT_2A", False),
            patch.object(d, "JEV_FILA", True),
            patch.object(d, "JEV_PAR", 1),
        ]
        for p in self.patches:
            p.start()
            self.addCleanup(p.stop)

    def stream(self, filtro, prioridade=True):
        with patch.object(d, "USE_PRIORIDADE_AREA", prioridade), patch.object(d, "SEMENTE_FILTRO_TITULO", filtro):
            st = d.E7Stream(Ctx(), {"area": "AREA", "nivel": "", "modo": "PRESENCIAL", "local": "Cidade"}, Jev())
        st.set_sementes({"seed.example"})
        self.addCleanup(st.finish)
        return st

    def test_flag_desligada_ou_sem_prioridade_mantem_comportamento(self):
        for filtro, prioridade in ((None, True), ("estrito", False)):
            with self.subTest(filtro=filtro, prioridade=prioridade):
                st = self.stream(filtro, prioridade)
                jobs = [vaga(f"Cargo {n}", "seed.example", n) for n in range(3)]
                st.add(jobs)
                st.drain()
                self.assertTrue(all(j.get("fit") == 0.8 for j in jobs))
                self.assertEqual(st.backlog, [])

    def test_estrito_e_genericos_filtram_somente_sementes(self):
        for modo, generico_admitido in (("estrito", False), ("genericos", True)):
            with self.subTest(modo=modo):
                st = self.stream(modo)
                area = vaga("AREA", "seed.example", 1)
                generica = vaga("Auxiliar de escritorio", "seed.example", 2)
                outra = vaga("Motorista", "seed.example", 3)
                nao_semente = vaga("Motorista", "outra.example", 4)
                st.add([area, generica, outra, nao_semente])
                st.drain()
                self.assertEqual(area.get("fit"), 0.8)
                self.assertEqual(nao_semente.get("fit"), 0.8)
                self.assertEqual(generica.get("fit") == 0.8, generico_admitido)
                for j in ([outra] if generico_admitido else [generica, outra]):
                    self.assertIn(j, st.backlog)
                    self.assertEqual(j.get("nao_classificada"), "filtro_titulo_semente")
                    self.assertFalse(j.get("bloqueada_fase2"))

    def test_fase2_recupera_filtradas_sem_ultrapassar_teto(self):
        st = self.stream("estrito")
        area = [vaga(f"AREA {n}", "seed.example", n) for n in range(3)]
        filtradas = [vaga(f"Cargo {n}", "seed.example", n) for n in range(3, 12)]
        st.add(area + filtradas)
        st.drain()
        self.assertEqual(st.semente_jev_count["seed.example"], 3)
        self.assertTrue(all(not j.get("bloqueada_fase2") for j in filtradas))
        st.cap = st.sel + 20
        st.area_tokens = {"area"}
        self.assertEqual(st.requeue(), 7)
        st.drain()
        self.assertEqual(st.semente_jev_count["seed.example"], 10)
        self.assertEqual(sum(j.get("fit") is not None for j in area + filtradas), 10)
        bloqueadas = [j for j in filtradas if j.get("bloqueada_fase2")]
        self.assertEqual(len(bloqueadas), 2)
        self.assertTrue(all(j in st.backlog and j.get("nao_classificada") == "teto_semente" for j in bloqueadas))

    def test_trocada_e_reenfileirada_nao_consume_cota_duas_vezes(self):
        st = self.stream("estrito")
        iniciou, libera = threading.Event(), threading.Event()
        self.addCleanup(libera.set)
        st.jev.ask = lambda state, questions: (iniciou.set(), libera.wait(5), {"fit": {"noul": 0.8}})[2]
        st.cap = 2
        st.add([vaga("AREA em trabalho", "outra.example", 1)])
        self.assertTrue(iniciou.wait(5))
        semente = vaga("AREA semente", "seed.example", 10)
        st.add([semente])
        st.add([vaga("AREA melhor", "outra.example", 0)])
        self.assertTrue(semente.get("trocada_por_prioridade"))
        self.assertEqual(st.semente_jev_count["seed.example"], 1)
        libera.set()
        st.drain()
        st.cap = 3
        self.assertEqual(st.requeue(), 1)
        st.drain()
        self.assertEqual(semente.get("fit"), 0.8)
        self.assertEqual(st.semente_jev_count["seed.example"], 1)

    def test_fase2_limita_sementes_recusadas_pelo_teto_global(self):
        st = self.stream("estrito")
        st.cap = 3
        st.add([vaga(f"AREA {n}", "seed.example", n) for n in range(3)])
        st.drain()
        recusadas = [vaga(f"AREA {n}", "seed.example", n) for n in range(3, 13)]
        st.add(recusadas)
        self.assertTrue(all(j.get("nao_classificada") == "teto" for j in recusadas))
        st.cap = 20
        st.area_tokens = {"area"}
        self.assertEqual(st.requeue(), 7)
        st.drain()
        self.assertEqual(st.semente_jev_count["seed.example"], 10)
        self.assertEqual(sum(j.get("fit") is not None for j in recusadas), 7)
        self.assertEqual(sum(bool(j.get("bloqueada_fase2")) for j in recusadas), 3)


if __name__ == "__main__":
    unittest.main()
