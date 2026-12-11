"""Proposta de termos curados (HANDOFF 6.6-7) a partir de termos/candidatos.json e termos/validacao_gupy.json.

Parte dos termos-nucleo da revisao (passam o suporte e nao sao cobertos por um termo mais curto) e corta, com o motivo gravado em
"_cortados":
  - so_fora: 0 vagas na Gupy (so o BNE e outros agregadores tem; ficam para o item 8). Na Gupy o termo zeraria e a escada o encurtaria
    ("trabalhador agropecuario" -> "trabalhador").
  - equivalente: mesmas contagens que um termo anterior da area (a Gupy casa por radical: auditor = auditoria).
  - precisao < PREC_MIN: o Jev rejeitou a maioria das vagas classificadas com esse termo na area.
  - generico: 1 palavra com mais de GENERICO_BR vagas na Gupy e menos de GENERICO_LOTE relevantes no lote.
  - manual: CORTES abaixo (erro de classificacao do Jev, lixo do corte em 3 palavras, disciplina solta nas areas de professor).
O arquivo sai no formato lido pelo motor: {"areas": {area: {nivel ou "*": [termos]}}}; o motor poe os termos de "*" e os do nivel do
perfil antes do banco e do planejador. Depois de revisado a mao, nao regerar sem --forcar (sobrescreve a edicao).

Uso: python curar_termos.py [--saida termos_curados.json] [--forcar]
"""
import argparse, datetime, json, os, sys

PREC_MIN = 0.5
GENERICO_BR, GENERICO_LOTE = 1000, 10
CORTES = {
    "Construção Civil": {t: "área operacional (servente, pedreiro, ajudante de obras): vaga de engenheiro é erro do Jev"
                         for t in ("engenheiro civil", "engenheiro planejamento", "engenheiro obras", "engenheiro orcamentista")},
    "Varejo": {"gerente substituto vendas": "título de uma empresa só (1 na Gupy)",
               "formador tecnico frente": "título de uma empresa só (3 na Gupy)",
               "caixa": "genérico (Caixa Econômica, caixa de som...); 'operador caixa' fica"},
    "Química": {"professor quimica": "vaga de professor é da área Professor de Química"},
    "Trabalho Agropecuário": {"consultor tecnico vendas": "vendas técnicas, não trabalho rural"},
    "Recursos Humanos": {"business partner recursos": "corte em 3 palavras de 'business partner de recursos humanos'"},
    "Produção Industrial": {"aux producao industrial": "abreviação de 'auxiliar producao' (que fica)"},
    "Professor de Artes": {"artes": "disciplina solta: casa com cidade ('Embu das Artes') e vagas fora de ensino"},
    "Professor de Matemática": {"matematica": "disciplina solta (vagas fora de ensino)"},
    "Professor de Inglês": {"ingles": "disciplina solta (vaga que exige inglês)"},
    "Professor de Português": {"portugues": "disciplina solta (vagas fora de ensino)"},
    "Professor de Geografia": {"geografia": "disciplina solta (vagas fora de ensino)"},
    "Professor de Química": {"quimico": "cargo de químico, não de professor"},
    "Suporte de TI": {"suporte": "genérico (495 na Gupy, 4 relevantes no lote)"},
    "Segurança do Trabalho": {"seguranca": "genérico (vigilante, segurança da informação); 'tecnico seguranca' fica"},
    "Engenharia Elétrica": {"eletrica": "genérico (eletricista, manutenção elétrica)"},
    "Engenharia Mecânica": {"mecanica": "genérico (mecânico de manutenção, oficina)"},
}


def proposta(C, V):
    areas, cortados = {}, {}
    for area, v in C["areas"].items():
        vs = {y["termo"]: y for y in V["areas"].get(area, [])}
        nuc = [x for x in v["candidatos"] if x["passa"] and not x["coberto_por"]]
        assin, fica, fora = {}, [], {}
        for x in nuc:
            t, y = x["termo"], vs.get(x["termo"]) or {}
            br = y.get("gupy_br")
            s = (br, y.get("gupy_estagio_br"), tuple(sorted((y.get("gupy_uf") or {}).items())))
            igual = assin.setdefault(s, t) if br else t
            if t in CORTES.get(area, {}): fora[t] = "manual: " + CORTES[area][t]
            elif y.get("veredito") == "so_fora": fora[t] = f"so_fora: 0 na Gupy, {x['vagas']} relevantes só nos agregadores (item 8)"
            elif igual != t: fora[t] = f"equivalente: ≡ {igual} na Gupy ({br} vagas)"
            elif x["precisao_area"] < PREC_MIN: fora[t] = f"precisao {x['precisao_area']:.2f} < {PREC_MIN}"
            elif len(t.split()) == 1 and (br or 0) > GENERICO_BR and x["vagas"] < GENERICO_LOTE:
                fora[t] = f"generico: {br} na Gupy, {x['vagas']} relevantes no lote"
            else: fica.append(t)
        if fica: areas[area] = {"*": fica}
        if fora: cortados[area] = fora
    return areas, cortados


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--candidatos", default=os.path.join("termos", "candidatos.json"))
    ap.add_argument("--validacao", default=os.path.join("termos", "validacao_gupy.json"))
    ap.add_argument("--saida", default="termos_curados.json")
    ap.add_argument("--forcar", action="store_true", help="sobrescreve --saida existente (perde a edicao manual)")
    a = ap.parse_args()
    if os.path.exists(a.saida) and not a.forcar:
        sys.exit(f"{a.saida} ja existe (pode ter edicao manual); use --forcar para regerar")
    C, V = (json.load(open(p, encoding="utf-8")) for p in (a.candidatos, a.validacao))
    areas, cortados = proposta(C, V)
    out = {"_nota": "Termos de busca curados por area (HANDOFF 6.6-7). areas[area][nivel ou '*'] = termos (sem acento; 1 a 3 palavras). "
                    "O motor (descoberta.py, curated_terms) usa os do nivel do perfil e os de '*' antes do banco de sinonimos e do "
                    "planejador; os 4 primeiros rodam sempre na Gupy. Editar a mao; _cortados e so registro da proposta.",
           "gerado_em": datetime.datetime.now().isoformat(timespec="seconds"),
           "origem": f"{a.candidatos} (lote {C['lote']}) + {a.validacao} (Gupy {V['gerado_em'][:10]}); curar_termos.py",
           "areas": areas, "_cortados": cortados}
    with open(a.saida, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    nt, nc = sum(len(v["*"]) for v in areas.values()), sum(len(v) for v in cortados.values())
    mot = {}
    for v in cortados.values():
        for m in v.values(): mot[m.split(":")[0].split(" ")[0]] = mot.get(m.split(":")[0].split(" ")[0], 0) + 1
    print(f"{a.saida}: {nt} termos em {len(areas)} areas; {nc} cortados {mot}")
    print("areas sem termo curado:", ", ".join(x for x in C["areas"] if x not in areas) or "nenhuma")


if __name__ == "__main__":
    main()
