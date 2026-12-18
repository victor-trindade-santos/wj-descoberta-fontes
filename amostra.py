"""Lote reduzido para comparar os modos do item 13 sem rodar os 313 runs.

  python amostra.py selecionar              # escreve amostra25.txt (ids separados por virgula)
  python amostra.py checar <pasta> [--cadastro]   # valida o lote antes de confiar nele
  python amostra.py comparar <pasta1> <pasta2> ...  # acerto, compativeis e tempo por pasta, nos ids comuns
"""
import json, os, random, statistics, sys

HERE = os.path.dirname(os.path.abspath(__file__))
SAIDA = os.path.join(HERE, "amostra25.txt")
COTAS = {"operacional": 5, "negocios": 5, "educacao": 4, "saude": 4, "engenharia": 4, "ti": 3}
MAX_REMOTOS = 4
N_SEM_CADASTRO = 4  # controles: perfis sem evidencia no cadastro


def selecionar(seed=810):
    import descoberta as d
    perfis = json.load(open(os.path.join(HERE, "perfis_massa.json"), encoding="utf-8"))["perfis"]
    rnd = random.Random(seed)
    rnd.shuffle(perfis)
    com, sem = [], []
    for p in perfis:
        (com if d.cadastro_entries(p["profile"], n=2) else sem).append(p)
    escolhidos, usados = [], {"grupo": {}, "porte": {}, "regiao": {}, "area": set()}

    def pega(lista, quota_grupo, limite):
        # prefere area ainda nao usada, depois porte e regiao menos usados
        while len(escolhidos) < limite:
            cand = [p for p in lista if p not in escolhidos and usados["grupo"].get(p["grupo"], 0) < quota_grupo[p["grupo"]]
                    and p["profile"]["area"] not in usados["area"]
                    and not (p["porte"] == "remoto" and usados["porte"].get("remoto", 0) >= MAX_REMOTOS)]
            if not cand: break
            cand.sort(key=lambda p: (usados["porte"].get(p["porte"], 0), usados["regiao"].get(p["regiao"], 0)))
            p = cand[0]
            escolhidos.append(p)
            usados["grupo"][p["grupo"]] = usados["grupo"].get(p["grupo"], 0) + 1
            usados["porte"][p["porte"]] = usados["porte"].get(p["porte"], 0) + 1
            usados["regiao"][p["regiao"]] = usados["regiao"].get(p["regiao"], 0) + 1
            usados["area"].add(p["profile"]["area"])

    total = sum(COTAS.values())
    pega(com, COTAS, total - N_SEM_CADASTRO)
    pega(sem, COTAS, total)
    pega(perfis, COTAS, total)
    ids = [p["id"] for p in escolhidos]
    open(SAIDA, "w", encoding="utf-8").write(",".join(ids))
    print(f"{len(ids)} perfis em {SAIDA}")
    for p in escolhidos:
        ev = "cadastro" if p in com else "sem evidencia"
        print(f"  {p['id']:55s} {p['grupo']:11s} {p['porte']:8s} {p['regiao']:6s} {ev}")


def ler(pasta):
    return [json.loads(l) for l in open(os.path.join(pasta, "resumo.jsonl"), encoding="utf-8") if l.strip()]


def checar(pasta, cadastro):
    lote = json.load(open(os.path.join(pasta, "lote.json"), encoding="utf-8"))
    fl = lote["flags"]
    runs = ler(pasta)
    inj = sum(1 for x in runs if (x.get("cadastro") or {}).get("injetadas"))
    erros = sum(1 for x in runs if x.get("erro"))
    manut = sum(1 for x in runs if any(v != "ok" for v in (x.get("sentinela") or {}).values()))
    print(f"{pasta}: {len(runs)} runs, erros {erros}, manutencao {manut}, retomadas {len(lote.get('retomadas', []))}, com cadastro injetado {inj}")
    print(f"  flags: cadastro={fl.get('com_cadastro', False)} sementes={fl.get('com_prioridade_area')}")
    problemas = []
    if cadastro and not fl.get("com_cadastro"): problemas.append("lote criado sem --com-cadastro")
    if cadastro and lote.get("retomadas") and not all(r["flags"].get("com_cadastro") for r in lote["retomadas"]):
        problemas.append("retomado sem --com-cadastro")
    if cadastro and inj == 0: problemas.append("nenhuma empresa do cadastro foi injetada (empresas_ats.json ausente ou velho?)")
    if erros or manut: problemas.append("runs com erro ou manutencao")
    print("  PROBLEMAS: " + "; ".join(problemas) if problemas else "  OK")
    return not problemas


def comparar(pastas):
    dados = {p: {(x["id"], x["rodada"]): x for x in ler(p)} for p in pastas}
    comuns = set.intersection(*[set(d) for d in dados.values()])
    print(f"{len(comuns)} runs comuns")
    for p, d in dados.items():
        r = [d[k] for k in comuns]
        ac = sum(1 for x in r if x.get("acerto"))
        print(f"{p:32s} acerto {ac}/{len(r)} ({100 * ac / len(r):.0f}%) compat media {statistics.mean(x['compat'] for x in r):.1f} "
              f"mediana {statistics.median(x['compat'] for x in r):.0f} fim mediano {statistics.median(x['fim_s'] for x in r if x.get('fim_s')):.1f}s")
    base = pastas[0]
    for p in pastas[1:]:
        pior = sorted(((dados[p][k]["compat"] - dados[base][k]["compat"], k[0]) for k in comuns))[:3]
        print(f"  piores perfis de {p} contra {base}: " + ", ".join(f"{i} ({d:+d})" for d, i in pior))


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["selecionar"]: selecionar()
    elif a[:1] == ["checar"] and len(a) >= 2: sys.exit(0 if checar(a[1], "--cadastro" in a) else 1)
    elif a[:1] == ["comparar"] and len(a) >= 3: comparar(a[1:])
    else: print(__doc__)
