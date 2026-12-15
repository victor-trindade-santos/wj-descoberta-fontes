import datetime
import json
import os
import tempfile
import unittest
from unittest.mock import patch

import descoberta as d
import rastreio_empresas as r
from teste_filtro_semente import Ctx as CtxStub, Jev, vaga

PROF = {"area": "Administração", "nivel": "junior", "modo": "PRESENCIAL_OU_HIBRIDO", "uf": "CE", "cidade": "Fortaleza", "local": "Fortaleza - CE"}
AGORA = datetime.datetime(2026, 12, 15, 12, 0)


def empresa(slug, vagas, area="administracao", uf="CE", ats="pandape", remotas=None):
    return {"ats": ats, "slug": slug, "nome": slug, "vagas_total": vagas, "por_area_uf": {f"{area}|{uf}": {"vagas": vagas, "titulos": []}},
            "remotas_por_area": remotas or {}}


class CadastroEntriesTest(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(__file__)))
        self.addCleanup(td.cleanup)
        self.dir = td.name

    def arquivo(self, empresas, atualizado="2026-12-14T02:00:00"):
        p = os.path.join(self.dir, "empresas_ats.json")
        with open(p, "w", encoding="utf-8") as fh:
            json.dump({"versao": 1, "atualizado": atualizado, "empresas": empresas}, fh)
        return p

    def test_presencial_usa_area_e_uf_mais_vagas_primeiro_e_exclui_aprendidas(self):
        p = self.arquivo({"pandape:a": empresa("a", 3), "pandape:b": empresa("b", 9), "pandape:c": empresa("c", 5),
                          "pandape:d": empresa("d", 7, uf="SP"), "pandape:e": empresa("e", 4, area="enfermagem")})
        self.assertEqual(list(d.cadastro_entries(PROF, n=2, path=p, agora=AGORA)), ["b.pandape.infojobs.com.br", "c.pandape.infojobs.com.br"])
        self.assertEqual(list(d.cadastro_entries(PROF, excluir={"b.pandape.infojobs.com.br"}, n=2, path=p, agora=AGORA)),
                         ["c.pandape.infojobs.com.br", "a.pandape.infojobs.com.br"])

    def test_remoto_usa_remotas_por_area(self):
        p = self.arquivo({"greenhouse:x": empresa("x", 1, ats="greenhouse", remotas={"administracao": 4}), "greenhouse:y": empresa("y", 8, ats="greenhouse")})
        prof = dict(PROF, modo="REMOTO", uf=None)
        self.assertEqual(list(d.cadastro_entries(prof, path=p, agora=AGORA)), ["boards.greenhouse.io/x"])

    def test_arquivo_ausente_invalido_ou_velho_e_ignorado(self):
        self.assertEqual(d.cadastro_entries(PROF, path="nao_existe.json", agora=AGORA), {})
        p = self.arquivo({"pandape:a": empresa("a", 3)}, atualizado="2026-12-01T00:00:00")
        self.assertEqual(d.cadastro_entries(PROF, path=p, agora=AGORA), {})
        with open(p, "w") as fh: fh.write("{")
        self.assertEqual(d.cadastro_entries(PROF, path=p, agora=AGORA), {})


class CadastroMotorTest(unittest.TestCase):
    def setUp(self):
        for p in (patch.object(d, "local_check", return_value=(True, True)), patch.object(d, "pre_filtro", return_value=None),
                  patch.object(d, "area_hit", side_effect=lambda titulo, stems: "AREA" in titulo),
                  patch.object(d, "abaixo_do_patamar", return_value=False), patch.object(d, "SYN_FIT_2A", False),
                  patch.object(d, "JEV_FILA", True), patch.object(d, "JEV_PAR", 1)):
            p.start()
            self.addCleanup(p.stop)

    def stream(self, cadastro):
        with patch.object(d, "USE_CADASTRO", cadastro):
            st = d.E7Stream(CtxStub(), {"area": "AREA", "nivel": "", "modo": "PRESENCIAL", "local": "Cidade"}, Jev())
        st.set_sementes(set(), {"emp.example"})
        self.addCleanup(st.finish)
        return st

    def test_cadastro_limita_a_10_e_filtra_por_titulo_estrito(self):
        st = self.stream(True)
        jobs = [vaga(f"AREA {n}", "emp.example", n) for n in range(14)] + [vaga(f"Cargo {n}", "emp.example", 100 + n) for n in range(5)]
        st.add(jobs)
        st.drain()
        self.assertEqual(sum(j.get("fit") is not None for j in jobs), 10)
        self.assertTrue(all(j.get("fit") is None for j in jobs[14:]))

    def test_filtro_estrito_vale_so_para_a_fonte_do_cadastro_nao_para_as_sementes(self):
        with patch.object(d, "USE_CADASTRO", True), patch.object(d, "USE_PRIORIDADE_AREA", True):
            st = d.E7Stream(CtxStub(), {"area": "AREA", "nivel": "", "modo": "PRESENCIAL", "local": "Cidade"}, Jev())
        st.set_sementes({"semente.example"}, {"cad.example"})
        self.addCleanup(st.finish)
        sem = [vaga(f"Cargo {n}", "semente.example", n) for n in range(5)]
        cad = [vaga(f"Cargo {n}", "cad.example", 50 + n) for n in range(5)]
        st.add(sem + cad)
        st.drain()
        self.assertTrue(all(j.get("fit") is not None for j in sem))
        self.assertTrue(all(j.get("fit") is None and j.get("nao_classificada") == "filtro_titulo_semente" for j in cad))

    def test_sem_cadastro_a_fonte_nao_e_limitada(self):
        st = self.stream(False)
        jobs = [vaga(f"Cargo {n}", "emp.example", n) for n in range(14)]
        st.add(jobs)
        st.drain()
        self.assertTrue(all(j.get("fit") is not None for j in jobs))

    def test_collect_corta_origem_cadastro_em_10_vagas_do_local(self):
        ctx = d.Ctx()
        ctx.prof = PROF
        jobs = lambda: [d.mkjob(f"AREA {n}", "emp", "Fortaleza - CE", f"https://emp/{n}", "k", "", False, "CE", "Fortaleza", True) for n in range(25)]
        with patch.object(d, "pandape_collect", side_effect=lambda *a: jobs()):
            for origem, esperado in ((["cadastro"], d.CADASTRO_VAGAS_MAX), (["fonte aprendida"], 25)):
                c = {"key": "emp.pandape.infojobs.com.br", "host": "emp.pandape.infojobs.com.br", "origem": origem, "estrategia": "ATS_API",
                     "_x": {"ats": ("pandape", "emp")}}
                self.assertEqual(len(d.collect(ctx, c, set())), esperado)

    def test_e4_injeta_cadastro_fora_do_teto(self):
        ctx = d.Ctx()
        ctx.prof = PROF
        niche = {"plan": {"employers": [], "terms_pt": [], "terms_en": []}}
        cands, keep, _ = d.e4(ctx, niche, [], cadastro={"a.pandape.infojobs.com.br": "https://a.pandape.infojobs.com.br/"})
        c = cands["a.pandape.infojobs.com.br"]
        self.assertEqual(c["origem"], ["cadastro"])
        self.assertTrue(c["entrada_aprendida"])
        self.assertIn("a.pandape.infojobs.com.br", keep)


class RastreioTest(unittest.TestCase):
    STEMS = {"administracao": d.area_stems(d.tokens("administracao auxiliar administrativo"))}

    def job(self, titulo, local, uf=None, remote=None, br=None):
        j = d.mkjob(titulo, "emp", local, "https://emp/1", "k", "", remote, uf, None, True)
        if br is not None: j["br"] = br
        return j

    def test_resumo_por_area_uf_e_remotas(self):
        jobs = [self.job("Auxiliar Administrativo", "Fortaleza - CE", "CE"), self.job("Assistente administrativo", "São Paulo, Brazil"),
                self.job("Analista administrativo", "Remote - Brazil", remote=True), self.job("Analista administrativo", "Remote - US", remote=True),
                self.job("Motorista", "Fortaleza - CE", "CE")]
        total, por, rem = r.resumir_vagas(jobs, self.STEMS)
        self.assertEqual(total, 5)
        self.assertEqual(sorted(por), ["administracao|CE", "administracao|SP"])
        self.assertEqual(rem, {"administracao": 1})

    def test_radical_generico_de_cargo_nao_credita_areas_sem_relacao(self):
        curados = {"areas": {"Varejo": {"junior": ["operador de loja", "vendedor de loja"]}, "Financas": {"junior": ["operador de loja financeira"]},
                             "Logistica": {"junior": ["operador de loja logistica"]}, "Producao": {"junior": ["operador de loja de producao"]},
                             "Design": {"junior": ["auxiliar de producao grafica"]}}}
        with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(__file__))) as td:
            p = os.path.join(td, "curados.json")
            with open(p, "w", encoding="utf-8") as fh: json.dump(curados, fh)
            stems = r.area_stems_curados(p)
        hits = lambda t: sorted(a for a, st in stems.items() if d.area_hit(t, st))
        self.assertEqual(hits("Operador de Loja"), [])
        self.assertEqual(hits("Vendedor de Loja"), ["varejo"])
        self.assertEqual(hits("Auxiliar de Producao"), ["producao"])

    def test_recalcular_refaz_o_resumo_pelos_titulos_gravados(self):
        emp = {"pandape:x": {"ats": "pandape", "slug": "x", "remotas_por_area": {"administracao": 2}, "por_area_uf": {
            "administracao|CE": {"vagas": 2, "titulos": ["Auxiliar Administrativo", "Operador de Loja"]},
            "varejo|CE": {"vagas": 8, "titulos": ["Operador de Loja", "Auxiliar Administrativo", "Vendedor", "Gerente", "Caixa"]}}}}
        stems = {"administracao": self.STEMS["administracao"], "varejo": d.area_stems(d.tokens("varejo loja"))}
        self.assertEqual(r.recalcular(emp, stems), ["x"])
        por = emp["pandape:x"]["por_area_uf"]
        self.assertEqual(por["administracao|CE"], {"vagas": 1, "titulos": ["Auxiliar Administrativo"]})
        self.assertEqual(por["varejo|CE"]["vagas"], 2)
        self.assertEqual(emp["pandape:x"]["remotas_por_area"], {})

    def test_tres_rastreios_vazios_removem_a_empresa(self):
        emp = {}
        for i, esperado in enumerate((True, True, False)):
            r.atualizar_empresa(emp, "pandape:x", "pandape", "x", "VAZIO", [], self.STEMS, "2026-12-15")
            self.assertEqual("pandape:x" in emp, esperado)

    def test_gravar_e_atomico_e_nao_deixa_tmp(self):
        with tempfile.TemporaryDirectory(dir=os.path.dirname(os.path.abspath(__file__))) as t:
            p = os.path.join(t, "empresas_ats.json")
            r.gravar(p, {"empresas": {"a": 1}})
            with patch.object(json, "dump", side_effect=RuntimeError("falha")):
                with self.assertRaises(RuntimeError):
                    r.gravar(p, {"empresas": {"b": 2}})
            with open(p) as fh: self.assertEqual(json.load(fh)["empresas"], {"a": 1})
            self.assertEqual(os.listdir(t), ["empresas_ats.json"])


if __name__ == "__main__":
    unittest.main()
