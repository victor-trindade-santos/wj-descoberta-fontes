"""HANDOFF 6.6-6: conta cada termo candidato (minerar_termos.py) na API publica da Gupy, no Brasil e numa amostra de UFs.

A API ignora acento, preposicao e genero ('tecnico de enfermagem' == 'tecnico enfermagem'; 'enfermeira' == 'enfermeiro') e exige todas as
palavras. Com limit=100 o total vem truncado em 100, entao o total sai de uma consulta com limit=10. Se o total no Brasil for <= 100, uma
consulta com limit=100 traz todas as vagas e a contagem por UF sai dela (as 27 UFs, sem consulta por UF); acima disso, 1 consulta por UF
da amostra. Perfis de estagio: tambem o total com o filtro de tipo da Gupy (o motor consulta o termo sem a palavra do nivel com esse filtro).
Ritmo: <= 1 requisicao/s. As contagens ficam em cache (termos/contagens_gupy.json): interrompido, retoma de onde parou.

Veredito por termo (a revisao humana decide; nada e gravado no banco aqui):
  descartar  0 vagas na Gupy no Brasil e o suporte do lote veio so da Gupy
  so_fora    0 na Gupy, mas o lote achou vagas relevantes com ele em outras fontes (BNE, Trabalha Brasil...): serve para os agregadores (item 8)
  raro       1 a RARO-1 vagas na Gupy no Brasil
  ok         >= RARO no Brasil

Uso:
  python validar_termos.py                    # candidatos que passam o suporte minimo; ~1 h na 1a vez
  python validar_termos.py --todos            # todos os candidatos
  python validar_termos.py --ufs SP,PE,GO     # outra amostra de UFs
  python validar_termos.py --revisao          # termos/revisao.md: tabela por area para a revisao humana (item 7)
"""
import argparse, collections, datetime, json, os, sys, time

import descoberta as d

API = "https://portal.gupy.io/api/job-search/jobs"
UFS_PADRAO = "SP,MG,PE,BA,PR,GO,PA,AM"  # SE x2, NE x2, S, CO, N x2 (as 5 regioes, capitais e interior do lote)
RARO = 20
INTERVALO_S = 1.05


class Gupy:
    def __init__(self, cache_path):
        import requests, truststore
        truststore.inject_into_ssl()
        self.s = requests.Session()
        self.s.headers["User-Agent"] = d.UA
        self.path, self.ult, self.n = cache_path, 0.0, 0
        self.cache = json.load(open(cache_path, encoding="utf-8")) if os.path.exists(cache_path) else {}

    def salvar(self):
        tmp = self.path + ".tmp"
        json.dump(self.cache, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
        os.replace(tmp, self.path)

    def get(self, **params):
        for tent in range(4):
            espera = self.ult + INTERVALO_S - time.time()
            if espera > 0: time.sleep(espera)
            self.ult = time.time(); self.n += 1
            try:
                r = self.s.get(API, params=params, timeout=30)
                if r.status_code == 200: return r.json()
                erro = f"HTTP {r.status_code}"
            except Exception as e:
                erro = f"{type(e).__name__}: {e}"
            time.sleep(5 * 2 ** tent)
        raise RuntimeError(f"Gupy falhou 4x ({erro}): {params}")

    def contar(self, termo, ufs, estagio):
        """{'br': total, 'estagio_br': total|None, 'uf': {UF: n}, 'uf_completo': bool}; em cache por termo."""
        c = self.cache.get(termo)
        if c is None:
            j = self.get(jobName=termo, limit=10)
            c = {"br": j.get("pagination", {}).get("total", 0), "uf": {}, "uf_completo": False,
                 "em": datetime.datetime.now().isoformat(timespec="seconds")}
            if 0 < c["br"] <= 100:
                j = self.get(jobName=termo, limit=100)
                por_nome = {v: k for k, v in d.UF_STATE.items()}
                cnt = collections.Counter(por_nome.get(x.get("state"), "?") for x in j.get("data", []))
                c["uf"], c["uf_completo"] = dict(cnt), True
            self.cache[termo] = c
        if c["br"] > 100:
            for uf in ufs:
                if uf not in c["uf"]:
                    j = self.get(jobName=termo, limit=10, state=d.UF_STATE[uf])
                    c["uf"][uf] = j.get("pagination", {}).get("total", 0)
        if estagio and "estagio_br" not in c:
            c["estagio_br"] = 0 if c["br"] == 0 else \
                self.get(jobName=termo, limit=10, type="vacancy_type_internship").get("pagination", {}).get("total", 0)
        return c


def veredito(x, c):
    if c["br"] == 0:
        fora = sum(n for f, n in x["fontes"].items() if f not in ("gupy", "gupy-empresa"))
        return "so_fora" if fora else "descartar"
    return "raro" if c["br"] < RARO else "ok"


def revisao(cand_path, val_path, out_path):
    """Tabela por area para a revisao humana (item 7): termos-nucleo (passam o suporte e nao sao cobertos por um termo mais curto),
    com os termos que cada um cobre, e os termos atuais (area + planejador) que trouxeram relevantes da Gupy no lote."""
    C, V = json.load(open(cand_path, encoding="utf-8")), json.load(open(val_path, encoding="utf-8"))
    ufs = V["ufs"]
    md = [f"# Revisão dos termos por área (HANDOFF 6.6-7)", "",
          f"Gerado em {datetime.datetime.now():%d/%m/%Y %H:%M} de `{cand_path}` (lote `{C['lote']}`, títulos com fit ≥ {C['fit_min']}) "
          f"e `{val_path}` (Gupy ao vivo em {V['gerado_em'][:10]}).", "",
          "- **termo**: forma consultada na Gupy (sem acento/preposição; a API ignora os dois e o gênero). **cobre**: termos mais longos "
          "que este já traz (a Gupy exige todas as palavras).",
          f"- **veredito**: ok (≥ {V['raro']} na Gupy BR), raro (1–{V['raro'] - 1}), so_fora (0 na Gupy, mas o lote achou relevantes em "
          "BNE/Trabalha Brasil/outros: vale para os agregadores), descartar (0 e só Gupy). `≡ X`: mesmas contagens que X na "
          "Gupy (a busca casa por radical: auditor = auditoria, agronomo = agronomia e pega até \"AGRONOMICA\"); basta um dos dois lá, "
          "o outro só serve aos agregadores.",
          f"- **UFs**: {', '.join(ufs)} (total por UF; `?` = não consultado). **lote**: vagas relevantes distintas no lote "
          "(G = Gupy, A = agregadores e outros). **prec.**: relevantes / classificadas com o mesmo termo na área.",
          "- Marque em cada linha: manter / tirar / trocar por (e acrescente o que faltar).", ""]
    tot, eq = collections.Counter(), 0
    for area, v in C["areas"].items():
        vs = {y["termo"]: y for y in V["areas"].get(area, [])}
        nuc = [x for x in v["candidatos"] if x["passa"] and not x["coberto_por"]]
        md.append(f"## {area}")
        md.append(f"Chaves do banco: {', '.join('`' + k + '`' for k in v['chaves_banco'])}")
        md.append("")
        if nuc:
            md.append("| termo | veredito | Gupy BR | estágio BR | " + " | ".join(ufs) + " | lote (G/A) | prec. | outras áreas | cobre | exemplo |")
            md.append("|" + "---|" * (9 + len(ufs)))
        assin = {}
        for x in nuc:
            y = vs.get(x["termo"]) or {}
            s = (y.get("gupy_br"), y.get("gupy_estagio_br"), tuple(sorted((y.get("gupy_uf") or {}).items())))
            igual = assin.setdefault(s, x["termo"]) if y.get("gupy_br") else x["termo"]
            if igual != x["termo"]:
                y = {**y, "veredito": f"{y['veredito']} ≡ {igual}"}
                eq += 1
            g = sum(n for f, n in x["fontes"].items() if f in ("gupy", "gupy-empresa"))
            cobre = [z["termo"] for z in v["candidatos"] if z["coberto_por"] == x["termo"]]
            uf = y.get("gupy_uf") or {}
            tot[y.get("veredito", "sem_validacao").split(" ≡")[0]] += 1
            md.append(" | ".join([
                f"| **{x['termo']}**", y.get("veredito", "—"), str(y.get("gupy_br", "—")),
                "—" if y.get("gupy_estagio_br") is None else str(y["gupy_estagio_br"]),
                *[str(uf[u]) if u in uf else ("0" if y.get("gupy_br") == 0 else "?") for u in ufs],
                f"{x['vagas']} ({g}/{x['vagas'] - g})", f"{x['precisao_area']:.2f}", ", ".join(x["outras_areas"][:3]) +
                (f" +{len(x['outras_areas']) - 3}" if len(x["outras_areas"]) > 3 else ""),
                ", ".join(cobre[:4]) + (f" +{len(cobre) - 4}" if len(cobre) > 4 else ""),
                x["exemplos"][0].replace("|", "/")[:60] + " |"]))
        if not nuc: md.append("_Nenhum termo com suporte mínimo no lote (lacuna: CBO ou termos atuais)._")
        at = [f"{t} ({n['relevantes_gupy']})" for t, n in v["termos_atuais"].items() if n["relevantes_gupy"]]
        md += ["", f"Termos atuais que trouxeram relevantes da Gupy no lote: {', '.join(at) if at else 'nenhum'} "
                   f"(de {len(v['termos_atuais'])} consultados).", ""]
    md.insert(2, f"Resumo: {sum(tot.values())} termos-núcleo em {len(C['areas'])} áreas; " +
              ", ".join(f"{k} {n}" for k, n in tot.most_common()) + f"; {eq} equivalentes a outro termo da área na Gupy (≡).")
    md.insert(3, "")
    open(out_path, "w", encoding="utf-8").write("\n".join(md) + "\n")
    print(f"{out_path}: {sum(tot.values())} termos-nucleo, {dict(tot)}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--entrada", default=os.path.join("termos", "candidatos.json"))
    ap.add_argument("--saida", default=os.path.join("termos", "validacao_gupy.json"))
    ap.add_argument("--cache", default=os.path.join("termos", "contagens_gupy.json"))
    ap.add_argument("--ufs", default=UFS_PADRAO)
    ap.add_argument("--todos", action="store_true", help="valida tambem os candidatos sem o suporte minimo")
    ap.add_argument("--revisao", nargs="?", const=os.path.join("termos", "revisao.md"),
                    help="so gera a tabela de revisao (markdown) a partir de --entrada e --saida; padrao termos/revisao.md")
    a = ap.parse_args()
    if a.revisao: return revisao(a.entrada, a.saida, a.revisao)
    ufs = [u.strip().upper() for u in a.ufs.split(",") if u.strip()]
    if any(u not in d.UF_STATE for u in ufs): sys.exit(f"UF invalida em {ufs}")
    C = json.load(open(a.entrada, encoding="utf-8"))
    g = Gupy(a.cache)
    fila = [(area, x) for area, v in C["areas"].items() for x in v["candidatos"] if a.todos or x["passa"]]
    estagio_area = {area: any(k.split("|")[1] == "estagio" for k in v["chaves_banco"]) for area, v in C["areas"].items()}
    unicos = sorted({x["termo"] for _, x in fila})
    print(f"{len(fila)} candidatos ({len(unicos)} termos unicos, {sum(1 for t in unicos if t in g.cache)} ja em cache); UFs {','.join(ufs)}",
          flush=True)
    t0, out = time.time(), {}
    try:
        for i, (area, x) in enumerate(fila, 1):
            c = g.contar(x["termo"], ufs, estagio_area[area])
            uf = {u: c["uf"].get(u, 0) for u in ufs} if c["uf_completo"] or c["br"] > 100 else {}
            out.setdefault(area, []).append({
                "termo": x["termo"], "veredito": veredito(x, c), "gupy_br": c["br"], "gupy_estagio_br": c.get("estagio_br"),
                "gupy_uf": uf, "ufs_com_vaga": (sum(1 for n in c["uf"].values() if n) if c["uf_completo"] else None),
                "lote_vagas": x["vagas"], "lote_fontes": x["fontes"], "precisao_area": x["precisao_area"],
                "outras_areas": x["outras_areas"], "coberto_por": x["coberto_por"], "niveis": x["niveis"], "exemplos": x["exemplos"][:2]})
            if i % 10 == 0:
                g.salvar()
                print(f"  {i}/{len(fila)} ({g.n} req, {time.time() - t0:.0f} s)", flush=True)
    finally:
        g.salvar()
    res = {"_nota": "Gerado por validar_termos.py (HANDOFF 6.6-6) a partir de " + a.entrada + ". gupy_uf: amostra de UFs (total por UF; "
                    "com <= 100 vagas no Brasil sai da lista completa). Veredito: ver docstring do script. Falta a revisao do Victor (item 7).",
           "gerado_em": datetime.datetime.now().isoformat(timespec="seconds"), "ufs": ufs, "raro": RARO, "areas": out}
    json.dump(res, open(a.saida, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    v = collections.Counter(y["veredito"] for ys in out.values() for y in ys)
    print(f"{sum(v.values())} candidatos -> {a.saida}: {dict(v)}; {g.n} requisicoes em {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
