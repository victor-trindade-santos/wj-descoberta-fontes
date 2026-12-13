"""Ranking de fontes por area (HANDOFF 6.6-10) a partir dos candidatos dos runs do teste em massa.

Gera ranking_fontes.json (versionado), lido pelo motor (descoberta.ranking_evitar / ranking_sementes):
- "evitar": fonte (chave do candidato) com >= --min-sondagens sondagens (E5 iniciado), somadas em todas as areas, e 0 vagas
  relevantes. Lista global: o E4 ignora a fonte (motivo ranking_evitar), salvo as protegidas (abaixo) e as origens fonte aprendida,
  lista montada e ranking area;
- "prioridade": por area, fonte com leitor ATS (ats em ATS_ENTRADA + slug) que deu compativel em >= 1 run e com
  compativeis/aparicoes >= 1,0. O E4 a semeia na 1a chamada (origem "ranking area"), no maximo --sementes-max por area.
Protegidas (nunca vao para "evitar"): por sufixo de host, descoberta.PROTEGIDOS_HOSTS (BNE, Trabalha Brasil, Melhores Empregos,
Empregos.com.br, Solides; a mesma tupla do motor), hosts de listas_agregadores.json, hosts de ATS_HOSTS_LEITOR (inclui *.gupy.io) e
fontes com ats solides/inhire/lever em qualquer linha (leitores da v8.10, que a massa v8.9 nao tinha). Prioridade: sem os agregadores.
Validade: cada entrada vence --validade-dias depois da ultima sondagem (evitar) ou da ultima compativel (prioridade), pela data do
run (gerado_em; sem ela, criado_em do lote.json). Regenerar sem dado novo nao renova nada; entrada ja vencida nao e gravada.
Manutencao do BNE/Trabalha Brasil (lote v8.8): nos runs afetados (sentinela do lote ou teste_massa.sentinela_retro) as linhas
desses dois hosts sao descartadas; o resto do run vale.
Merge com --anterior (padrao: o proprio ranking_fontes.json): o bloco "_agregados" guarda os totais brutos por chave e por
area x chave (aparicoes, sondagens, relevantes, compativeis, ultima), inclusive abaixo do corte, e os runs ja contados
(pasta, criado_em do lote.json, id, rodada). So os runs novos somam (lote retomado soma so os runs novos; lote recriado na mesma
pasta ou pasta de mesmo nome tem outro criado_em e conta) e os cortes valem so na saida: merge A depois B =
recalculo do zero de A+B. IGNORADO ranking_evitar nao conta (nem a data: a entrada antiga expira sozinha); qualquer relevante tira a
fonte da lista. Anterior sem _agregados (formato antigo) = erro: use --sem-anterior com todos os lotes.

Uso:  python ranquear_fontes.py --lotes massa-v88 [--avaliar] [--areas] [--sem-anterior] [--saida ranking_fontes.json]
"""
import argparse, datetime, json, os, re, statistics, sys, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import descoberta as d  # noqa: E402
import teste_massa as tm  # noqa: E402

ATS_PROTEGIDOS = ("solides", "inhire", "lever")
ORIGENS_ISENTAS = ("fonte aprendida", "lista montada", "ranking area")  # o motor nunca ignora estas pelo ranking
SAIDA = os.path.join(HERE, "ranking_fontes.json")


def agregadores():
    """Hosts de listas_agregadores.json (BNE, Trabalha Brasil, Melhores Empregos, portal Solides), de AGG_URL e de
    descoberta.PROTEGIDOS_HOSTS (inclui empregos.com.br); casam por sufixo de host (casa_host)."""
    try: areas = json.load(open(d.LISTAS_FILE, encoding="utf-8")).get("areas") or {}
    except FileNotFoundError: areas = {}
    return {h for hs in areas.values() for h in hs} | set(d.AGG_URL) | set(d.PROTEGIDOS_HOSTS)


def casa_host(host, hosts):
    return any(host == h or host.endswith("." + h) for h in hosts)


def ler_lote(pasta):
    """(meta do lote, [run]) de uma pasta do teste em massa (runs/ ou runs.zip). Cada run guarda so o que o ranking usa."""
    lj = os.path.join(pasta, "lote.json")
    meta = json.load(open(lj, encoding="utf-8")) if os.path.exists(lj) else {}
    rd, zp = os.path.join(pasta, "runs"), os.path.join(pasta, "runs.zip")
    if os.path.isdir(rd) and any(f.endswith(".json") for f in os.listdir(rd)):
        nomes = sorted(f for f in os.listdir(rd) if f.endswith(".json"))
        abrir = lambda n: json.load(open(os.path.join(rd, n), encoding="utf-8"))
    elif os.path.exists(zp):
        z = zipfile.ZipFile(zp)
        nomes = sorted(n for n in z.namelist() if n.endswith(".json"))
        abrir = lambda n: json.loads(z.read(n))
    else:
        sys.exit(f"{pasta}: sem runs/ nem runs.zip")
    sent = {}
    rp = os.path.join(pasta, "resumo.jsonl")
    if os.path.exists(rp):
        ult = {}
        for ln in open(rp, encoding="utf-8"):
            if ln.strip():
                x = json.loads(ln); ult[(x["id"], x["rodada"])] = x
        tm.carregar_sentinelas(pasta, list(ult.values()))
        sent = {k: x.get("sentinela") for k, x in ult.items()}
    runs = []
    for n in nomes:
        m = re.match(r"^(.*)-r(\d+)\.json$", os.path.basename(n))
        D = abrir(n)
        if not D.get("runs"): continue
        r = D["runs"][0]
        pid, rod = (m.group(1), int(m.group(2))) if m else (r.get("nicho") or n, 1)
        sn = sent.get((pid, rod)) or tm.sentinela_retro(D, d)
        afetado = any(v == "fora" for v in sn.values())
        data = D.get("gerado_em") or meta.get("criado_em")
        comp, relev = {}, {}
        for j in r.get("vagas") or []:
            if j.get("fit_class") == "relevante":
                s = j.get("source")
                relev[s] = relev.get(s, 0) + 1
                if j.get("local_ok") is True: comp[s] = comp.get(s, 0) + 1
        linhas = []
        for c in r.get("candidatos") or []:
            k, host = c["key"], (c.get("host") or c["key"]).removeprefix("www.")
            if afetado and casa_host(host, tm.SENTINELAS): continue  # BNE/TB em manutencao neste run
            linhas.append({"key": k, "host": host, "status": c.get("status"), "motivo": c.get("motivo") or c.get("status"),
                           "sondado": c.get("e5_start_s") is not None, "ign_ranking": c.get("motivo") == d.RANKING_EVITAR,
                           "ats": c.get("ats"), "slug": c.get("slug"), "origem": list(c.get("origem") or []),
                           "slot_s": (c["e5_end_s"] - c["e5_start_s"]) if c.get("e5_start_s") is not None and c.get("e5_end_s") is not None else 0.0,
                           "comp": comp.get(k, 0), "relev": relev.get(k, 0)})
        f1 = (r.get("funil") or {}).get("fase1") or {}
        ev = [(e["stage"], e.get("item"), e["end_s"]) for e in r.get("eventos") or [] if e.get("end_s") is not None]
        e7 = [(j.get("source"), j["e7_end_s"]) for j in r.get("vagas") or [] if j.get("e7_end_s") is not None]
        runs.append({"pasta": os.path.basename(os.path.normpath(pasta)), "criado_em": meta.get("criado_em"), "id": pid, "rodada": rod,
                     "area": (r.get("profile") or {}).get("area"), "data": data, "afetado": afetado,
                     "linhas": linhas, "fim_s": (r.get("marcos") or {}).get("fim_s"), "fechou_por": f1.get("fechou_por"),
                     "ev": ev, "e7": e7})
    info = {"pasta": os.path.basename(os.path.normpath(pasta)), "commit": meta.get("commit"), "criado_em": meta.get("criado_em"),
            "runs": len(runs), "afetados": sum(1 for x in runs if x["afetado"])}
    return info, runs


def protegidos(chaves, agg):
    """Chaves vistas que nunca vao para "evitar": host (por sufixo) de agregador (agg, que inclui descoberta.PROTEGIDOS_HOSTS) ou de
    leitor ATS (ATS_HOSTS_LEITOR, inclui *.gupy.io), ou ats solides/inhire/lever em qualquer linha. chaves = _agregados["chaves"]."""
    return {k for k, c in chaves.items()
            if c.get("ats_prot") or casa_host(c["host"], agg) or casa_host(c["host"], d.ATS_HOSTS_LEITOR)}


def novo_agregado():
    """Agregados brutos (sem corte), base do merge: runs ja contados (pasta, criado_em, id, rodada), totais por chave e por area x chave."""
    return {"runs": [], "chaves": {}, "area_chave": {}}


def agregar(ag, runs):
    """Soma em ag os runs ainda nao contados (dedup por (pasta, criado_em, id, rodada)); devolve (novos, ja contados).
    IGNORADO ranking_evitar nao conta (nem aparicao nem data): a entrada antiga mantem o vence e expira sozinha."""
    vistos = {tuple(x) for x in ag["runs"]}
    novos = ja = 0
    for r in runs:
        rid = (r["pasta"], r.get("criado_em"), r["id"], r["rodada"])
        if rid in vistos: ja += 1; continue
        vistos.add(rid); ag["runs"].append(list(rid)); novos += 1
        area, data = r["area"] or "", r["data"]
        for l in r["linhas"]:
            c = ag["chaves"].setdefault(l["key"], {"host": l["host"], "aparicoes": 0, "sondagens": 0, "relev": 0, "comp": 0,
                                                   "areas": [], "motivos": {}, "ultima": None})
            if l["ats"] in ATS_PROTEGIDOS: c["ats_prot"] = True
            if l["ign_ranking"]: continue
            c["aparicoes"] += 1; c["relev"] += l["relev"]; c["comp"] += l["comp"]
            if not l["sondado"]: continue
            c["sondagens"] += 1
            if area not in c["areas"]: c["areas"] = sorted(c["areas"] + [area])
            c["motivos"][l["motivo"]] = c["motivos"].get(l["motivo"], 0) + 1
            if data and (c["ultima"] is None or data > c["ultima"]): c["ultima"] = data
            t = ag["area_chave"].setdefault(area, {}).setdefault(l["key"], {"host": l["host"], "aparicoes": 0, "runs_compat": 0,
                                                                            "compat": 0, "ats": None, "slug": None, "ultima": None, "d_ats": ""})
            t["aparicoes"] += 1
            if l["comp"] > 0:
                t["runs_compat"] += 1; t["compat"] += l["comp"]
                if data and (t["ultima"] is None or data > t["ultima"]): t["ultima"] = data
                # leitor ATS da linha que deu compativel (a mais recente)
                if l["ats"] in d.ATS_ENTRADA and l["slug"] and (data or "") >= t["d_ats"]:
                    t["ats"], t["slug"], t["d_ats"] = l["ats"], l["slug"], data or ""
    return novos, ja


def soma_evitar(runs):
    """{chave: {aparicoes, sondagens, relev, comp, areas, motivos, ultima}} so destes runs (leave-one-out)."""
    ag = novo_agregado(); agregar(ag, runs)
    return ag["chaves"]


def soma_prioridade(runs, agg):
    """{(area, chave): {aparicoes, runs_compat, compat, ats, slug, ultima}} pelas linhas sondadas destes runs (sem os agregadores)."""
    ag = novo_agregado(); agregar(ag, runs)
    return {(a, k): t for a, ks in ag["area_chave"].items() for k, t in ks.items() if not casa_host(t["host"], agg)}


def elegivel_prio(t):
    return t["runs_compat"] >= 1 and t["aparicoes"] and t["compat"] / t["aparicoes"] >= 1.0 and t["ats"] and t["slug"]


def ordem_prio(kv):
    k, t = kv
    return (-t["compat"] / max(1, t["aparicoes"]), -t["compat"], k)


def vence(data, dias):
    try: return (datetime.datetime.fromisoformat(data) + datetime.timedelta(days=dias)).isoformat(timespec="seconds") if data else None
    except (TypeError, ValueError): return None  # data ilegivel = sem vence (entrada tratada como vencida)


def valida(e, agora):
    try: return agora < datetime.datetime.fromisoformat(e["vence"])
    except Exception: return False


def gerar(ag, lotes_meta, agg, args):
    """Saida a partir dos agregados brutos: os cortes (min_sondagens, 0 relevantes, protegidos, prioridade, validade) so aqui."""
    agora = datetime.datetime.now()
    prot = protegidos(ag["chaves"], agg)
    evitar, venc = {}, 0
    for k, c in ag["chaves"].items():
        if k in prot or c["relev"] or c["comp"] or c["sondagens"] < args.min_sondagens: continue  # qualquer relevante tira a fonte
        v = vence(c["ultima"], args.validade_dias)
        if not valida({"vence": v}, agora): venc += 1; continue  # vencida nao e gravada; a evidencia bruta fica em _agregados
        evitar[k] = {"sondagens": c["sondagens"], "areas": len(c["areas"]),
                     "motivos": dict(sorted(c["motivos"].items(), key=lambda kv: -kv[1])), "ultima_sondagem": c["ultima"], "vence": v}
    evitar = dict(sorted(evitar.items(), key=lambda kv: (-kv[1]["sondagens"], kv[0])))
    prio = {}
    for a in sorted(ag["area_chave"]):
        el = []
        for k, t in ag["area_chave"][a].items():
            if casa_host(t["host"], agg) or not elegivel_prio(t) or not t["ultima"]: continue
            if not valida({"vence": vence(t["ultima"], args.validade_dias)}, agora): venc += 1; continue
            el.append((k, t))
        for k, t in sorted(el, key=ordem_prio)[:args.sementes_max]:
            prio.setdefault(a, {})[k] = {"aparicoes": t["aparicoes"], "runs_compat": t["runs_compat"], "compat": t["compat"],
                                         "ats": t["ats"], "slug": t["slug"], "entrada": d.ats_entrada((t["ats"], t["slug"])),
                                         "ultima_compat": t["ultima"], "vence": vence(t["ultima"], args.validade_dias)}
    return {"_meta": {"gerado_em": agora.isoformat(timespec="seconds"), "lotes": lotes_meta, "runs_contados": len(ag["runs"]),
                      "vencidas_fora": venc,
                      "criterios": {"min_sondagens": args.min_sondagens,
                                    "evitar": "fonte com >= min_sondagens sondagens (E5 iniciado), somadas em todas as areas, e 0 relevantes",
                                    "prioridade": "por area: >= 1 run com compativel, compativeis/aparicoes >= 1,0 e leitor ATS com slug",
                                    "sementes_max": args.sementes_max,
                                    "exclusao": "linhas de BNE/Trabalha Brasil dos runs afetados pela manutencao (sentinela)",
                                    "merge": "_agregados guarda os totais brutos (inclusive abaixo do corte) e os runs ja contados "
                                             "(pasta, criado_em, id, rodada); os cortes valem so na saida"},
                      "validade_dias": args.validade_dias},
            "evitar": evitar, "prioridade": prio, "protegidos": sorted(prot)}


def _json(o, ind, nivel):
    """JSON com os 'nivel' primeiros niveis expandidos (1 espaco por nivel) e o resto compacto numa linha (para _agregados)."""
    if nivel <= 0 or not isinstance(o, (dict, list)) or not o:
        return json.dumps(o, ensure_ascii=False, separators=(",", ":"))
    pad = " " * (ind + 1)
    if isinstance(o, dict):
        corpo = ",\n".join(f"{pad}{json.dumps(k, ensure_ascii=False)}: {_json(v, ind + 1, nivel - 1)}" for k, v in o.items())
        return "{\n" + corpo + "\n" + " " * ind + "}"
    return "[\n" + ",\n".join(pad + _json(v, ind + 1, nivel - 1) for v in o) + "\n" + " " * ind + "]"


def gravar(out, ag, path):
    """Saida legivel (indent 1) + _agregados com uma entrada por linha (chave ou area x chave)."""
    cab = json.dumps(out, ensure_ascii=False, indent=1)
    blocos = [f' "runs": {_json(ag["runs"], 1, 1)}', f' "chaves": {_json(ag["chaves"], 1, 1)}',
              f' "area_chave": {_json(ag["area_chave"], 1, 2)}']
    txt = cab[:cab.rstrip().rindex("}")].rstrip() + ',\n "_agregados": {\n' + ",\n".join(" " + b for b in blocos) + "\n }\n}\n"
    json.loads(txt)  # sanidade antes de gravar
    with open(path, "w", encoding="utf-8", newline="\n") as f: f.write(txt)


# ---------------------------------------------------------------- avaliacao (leave-one-out)
def fim_reconstruido(r, pular):
    """fim_s da fase 1 de um run fechado por 'concluida' sem o trabalho das fontes puladas: o maior fim de evento (E5/E6 das fontes
    puladas e o Jev das vagas delas fora). Nao adianta as demais sondagens (o slot livre so encurta a fila): estimativa conservadora."""
    lim = r["fim_s"] + 1e-6
    ts = [t for st, it, t in r["ev"] if t <= lim and st != "E7" and not (st in ("E5", "E6") and it in pular)]
    ts += [t for s, t in r["e7"] if t <= lim and s not in pular]
    return max(ts, default=r["fim_s"])


def avaliar(runs, prot, agg, args):
    # evitar: o run avaliado sai da conta
    tot = soma_evitar(runs)
    sond = puladas = comp_tot = comp_perd = 0
    slot = 0.0
    fims = []
    for r in runs:
        meu = soma_evitar([r])
        lista = set()
        for k, t in tot.items():
            if k in prot: continue
            m = meu.get(k) or {"sondagens": 0, "relev": 0, "comp": 0}
            if t["sondagens"] - m["sondagens"] >= args.min_sondagens and not (t["relev"] - m["relev"]) and not (t["comp"] - m["comp"]):
                lista.add(k)
        pular = set()
        for l in r["linhas"]:
            if not l["sondado"]: continue
            sond += 1; comp_tot += l["comp"]
            if l["key"] in lista and not set(l["origem"]) & set(ORIGENS_ISENTAS):
                puladas += 1; comp_perd += l["comp"]; slot += l["slot_s"]; pular.add(l["key"])
        if r["fechou_por"] == "concluida" and r["fim_s"] is not None:
            fims.append((r["fim_s"], fim_reconstruido(r, set()), fim_reconstruido(r, pular)))
    med = lambda xs: round(statistics.median(xs), 2) if xs else None
    p75 = lambda xs: round(tm.pct(xs, .75), 2) if xs else None
    print(f"\nLOO evitar: {puladas} de {sond} sondagens puladas ({puladas / max(1, sond):.1%}); compativeis perdidas {comp_perd} de "
          f"{comp_tot} ({comp_perd / max(1, comp_tot):.1%}); slot E5 das puladas {slot:.0f} s")
    if fims:
        print(f"fim_s nos {len(fims)} runs fechados por 'concluida': real mediana {med([a for a, _, _ in fims])} s / p75 {p75([a for a, _, _ in fims])} s; "
              f"reconstruido sem pular {med([b for _, b, _ in fims])} / {p75([b for _, b, _ in fims])} s (erro max "
              f"{max(abs(a - b) for a, b, _ in fims):.2f} s); pulando {med([c for _, _, c in fims])} / {p75([c for _, _, c in fims])} s")
    print(f"runs fechados por 'meta': {sum(1 for r in runs if r['fechou_por'] == 'meta')} (fim_s nao muda: a meta chega antes)")
    # prioridade: o proprio perfil sai da conta (todas as rodadas)
    ganho, ja_sond, aparecia, ausente, n_sem = 0.0, 0, 0, 0, 0
    por_id = {}
    for r in runs: por_id.setdefault(r["id"], []).append(r)
    cache = {}
    for r in runs:
        if r["id"] not in cache:
            treino = [x for x in runs if x["id"] != r["id"] and x["area"] == r["area"]]
            pt = soma_prioridade(treino, agg)
            el = sorted(((k, t) for (a, k), t in pt.items() if a == r["area"] and elegivel_prio(t)), key=ordem_prio)[:args.sementes_max]
            cache[r["id"]] = (el, treino)
        el, treino = cache[r["id"]]
        mem = {l["key"] for l in r["linhas"] if {"fonte aprendida", "lista montada"} & set(l["origem"])}
        linhas = {l["key"]: l for l in r["linhas"]}
        for k, t in el:
            if k in mem: continue
            n_sem += 1
            l = linhas.get(k)
            if l and l["sondado"]: ja_sond += 1; continue
            if l: aparecia += 1
            else: ausente += 1
            # estimativa conservadora: mediana das compativeis por aparicao no treino (aparicoes sem compativel contam 0)
            vals = [ll["comp"] for x in treino for ll in x["linhas"] if ll["key"] == k and ll["sondado"]]
            ganho += statistics.median(vals) if vals else 0
    print(f"LOO prioridade: {n_sem} sementes em {len(runs)} runs ({n_sem / max(1, len(runs)):.2f}/run): {ja_sond} ja sondadas no run, "
          f"{aparecia} sondagens novas de fontes que ja apareciam, {ausente} de fontes ausentes; ganho estimado +{ganho:.0f} compativeis "
          f"(+{ganho / max(1, len(runs)):.2f}/run; mediana das compativeis por aparicao no treino)")


def relatorio_areas(runs, agg):
    pt = soma_prioridade(runs, agg)
    areas = sorted({a for a, _ in pt})
    for a in areas:
        top = sorted(((k, t) for (aa, k), t in pt.items() if aa == a and t["compat"]), key=lambda kv: (-kv[1]["compat"], kv[0]))[:5]
        if not top: continue
        print(f"\n{a}")
        for k, t in top:
            print(f"  {k:55s} aparicoes {t['aparicoes']:3d}  runs c/ compat {t['runs_compat']:3d}  compat {t['compat']:4d}"
                  f"  {(t['ats'] or '-') + ' ' + (t['slug'] or '') if t['ats'] else '-'}{'  [prioridade]' if elegivel_prio(t) else ''}")


def main():
    ap = argparse.ArgumentParser(description="Ranking de fontes por area (HANDOFF 6.6-10): gera ranking_fontes.json")
    ap.add_argument("--lotes", default="massa-v88", help="pastas do teste em massa, separadas por virgula (runs/ ou runs.zip + lote.json)")
    ap.add_argument("--min-sondagens", type=int, default=3, help="sondagens sem relevante para a fonte entrar em 'evitar' (padrao 3)")
    ap.add_argument("--validade-dias", type=int, default=30, help="validade de cada entrada a partir da data do run (padrao 30)")
    ap.add_argument("--sementes-max", type=int, default=2, help="entradas de prioridade por area (padrao 2)")
    ap.add_argument("--anterior", default=SAIDA, help="ranking anterior para o merge (padrao: o proprio ranking_fontes.json)")
    ap.add_argument("--sem-anterior", action="store_true", help="recalcula do zero, sem merge com o anterior")
    ap.add_argument("--saida", default=SAIDA, help="arquivo de saida (padrao ranking_fontes.json)")
    ap.add_argument("--avaliar", action="store_true", help="imprime o leave-one-out das duas regras e o fim_s reconstruido")
    ap.add_argument("--areas", action="store_true", help="imprime o top-5 de fontes por area")
    ap.add_argument("--dry", action="store_true", help="nao grava a saida")
    args = ap.parse_args()
    anterior = {}
    if not args.sem_anterior and args.anterior and os.path.exists(args.anterior):
        try: anterior = json.load(open(args.anterior, encoding="utf-8"))
        except Exception as e: sys.exit(f"--anterior {args.anterior} invalido ({type(e).__name__}); use --sem-anterior")
        if not isinstance(anterior.get("_agregados"), dict):
            sys.exit(f"--anterior {args.anterior} sem _agregados (formato antigo): use --sem-anterior com todos os lotes")
    ag = anterior.get("_agregados") or novo_agregado()
    for x in ("runs", "chaves", "area_chave"): ag.setdefault(x, [] if x == "runs" else {})
    if any(len(x) != 4 for x in ag["runs"]):
        sys.exit(f"--anterior {args.anterior}: _agregados.runs sem criado_em (formato da rodada 3): use --sem-anterior com todos os lotes")
    lotes_meta = {(x["pasta"], x.get("criado_em")): x for x in (anterior.get("_meta") or {}).get("lotes") or []
                  if isinstance(x, dict) and x.get("pasta")}
    agg, runs = agregadores(), []
    for p in [x.strip() for x in args.lotes.split(",") if x.strip()]:
        pasta = p if os.path.isabs(p) else os.path.join(HERE, p)
        info, rs = ler_lote(pasta)
        novos, ja = agregar(ag, rs)
        print(f"{info['pasta']}: {info['runs']} runs ({info['afetados']} afetados pela manutencao do BNE/Trabalha Brasil), commit {info['commit']}; "
              f"{novos} somados" + (f", {ja} ja contados no anterior (pulados)" if ja else ""))
        runs += rs
        lk = (info["pasta"], info["criado_em"])
        if novos or lk not in lotes_meta: lotes_meta[lk] = info
    out = gerar(ag, list(lotes_meta.values()), agg, args)
    prot = set(out["protegidos"])
    ev, pr = out["evitar"], out["prioridade"]
    print(f"evitar: {len(ev)} fontes, {sum(v['sondagens'] for v in ev.values())} sondagens "
          f"({sum(v['sondagens'] for v in ev.values()) / max(1, len(ag['runs'])):.1f} por run); vence de {min((v['vence'] for v in ev.values()), default='-')} "
          f"a {max((v['vence'] for v in ev.values()), default='-')}; {out['_meta']['vencidas_fora']} vencidas fora")
    print("   maiores: " + ", ".join(f"{k} ({v['sondagens']})" for k, v in list(ev.items())[:8]))
    sond = {k for k in prot if ag["chaves"][k]["sondagens"]}
    print(f"protegidas: {len(prot)} chaves vistas nos runs, {len(sond)} sondadas (nunca entram na lista evitar)")
    print(f"prioridade: {sum(len(v) for v in pr.values())} entradas em {len(pr)} areas; vence de "
          f"{min((e['vence'] for v in pr.values() for e in v.values()), default='-')} a {max((e['vence'] for v in pr.values() for e in v.values()), default='-')}")
    for a, ks in pr.items():
        for k, e in ks.items():
            print(f"   {a}: {k} -> {e['ats']} {e['slug']} ({e['aparicoes']}/{e['runs_compat']}/{e['compat']})")
    if args.avaliar: avaliar(runs, prot, agg, args)
    if args.areas: relatorio_areas(runs, agg)
    if not args.dry:
        gravar(out, ag, args.saida)
        print(f"gravado {args.saida}")


if __name__ == "__main__":
    main()
