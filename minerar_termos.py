"""HANDOFF 6.6-5: termos de busca por (area, nivel) a partir dos titulos que o Jev julgou relevantes (fit >= 0,7) num lote em massa.

Cada titulo vira um termo normalizado no formato que o motor usa na Gupy (sem acento, preposicao, empresa, cidade/UF, nivel, codigos e
ruido como "banco de talentos", "PCD", "2027"; ate 3 palavras): o titulo e partido nos separadores ("-", "|", "(", "/"...) e vale o
trecho com radical da area (ou o 1o trecho). Vagas repetidas (mesma URL) contam 1x por (area, nivel).
BNE/Trabalha Brasil so entram nos runs em que estavam no ar (sentinela do lote ou inferencia retroativa, teste_massa.sentinela_retro).

Saida (JSON): por chave do banco de sinonimos ("area|nivel|BR", a mesma de descoberta.cache_key), os termos candidatos com suporte
(vagas, empresas, runs, fontes), precisao na area (relevantes / classificadas com o mesmo termo, todos os niveis), outras areas em que o
termo tambem foi relevante, exemplos; e os termos atuais (area + planejador) com quantas relevantes da Gupy cada um trouxe.
O item 6 (validar_termos.py) conta cada candidato na Gupy por UF.

Uso:
  python minerar_termos.py                         # massa-v88/runs.zip -> termos/candidatos.json
  python minerar_termos.py --dir massa --saida termos/candidatos-v86.json
"""
import argparse, collections, json, os, re, sys, zipfile

import descoberta as d
import teste_massa as tm

FIT_MIN = 0.7
MIN_VAGAS, MIN_EMPRESAS = 2, 2  # candidato "passa" com >= 2 vagas distintas de >= 2 empresas (ou de 2 runs, quando a empresa e oculta)
MAX_PALAVRAS = d.TERM_MAX_WORDS
AGREGADORES = tuple(tm.SENTINELAS)  # bne.com.br, trabalhabrasil.com.br
CONECTIVOS = {"ao", "aos", "pela", "pelo", "pelas", "pelos", "sua", "seu", "ou", "e", "nosso", "nossa"}
# sozinhos nao identificam a area (alem de descoberta.SHORTEN_STOP)
GENERICO = d.SHORTEN_STOP | {"professor", "professora", "professores", "docente", "docentes", "educador", "educadora"}
EMPRESA_OCULTA = {"empresa confidencial", "confidencial", "sigilosa", "empresa sigilosa", ""}

# niveis e tipos de contrato (o nivel vai pelo perfil; o estagio usa o filtro de tipo da Gupy, sem a palavra no termo)
NIVEL_TOK = {"junior", "jr", "pleno", "pl", "senior", "sr", "i", "ii", "iii", "iv", "v", "vi", "a", "b", "c", "estagio", "estagiario",
             "estagiarios", "estagiaria", "estagiarias", "estagiarie", "trainee", "aprendiz", "jovem", "nivel", "trainees"}
RUIDO_TOK = {"banco", "talentos", "talento", "reserva", "cadastro", "vaga", "vagas", "oportunidade", "oportunidades", "afirmativa",
             "afirmativo", "exclusiva", "exclusivo", "pcd", "pcds", "deficiencia", "pessoa", "pessoas", "negras", "negros", "pretas", "mulheres",
             "mulher", "temporario", "temporaria", "temporarios", "efetivo", "efetiva", "prazo", "determinado", "indeterminado", "urgente",
             "contratacao", "imediata", "programa", "processo", "seletivo", "edital", "selecao", "inscricoes", "inscricao", "nube", "oe",
             "cdd", "unidade", "unidades", "filial", "regiao", "regional", "polo", "campus", "sede", "matriz", "zona", "norte", "sul",
             "leste", "oeste", "brasil", "home", "office", "remoto", "remota", "hibrido", "hibrida", "presencial", "turno",
             "noturno", "noturna", "diurno", "diurna", "integral", "periodo", "manha", "tarde", "noite", "escala", "horista",
             "intermitente", "freelancer", "freela", "extra", "extras", "feriado", "feriados", "fim", "semana", "sabado", "domingo",
             "ate", "todos", "estados", "brasileiros", "nacional", "novo", "nova", "novos", "novas", "abertas", "aberta",
             "ensino", "superior", "medio", "completo", "cursando", "formado", "formada", "graduacao", "graduado", "graduada",
             "clt", "pj", "mei", "cooperado", "exclusividade", "imediato", "inicio", "contrato", "substituicao", "licenca", "maternidade",
             "cr", "id", "cod", "codigo", "ref", "req", "job", "vacancy", "uf", "rede", "grupo", "afirmativas",
             "obrigatorio", "obrigatoria", "elas", "eles", "todes", "lgbtqia", "lgbt", "diversidade", "inclusao", "inclusiva", "beneficios", "salario", "bonus"}
SEP = re.compile(r"\s(?:ou|e)\s|\s[-\u2013\u2014]\s|[|:;,\[\]()\u2013\u2014!?+*#\"]|\s/\s|/|(?<=[a-z]{4})-(?=[a-z0-9])|(?<=[a-z])-(?=\d)|(?<=\d)-|\s-|-\s")


def toks(s):
    return re.findall(r"[a-z0-9]+", d.norm(s))


def chave(ws):
    """Chave de agrupamento: genero dobrado na ultima letra ('tecnica' == 'tecnico', 'enfermeira' == 'enfermeiro')."""
    return " ".join(w[:-1] + "o" if len(w) > 3 and w.endswith("a") else w for w in ws)


def radicais_area(area, cargos):
    gen = d.SHORTEN_STOP | {"professor", "professora", "docente", "operador", "operadora", "atendente", "ajudante", "agente"}
    return {w[:5] for w in toks(area + " " + " ".join(cargos)) if len(w) > 3 and w not in gen and w not in d.STOP_TERM}


def lugares(j, prof):
    """Frases de lugar a remover do titulo: cidade/UF da vaga e do perfil, estados, cidades grandes."""
    out = set(d.BR_CIDADES) | {d.norm(v) for v in d.UF_STATE.values()}
    for s in (j.get("city"), j.get("uf"), prof.get("cidade"), (j.get("location") or "").split(",")[0]):
        n = " ".join(toks(s or ""))
        if len(n) > 2: out.add(n)
    return sorted(out, key=len, reverse=True)


UFS = {k.lower() for k in d.UF_STATE}


def sem_empresa(ws, emp, rad):
    """Tira do trecho o nome da empresa so quando ele aparece em sequencia (tokens significativos de descoberta.company_key, ou o slug
    colado: 'coco bambu' -> 'cocobambu'), e nunca palavra com radical da area ('Rede Batista de Educacao' nao tira 'educacao')."""
    if not emp: return ws
    sig = [i for i, w in enumerate(ws) if w in d.company_key(w)]  # posicoes de tokens que contam no nome da empresa
    fora = set()
    for k in range(len(sig) - len(emp) + 1):
        if [ws[i] for i in sig[k:k + len(emp)]] == emp: fora |= set(sig[k:k + len(emp)])
    for n in (3, 2, 1):
        for i in range(len(ws) - n + 1):
            if "".join(ws[i:i + n]) in emp and (n > 1 or len(emp) == 1): fora |= set(range(i, i + n))
    return [w for i, w in enumerate(ws) if i not in fora or w[:5] in rad]


def termo(j, prof, rad):
    """(palavras do termo, trecho escolhido) ou (None, motivo)."""
    t = d.norm(j.get("title") or "")
    t = re.sub(r"\(\s*(a|o|as|os|e|es)\s*\)", "", t)                          # genero: enfermeiro(a), (o)
    t = re.sub(r"\b([a-z]{3,})(a|o)\s*\((o|a)\)", r"\1o", t)                   # estagiaria(o)
    t = re.sub(r"\b([a-z]{3,})/(a|o|as|os)\b", r"\1", t)                       # vendedor/a
    t = re.sub(r"\b([a-z]{1,3})/([a-z]{1,3})\b", r"\1 \2", t)                  # ux/ui, rh/dp
    t = re.sub(r"\b([a-z]+)(a|o)/([a-z]+)(o|a)\b", lambda m: m.group(1) + m.group(2) if m.group(1) == m.group(3) else m.group(0), t)
    emp = d.company_key(j.get("company") or "")
    lug = lugares(j, prof)
    trechos = []
    for seg in SEP.split(t):
        s = " " + " ".join(toks(seg)) + " "
        for l in lug: s = s.replace(" " + l + " ", " ")
        ws = [w for w in s.split() if not w.isdigit() and not re.fullmatch(r"\d+[a-z]{0,2}|[a-z]\d+\w*", w)]
        ws = sem_empresa(ws, emp, rad)
        ws = [w for w in ws if w not in NIVEL_TOK and w not in RUIDO_TOK and w not in UFS]
        ws = [w for w in ws if w not in d.STOP_TERM and w not in CONECTIVOS and len(w) > 1]
        if ws: trechos.append(ws)
    if not trechos: return None, "vazio"
    hits = [sum(1 for w in ws if w[:5] in rad) for ws in trechos]
    ws = trechos[hits.index(max(hits))] if max(hits) else trechos[0]
    ws = ws[:MAX_PALAVRAS]
    if not any(w not in GENERICO for w in ws): return None, "so generico"
    return ws, " ".join(ws)


def host(j):
    s = j.get("source") or ""
    return next((h for h in AGREGADORES if h in s), None)


def origem(j):
    s = j.get("source") or ""
    if s == "gupy-portal": return "gupy"
    for h in ("bne", "trabalhabrasil", "melhoresempregos", "empregos.com.br"):
        if h in s: return h
    return "gupy-empresa" if "gupy" in s else "outros"


def ler_runs(pasta):
    zp, rd = os.path.join(pasta, "runs.zip"), os.path.join(pasta, "runs")
    if os.path.exists(zp):
        z = zipfile.ZipFile(zp)
        for n in sorted(z.namelist()):
            if n.endswith(".json"): yield n, json.loads(z.read(n))
    elif os.path.isdir(rd):
        for n in sorted(os.listdir(rd)):
            if n.endswith(".json"): yield n, json.load(open(os.path.join(rd, n), encoding="utf-8"))
    else:
        sys.exit(f"sem {zp} nem {rd}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", default=tm.LOTE_PADRAO)
    ap.add_argument("--saida", default=os.path.join("termos", "candidatos.json"))
    a = ap.parse_args()
    perfis = {p["profile"]["area"]: p["cargos"] for p in tm.carregar_perfis()}
    rad = {ar: radicais_area(ar, cg) for ar, cg in perfis.items()}

    niveis_area = collections.defaultdict(set)
    for p in tm.carregar_perfis(): niveis_area[p["profile"]["area"]].add(p["profile"]["nivel"] or "")

    # por AREA (o termo vale para todos os niveis: o motor tira a palavra do nivel e o estagio usa o filtro de tipo da Gupy);
    # cada (area, nivel) tem 1 perfil e 1-2 runs, pouco para separar o vocabulario por nivel. A contagem por nivel fica no candidato.
    cand = collections.defaultdict(lambda: collections.defaultdict(lambda: {
        "vagas": set(), "empresas": set(), "runs": set(), "fontes": collections.Counter(), "superficie": collections.Counter(),
        "niveis": collections.Counter(), "exemplos": [], "local_ok": 0}))
    classif = collections.defaultdict(lambda: collections.defaultdict(dict))  # area -> chave -> url -> relevante?
    atuais = collections.defaultdict(lambda: collections.defaultdict(set))   # area -> termo -> urls relevantes da Gupy
    planejados = collections.defaultdict(collections.Counter)                 # area -> termo -> runs que o consultaram
    st = collections.Counter()
    runs_info = []
    for nome, D in ler_runs(a.dir):
        r = D["runs"][0]
        prof = r["profile"]
        area, nivel = prof["area"], prof.get("nivel") or ""
        sen = tm.sentinela_retro(D, d)
        fora = {h for h, v in sen.items() if v == "fora"}
        runs_info.append({"run": nome, "area": area, "nivel": nivel, "fora_do_ar": sorted(fora)})
        for t in d.gupy_terms(prof, (r.get("plan") or {}).get("terms_pt") or []): planejados[area][t] += 1
        for j in r.get("vagas") or []:
            fit = j.get("fit")
            if fit is None: continue
            if host(j) in fora:
                st["descartada_agregador_fora_do_ar"] += 1; continue
            url = j.get("url") or f"{j.get('title')}|{j.get('company')}"
            rel = fit >= FIT_MIN
            if rel and origem(j) == "gupy" and j.get("term"): atuais[area][j["term"]].add(url)
            ws, info = termo(j, prof, rad.get(area, set()))
            if ws is None:
                if rel: st["relevante_sem_termo_" + info] += 1
                continue
            ck = chave(ws)
            classif[area][ck][url] = classif[area][ck].get(url, False) or rel
            if not rel: continue
            st["relevante_com_termo"] += 1
            c = cand[area][ck]
            if url in c["vagas"]: continue
            c["vagas"].add(url); c["runs"].add(nome); c["fontes"][origem(j)] += 1; c["superficie"][info] += 1; c["niveis"][nivel] += 1
            emp = d.norm(j.get("company") or "")
            if emp not in EMPRESA_OCULTA: c["empresas"].add(emp)
            c["local_ok"] += j.get("local_ok") is True
            if len(c["exemplos"]) < 4 and j["title"] not in c["exemplos"]: c["exemplos"].append(j["title"])

    rel_areas = collections.defaultdict(set)
    for area, ts in cand.items():
        for ck in ts: rel_areas[ck].add(area)
    out = {"_nota": "Gerado por minerar_termos.py (HANDOFF 6.6-5). termo = forma consultada na Gupy (sem acento/preposicao), por area "
                    "(todos os niveis; 'niveis' = vagas por nivel do perfil). precisao_area = relevantes / classificadas com o mesmo termo na area. "
                    f"passa = suporte minimo ({MIN_VAGAS} vagas e {MIN_EMPRESAS} empresas ou runs). coberto_por = termo mais curto que ja traz "
                    "estas vagas (a Gupy exige todas as palavras) e tem ao menos o mesmo suporte; um termo curto mais fraco nao cobre ('artes' nao cobre 'professor artes'). Falta o item 6 (contagem na Gupy por UF) e a revisao do Victor.",
           "lote": a.dir, "fit_min": FIT_MIN, "estatisticas": dict(st),
           "runs_com_agregador_fora_do_ar": sum(1 for x in runs_info if x["fora_do_ar"]), "runs": len(runs_info), "areas": {}}
    for area in sorted(set(cand) | set(planejados), key=d.norm):
        lst = []
        for ck, c in cand[area].items():
            cl = classif[area][ck]
            n_emp = len(c["empresas"])
            lst.append({"termo": c["superficie"].most_common(1)[0][0], "chave": ck, "variantes": sorted(c["superficie"]),
                        "vagas": len(c["vagas"]), "empresas": n_emp, "runs": len(c["runs"]), "niveis": dict(c["niveis"]),
                        "local_ok": c["local_ok"], "fontes": dict(c["fontes"]),
                        "precisao_area": round(sum(cl.values()) / len(cl), 2), "classificadas_area": len(cl),
                        "outras_areas": sorted(rel_areas[ck] - {area}),
                        "passa": len(c["vagas"]) >= MIN_VAGAS and (n_emp >= MIN_EMPRESAS or len(c["runs"]) >= MIN_EMPRESAS),
                        "coberto_por": None, "exemplos": c["exemplos"]})
        base = [x for x in lst if x["passa"]]
        for x in lst:
            ws = set(x["chave"].split())
            sub = [y for y in base if y is not x and set(y["chave"].split()) < ws and y["vagas"] >= x["vagas"]]
            if sub: x["coberto_por"] = min(sub, key=lambda y: (len(y["chave"].split()), -y["vagas"]))["termo"]
        lst.sort(key=lambda x: (-x["passa"], x["coberto_por"] is not None, -x["vagas"], -x["empresas"], x["termo"]))
        for x in lst: del x["chave"]
        uteis = {t: len(u) for t, u in atuais[area].items()}
        out["areas"][area] = {
            "chaves_banco": [d.cache_key({"area": area, "nivel": n, "pais": "Brasil", "pais_codigo": "BR"}) for n in sorted(niveis_area[area])],
            "candidatos": lst,
            "termos_atuais": {t: {"runs": n, "relevantes_gupy": uteis.get(t, 0)}
                              for t, n in sorted(planejados[area].items(), key=lambda kv: (-uteis.get(kv[0], 0), -kv[1]))}}
    os.makedirs(os.path.dirname(a.saida) or ".", exist_ok=True)
    json.dump(out, open(a.saida, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    g = out["areas"]
    nucleo = {k: [x for x in v["candidatos"] if x["passa"] and not x["coberto_por"]] for k, v in g.items()}
    print(f"{len(runs_info)} runs ({out['runs_com_agregador_fora_do_ar']} com BNE/TB fora do ar), {len(g)} areas -> {a.saida}")
    print("estatisticas:", dict(st))
    print(f"candidatos: {sum(len(v['candidatos']) for v in g.values())}; passam o suporte: "
          f"{sum(1 for v in g.values() for x in v['candidatos'] if x['passa'])}; nucleo (passam e nao cobertos): "
          f"{sum(map(len, nucleo.values()))}; areas sem nucleo: {[k for k, v in nucleo.items() if not v]}")
    for k, v in g.items():
        uteis_at = sum(1 for t in v["termos_atuais"].values() if t["relevantes_gupy"])
        top = ", ".join(f"{x['termo']} ({x['vagas']})" for x in nucleo[k][:6])
        print(f"  {k:32s} nucleo {len(nucleo[k]):2d} | atuais uteis {uteis_at:2d}/{len(v['termos_atuais']):2d} | {top}")


if __name__ == "__main__":
    main()
