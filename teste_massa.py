"""Teste em massa do motor de descoberta: 268 perfis estratificados (67 areas x nivel x regiao x modo) + 45 repeticoes.

Criterio de acerto por perfil: >= 10 vagas relevantes compativeis com o local (funil.relevantes_local_ok) ao fim da fase 2.
Tamanho da amostra: 268 perfis estimam a taxa de acerto com margem de ~+-6 pontos (IC 95%) e provam "acerto >= 70%" com
poder de ~98% se a taxa real for 80% (os 120 primeiros, as 30 areas originais, sozinhos: ~+-9 pontos e poder de 80%). Cada perfil roda num subprocesso (falha/trava nao derruba o lote)
e o resumo vai para massa-v88/resumo.jsonl (LOTE_PADRAO), entao o lote pode ser interrompido e retomado. A pasta guarda em lote.json
a impressao digital dos perfis: com outro conjunto de perfis (ou pasta antiga sem lote.json, como massa/ e massa-v87/) o lote nao roda.

Uso:
  python teste_massa.py --gerar-perfis                        # (re)escreve perfis_massa.json (deterministico)
  python teste_massa.py --planner openai                      # lote real em massa-v88/ (Jev real; ~US$ 0,003 por perfil)
  python teste_massa.py --sim --limite 8                      # validacao local em massa-sim/: Jev e planejador simulados, caches isolados
  python teste_massa.py --analisar                            # gera massa-v88/relatorio-massa.html a partir do resumo (--dir massa para o v8.6)
"""
import argparse, datetime, hashlib, html, json, math, os, random, re, statistics, subprocess, sys, time, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
PERFIS_FILE = os.path.join(HERE, "perfis_massa.json")
LOTE_PADRAO = "massa-v88"  # pasta padrao do lote real (massa/ = lote v8.6, massa-v87/ = v8.7); o simulado usa massa-sim/
CRITERIO = 10
REPETIR_A_CADA = 6  # 1 em cada 6 perfis roda 2x (45 repeticoes em 268; 20 nos 120 primeiros)

# (grupo, area, cargos (titulos reais de vaga; plano de reserva e Jev simulado), operacional, remoto_possivel)
AREAS = [
    ("saude", "Enfermagem", ["enfermeiro", "enfermeiro assistencial", "enfermeiro uti"], False, False),
    ("saude", "Fisioterapia", ["fisioterapeuta"], False, False),
    ("saude", "Farmácia", ["farmaceutico"], False, False),
    ("saude", "Técnico de Enfermagem", ["tecnico de enfermagem"], True, False),
    ("saude", "Psicologia", ["psicologo"], False, False),
    ("saude", "Nutrição", ["nutricionista"], False, False),
    ("ti", "Desenvolvimento de Software", ["desenvolvedor", "programador"], False, True),
    ("ti", "Ciência de Dados", ["cientista de dados", "analista de dados"], False, True),
    ("ti", "Suporte de TI", ["suporte tecnico", "analista de suporte", "tecnico de informatica"], False, False),
    ("ti", "Design UX/UI", ["ux designer", "designer de produto", "ui designer"], False, True),
    ("engenharia", "Engenharia Civil", ["engenheiro civil"], False, False),
    ("engenharia", "Engenharia Mecânica", ["engenheiro mecanico"], False, False),
    ("engenharia", "Engenharia Elétrica", ["engenheiro eletricista", "engenheiro eletrico"], False, False),
    ("engenharia", "Engenharia de Produção", ["engenheiro de producao", "analista de producao"], False, False),
    ("engenharia", "Engenharia Aeroespacial", ["engenheiro aeroespacial", "engenheiro aeronautico"], False, True),
    ("engenharia", "Agronomia", ["engenheiro agronomo", "agronomo"], False, False),
    ("negocios", "Contabilidade", ["contador", "analista contabil", "assistente contabil"], False, False),
    ("negocios", "Recursos Humanos", ["analista de rh", "recursos humanos", "departamento pessoal"], False, True),
    ("negocios", "Marketing Digital", ["analista de marketing", "marketing digital"], False, True),
    ("negocios", "Vendas", ["vendedor", "consultor de vendas", "representante comercial", "promotor de vendas"], True, False),
    ("negocios", "Administração", ["assistente administrativo", "auxiliar administrativo", "analista administrativo"], False, False),
    ("negocios", "Finanças", ["analista financeiro", "assistente financeiro"], False, False),
    ("negocios", "Logística", ["analista de logistica", "assistente de logistica", "auxiliar de logistica", "estoquista", "almoxarife",
                               "operador de empilhadeira"], False, False),
    ("negocios", "Direito", ["advogado"], False, False),
    ("educacao", "Pedagogia", ["professor", "pedagogo"], False, False),
    ("operacional", "Eletricista", ["eletricista"], True, False),
    ("operacional", "Mecânico de Manutenção", ["mecanico", "mecanico de manutencao", "tecnico de manutencao"], True, False),
    ("operacional", "Motorista", ["motorista"], True, False),
    ("operacional", "Cozinha", ["cozinheiro", "auxiliar de cozinha"], True, False),
    ("operacional", "Atendimento ao Cliente", ["atendente", "operador de telemarketing", "atendimento ao cliente"], True, True),
    # areas novas (HANDOFF 6.4) entram no fim: os 120 primeiros perfis (ids, nivel, cidade, modo, repetir) nao mudam
    ("operacional", "Varejo", ["operador de caixa", "atendente de loja", "repositor", "acougueiro"], True, False),
    ("saude", "Medicina", ["medico", "medico plantonista", "medico clinico geral"], False, False),
    ("operacional", "Serviços Gerais e Limpeza", ["auxiliar de servicos gerais", "auxiliar de limpeza", "faxineiro"], True, False),
    ("engenharia", "Qualidade", ["analista de qualidade", "inspetor de qualidade", "tecnico de qualidade"], False, False),
    ("negocios", "Recepção e Secretariado", ["recepcionista", "secretaria", "secretaria executiva"], True, False),
    ("engenharia", "Segurança do Trabalho", ["tecnico de seguranca do trabalho", "engenheiro de seguranca do trabalho"], False, False),
    ("negocios", "Gestão de Projetos", ["analista de projetos", "gerente de projetos", "coordenador de projetos"], False, True),
    ("operacional", "Produção Industrial", ["auxiliar de producao", "operador de producao", "operador de maquinas", "embalador"], True, False),
    ("negocios", "Compras", ["comprador", "analista de compras", "assistente de compras"], False, False),
    ("negocios", "Auditoria", ["auditor", "auditor interno", "analista de auditoria"], False, False),
    ("saude", "Veterinária", ["medico veterinario", "veterinario"], False, False),
    ("negocios", "Economia", ["economista", "analista economico"], False, True),
    ("saude", "Biomedicina", ["biomedico"], False, False),
    ("operacional", "Portaria e Vigilância", ["porteiro", "controlador de acesso", "vigilante"], True, False),
    ("saude", "Educação Física", ["professor de educacao fisica", "profissional de educacao fisica", "personal trainer"], False, False),
    ("engenharia", "Química", ["quimico", "tecnico em quimica", "analista quimico"], False, False),
    ("operacional", "Garçom e Bar", ["garcom", "barman", "atendente de bar"], True, False),
    ("ti", "Segurança da Informação", ["analista de seguranca da informacao", "analista de ciberseguranca"], False, True),
    ("saude", "Fonoaudiologia", ["fonoaudiologo"], False, False),
    # professor do Fund. II/Medio: uma area por disciplina (infantil/Fund. I ficam em Pedagogia)
    ("educacao", "Professor de Matemática", ["professor de matematica"], False, False),
    ("educacao", "Professor de Português", ["professor de portugues"], False, False),
    ("educacao", "Professor de Inglês", ["professor de ingles"], False, True),
    ("educacao", "Professor de Espanhol", ["professor de espanhol"], False, True),
    ("educacao", "Professor de História", ["professor de historia"], False, False),
    ("educacao", "Professor de Geografia", ["professor de geografia"], False, False),
    ("educacao", "Professor de Física", ["professor de fisica"], False, False),
    ("educacao", "Professor de Química", ["professor de quimica"], False, False),
    ("educacao", "Professor de Biologia", ["professor de biologia"], False, False),
    ("educacao", "Professor de Filosofia", ["professor de filosofia"], False, False),
    ("educacao", "Professor de Sociologia", ["professor de sociologia"], False, False),
    ("educacao", "Professor de Artes", ["professor de artes"], False, False),
    # Novo CAGED (top admissoes)
    ("operacional", "Construção Civil", ["servente de obras", "pedreiro", "ajudante de obras"], True, False),
    ("operacional", "Lanchonete e Alimentação", ["atendente de lanchonete", "atendente de restaurante", "chapeiro"], True, False),
    ("operacional", "Trabalho Agropecuário", ["trabalhador rural", "auxiliar agricola", "tratorista", "operador de maquinas agricolas"], True, False),
    ("operacional", "Manutenção Predial e Zeladoria", ["oficial de manutencao", "auxiliar de manutencao predial", "zelador"], True, False),
    ("operacional", "Frentista", ["frentista"], True, False),
    ("operacional", "Soldagem e Metalurgia", ["soldador", "caldeireiro", "serralheiro"], True, False),
]
_SEM = [""]  # sem senioridade (nao qualificados e professor): o perfil nao tem nivel e o id fica sem a parte do nivel
# niveis validos por area; sem entrada = padrao (operacional: JUNIOR/PLENO/SENIOR/JUNIOR; demais: ESTAGIO/JUNIOR/PLENO/SENIOR)
NIVEIS = {"Varejo": _SEM, "Serviços Gerais e Limpeza": _SEM, "Portaria e Vigilância": _SEM,
          "Garçom e Bar": _SEM, "Lanchonete e Alimentação": _SEM, "Frentista": _SEM,
          "Recepção e Secretariado": ["JUNIOR", "PLENO"], "Produção Industrial": ["JUNIOR", "PLENO"],
          "Construção Civil": ["JUNIOR", "PLENO"], "Trabalho Agropecuário": ["JUNIOR", "PLENO"],
          "Manutenção Predial e Zeladoria": ["JUNIOR", "PLENO", "SENIOR"], "Soldagem e Metalurgia": ["JUNIOR", "PLENO", "SENIOR"],
          "Medicina": ["JUNIOR", "PLENO", "SENIOR"], "Biomedicina": ["JUNIOR", "PLENO", "SENIOR"],
          "Fonoaudiologia": ["JUNIOR", "PLENO", "SENIOR"], "Segurança da Informação": ["JUNIOR", "PLENO", "SENIOR"],
          "Educação Física": ["ESTAGIO", "JUNIOR", "PLENO"],  # ha estagio de licenciatura; "professor senior" = 0 na Gupy
          **{a[1]: _SEM for a in AREAS if a[1].startswith("Professor de ")}}
# 30 cidades intercaladas por regiao (SE, NE, S, CO, N): perfis seguidos da mesma area caem em regioes diferentes
CIDADES = [
    ("São Paulo", "SP", "SE", "capital"), ("Recife", "PE", "NE", "capital"), ("Curitiba", "PR", "S", "capital"),
    ("Goiânia", "GO", "CO", "capital"), ("Manaus", "AM", "N", "capital"),
    ("Campinas", "SP", "SE", "interior"), ("Feira de Santana", "BA", "NE", "interior"), ("Joinville", "SC", "S", "interior"),
    ("Rio Verde", "GO", "CO", "interior"), ("Santarém", "PA", "N", "interior"),
    ("Rio de Janeiro", "RJ", "SE", "capital"), ("Salvador", "BA", "NE", "capital"), ("Porto Alegre", "RS", "S", "capital"),
    ("Brasília", "DF", "CO", "capital"), ("Belém", "PA", "N", "capital"),
    ("Ribeirão Preto", "SP", "SE", "interior"), ("Campina Grande", "PB", "NE", "interior"), ("Londrina", "PR", "S", "interior"),
    ("Anápolis", "GO", "CO", "interior"), ("Marabá", "PA", "N", "interior"),
    ("Belo Horizonte", "MG", "SE", "capital"), ("Fortaleza", "CE", "NE", "capital"), ("Florianópolis", "SC", "S", "capital"),
    ("Campo Grande", "MS", "CO", "capital"), ("Palmas", "TO", "N", "capital"),
    ("Uberlândia", "MG", "SE", "interior"), ("Petrolina", "PE", "NE", "interior"), ("Caxias do Sul", "RS", "S", "interior"),
    ("Rondonópolis", "MT", "CO", "interior"), ("Ji-Paraná", "RO", "N", "interior"),
]
# perfis dos relatorios R1-R15 entram no lote (continuidade): na linha da area com o mesmo nivel, troca cidade/modo
FIXOS = {"Enfermagem": ("PLENO", "Goiânia", "PRESENCIAL"),
         "Agronomia": ("PLENO", "Goiânia", "PRESENCIAL_OU_HIBRIDO"),
         "Engenharia Aeroespacial": ("ESTAGIO", None, "REMOTO")}


def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def gerar_perfis():
    out = []
    for a, (grupo, area, cargos, oper, remoto) in enumerate(AREAS):
        niveis = NIVEIS.get(area) or (["JUNIOR", "PLENO", "SENIOR", "JUNIOR"] if oper else ["ESTAGIO", "JUNIOR", "PLENO", "SENIOR"])
        for r in range(4):
            nivel, (cid, uf, reg, porte) = niveis[(a + r) % len(niveis)], CIDADES[(a * 4 + r) % len(CIDADES)]
            modo = "PRESENCIAL_OU_HIBRIDO" if grupo in ("ti", "negocios") else "PRESENCIAL"
            fixo = FIXOS.get(area)
            if remoto and r == 3 and not (fixo and fixo[1] is None): cid, modo = None, "REMOTO"
            if fixo and fixo[0] == nivel:
                _, cid0, modo = fixo
                if cid0: cid, uf, reg, porte = next(c for c in CIDADES if c[0] == cid0)
                else: cid = None
            if cid is None: uf, reg, porte, local = None, "remoto", "remoto", "Brasil"
            else: local = f"{cid}, {uf}"
            pid = "-".join(x for x in (slug(area), nivel.lower(), slug(cid or "remoto")) if x)
            out.append({"id": pid, "grupo": grupo, "regiao": reg, "porte": porte, "cargos": cargos,
                        "repetir": len(out) % REPETIR_A_CADA == 0,
                        "profile": {"area": area, "nivel": nivel, "modo": modo, "local": local, "uf": uf, "cidade": cid,
                                    "pais": "Brasil", "pais_codigo": "BR"}})
    assert len({p["id"] for p in out}) == len(out), "ids repetidos"
    json.dump({"_nota": "Gerado por teste_massa.py --gerar-perfis. Criterio de acerto: >= %d compativeis ao fim da fase 2." % CRITERIO,
               "perfis": out}, open(PERFIS_FILE, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return out


def carregar_perfis():
    if not os.path.exists(PERFIS_FILE): return gerar_perfis()
    return json.load(open(PERFIS_FILE, encoding="utf-8"))["perfis"]


def plano_reserva(p):
    """Plano sem IA, a partir dos cargos do perfil: usado pelo planejador simulado e se o E2 real falhar."""
    prof, est = p["profile"], p["profile"]["nivel"] == "ESTAGIO"
    terms = [("estagio " + c if est else c) for c in p["cargos"]]
    onde = prof["cidade"] or "home office"
    c0 = p["cargos"][0]
    return {"familias_adjacentes": [], "terms_pt": terms, "terms_en": [], "employers": [], "source_types": [],
            "web_queries": [f"vagas {c0} {onde}", f"trabalhe conosco {prof['area']} {onde}", f"vaga {c0} {prof['uf'] or 'remoto'}"]}


# ---------------------------------------------------------------- execucao de um perfil (subprocesso)
def _stems(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return {w[:6] for w in re.findall(r"[a-z0-9]+", s) if len(w) > 2 and w not in ("de", "da", "do", "dos", "das", "para", "com")}


def rodar_um(args):
    import descoberta as d
    p = next(x for x in carregar_perfis() if x["id"] == args.um)
    d.USE_ESPERAS = not args.sem_esperas
    d.USE_CURADOS = not args.sem_curados
    d.USE_LISTAS = not args.sem_listas
    d.USE_RANKING = not args.sem_ranking
    d.USE_PRIORIDADE_AREA = args.com_prioridade_area and not args.sem_prioridade_area
    d.SEMENTE_FILTRO_TITULO = args.semente_filtro_titulo
    d.USE_EMPRESAS_PLANO = bool(args.com_empresas_plano)
    d.USE_CADASTRO = bool(args.com_cadastro)
    d.CADASTRO_N = args.cadastro_n
    if args.teto_vagas: d.MAX_JOBS_E7 = args.teto_vagas
    d.JEV_FILA = not args.sem_fila_jev
    d.JEV_BUDGET_USD = args.teto_jev
    d.META_COMPATIVEIS = CRITERIO
    if args.env_file: d.ENV_FILES.insert(0, args.env_file)
    if args.sim:
        # caches isolados: o simulado nao suja o banco de sinonimos nem a memoria de fontes do lote real
        d.CACHE_FILE = os.path.join(args.dir, "sim_cache_areas.json")
        d.FONTES_FILE = os.path.join(args.dir, "sim_cache_fontes.json")
        alvos = [_stems(c) for c in p["cargos"]]
        lat = json.load(open(args.sim_latencia, encoding="utf-8")) if args.sim_latencia else None
        def ask(self, state, questions):
            if lat:
                # HANDOFF 6.6-12: dorme a latencia real do Jev (amostras do massa-v88), sorteada com semente perfil|rodada e a vaga,
                # para a fila e o teto do Jev se comportarem como no lote real e a mesma vaga demorar o mesmo em dois modos (A/B)
                time.sleep(random.Random(hashlib.md5(f"{p['id']}|{args.rodada}|{state}".encode()).hexdigest()).choice(lat))
            m = re.search(r"Job posting: title: (.*?); company:", state)
            t = _stems(m.group(1) if m else "")
            return {k: {"noul": 0.8 if any(a and a <= t for a in alvos) else 0.1} for k in questions}
        def init(self):
            import threading
            self.key, self.tokens, self.lock = None, 0, threading.Lock()
        d.Jev.__init__, d.Jev.ask = init, ask

        class PlannerSim:
            model = "simulado"
            def plan(self, prof, known=()):
                return plano_reserva(p), {"tokens_in": 0, "tokens_out": 0, "usd": 0.0, "servidor_ms": "-", "tentativas": 1}
        planner = PlannerSim()
    else:
        planner = d.Planner(args.planner_model) if args.planner == "openai" else None
    d.SEARCH_PROVIDER = "searxng"
    try: d.SEARCH_KEY = d.read_key("SEARXNG_URL")
    except SystemExit: d.SEARCH_KEY = "http://localhost:8888"
    niche = {"id": p["id"], "titulo": p["id"], "profile": dict(p["profile"]), "plan": plano_reserva(p)}
    jev = d.Jev()
    if args.cassete:
        from cassete import Cassete
        if os.environ.get("PYTHONHASHSEED") != "0":
            # ordem de set/dict de strings muda por processo (ex.: amostra do sitemap): outra URL pedida = miss na fita
            print("   aviso: cassete sem PYTHONHASHSEED=0; o lote ja passa, para --um defina antes de chamar", flush=True)
        d.CASSETE = Cassete(arquivo_fita(args.cassete_dir, p["id"], args.rodada), args.cassete)
    try:
        run = d.run_niche(niche, f"rodada {args.rodada}", jev, planner)
    finally:
        if d.CASSETE is not None: d.CASSETE.salvar()
    out = {"gerado_em": datetime.datetime.now().isoformat(timespec="seconds"), "user_agent": d.UA, "estimativas": d.EST,
           "busca": "searxng", "simulado": bool(args.sim), "ranking": d.ranking_flags(),
           "jev": {"modelo": "simulado" if args.sim else d.JEV_MODEL, "tokens_in": jev.tokens,
                   "usd": 0.0 if args.sim else round(jev.cost(), 6), "teto_usd": d.JEV_BUDGET_USD},
           "runs": [run]}
    if d.CASSETE is not None: out["cassete"] = d.CASSETE.resumo()
    if args.sim_latencia: out["sim_latencia"] = args.sim_latencia
    json.dump(out, open(arquivo_run(args.dir, p["id"], args.rodada), "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def arquivo_run(pasta, pid, rodada):
    return os.path.join(pasta, "runs", f"{pid}-r{rodada}.json")


def arquivo_fita(pasta, pid, rodada):
    return os.path.join(pasta, f"{pid}-r{rodada}.json.gz")


# ---------------------------------------------------------------- resumo de um run
def resumir(p, rodada, path, seg, erro=None):
    base = {"id": p["id"], "rodada": rodada, "grupo": p["grupo"], "area": p["profile"]["area"], "nivel": p["profile"]["nivel"],
            "modo": p["profile"]["modo"], "regiao": p["regiao"], "porte": p["porte"], "duracao_proc_s": round(seg, 1)}
    if erro or not os.path.exists(path):
        return dict(base, erro=erro or "sem arquivo de saida", acerto=False, compat=0)
    D = json.load(open(path, encoding="utf-8"))
    r = D["runs"][0]; f = r["funil"]; m = r["marcos"]
    comp = [j for j in r["vagas"] if j.get("fit_class") == "relevante" and j.get("local_ok") is True]
    gupy = sum(1 for j in comp if "gupy" in (j.get("source") or ""))
    fontes = sorted({j.get("source") for j in comp if j.get("source")})
    cons, ok = f.get("consultas", 0), f.get("consultas_ok", 0)
    # motor de busca degradado devolve o mesmo top-5 para consultas diferentes (visto com so o Bing no SearXNG local);
    # nos relatorios reais R6-R15 isso nunca aconteceu
    tops = {}
    for c in r.get("consultas") or []:
        if c.get("resultados"): tops.setdefault(c["query"], tuple(x.get("url") for x in c["resultados"][:5]))
    cnt = {}
    for t in tops.values(): cnt[t] = cnt.get(t, 0) + 1
    iguais = sum(1 for t in tops.values() if cnt[t] > 1)
    # fontes aceitas que entregaram vagas: o detector de dominio generico (analisar) cruza entre perfis
    aceitas = sorted({c["key"] for c in r.get("candidatos") or [] if c.get("status") == "ACEITO" and "fonte aprendida" not in (c.get("origem") or [])})
    aceitas_compat = sorted(k for k in aceitas if any(j.get("source") == k or k in (j.get("url") or "") for j in comp))
    # HANDOFF 6.6-9: alertas de mudanca de formato dos leitores (InHire, initialData da Solides, Lever) por ATS
    alertas = {}
    for a in r.get("alertas_formato") or []: alertas[a.get("ats") or "?"] = alertas.get(a.get("ats") or "?", 0) + 1
    return dict(base, erro=None, compat=f["relevantes_local_ok"], acerto=f["relevantes_local_ok"] >= CRITERIO,
                compat_fase1=(f.get("fase1") or {}).get("relevantes_compativeis"), relevantes=f["relevantes"],
                fim_s=m.get("fim_s"), fase2_fim_s=m.get("fase2_fim_s"), fontes_validas=f["aceitos_com_vagas"],
                vagas_coletadas=f["vagas_coletadas"], compat_gupy=gupy, compat_outras=len(comp) - gupy, fontes_compat=fontes,
                consultas=cons, consultas_ok=ok, consultas_mesmo_resultado=iguais,
                consultas_degradadas=f.get("consultas_degradadas"), irrelevantes_busca=f.get("irrelevantes"),
                nao_classificadas_teto=f.get("nao_classificadas_teto"), fontes_aceitas=aceitas, fontes_aceitas_compat=aceitas_compat, cidade=p["profile"].get("cidade"),
                ignorados_ranking=f.get("ignorados_ranking"), sementes_ranking=f.get("sementes_ranking"),
                busca_ok=(cons == 0 or ok / cons >= 0.5) and iguais < 2,
                usd=round((r.get("custo") or {}).get("usd", 0) + (r.get("planner") or {}).get("usd", 0), 6),
                planner=(r.get("planner") or {}).get("modo"), simulado=D.get("simulado", False), alertas_formato=alertas,
                **({"cassete": {k: D["cassete"].get(k) for k in ("modo", "requisicoes", "hits", "misses", "reusadas", "gravadas")}}
                   if D.get("cassete") else {}),
                **({"cadastro": f["cadastro"]} if f.get("cadastro") else {}),
                **({"sim_latencia": D["sim_latencia"]} if D.get("sim_latencia") else {}),
                **({"jev_fila": f["fase1"]["jev_fila"], "trocas_teto": f["fase1"].get("trocas_teto")}
                   if "jev_fila" in (f.get("fase1") or {}) else {}))


# ---------------------------------------------------------------- lote
# v8.10: sentinelas dos agregadores que entraram em manutencao na madrugada do lote v8.8 (BNE e Trabalha Brasil); no maximo 1 GET por host
# a cada SENTINELA_TTL_S, com o mesmo detector da sondagem (descoberta.pagina_fora_do_ar)
SENTINELAS = {"bne.com.br": "https://www.bne.com.br/", "trabalhabrasil.com.br": "https://www.trabalhabrasil.com.br/"}
SENTINELA_TTL_S = 300


def sentinela(d, cache):
    """{host: 'ok'|'fora'|'erro'}; cache = {host: (instante, resultado)} reaproveitado por SENTINELA_TTL_S."""
    import requests
    out = {}
    for h, url in SENTINELAS.items():
        t, v = cache.get(h, (None, None))
        if t is None or time.time() - t >= SENTINELA_TTL_S:
            try:
                r = requests.get(url, headers={"User-Agent": d.UA}, timeout=8)
                v = "fora" if d.pagina_fora_do_ar(r.status_code, r.text) else "ok"
            except Exception:
                v = "erro"
            cache[h] = (time.time(), v)
        out[h] = v
    return out


def manter_acordado(ligar):
    """Windows: impede a suspensao do sistema enquanto o lote roda (a tela ainda pode apagar). Sem efeito fora do Windows; nao exige admin."""
    if os.name != "nt": return False
    import ctypes
    ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001
    return bool(ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if ligar else 0)))


def trava_lote(pasta, perfis, padrao=None, flags=None):
    """Amarra a pasta ao conjunto de perfis: grava <pasta>/lote.json na 1a vez e aborta se a pasta ja tem resumo de outro lote
    (sem lote.json, caso de massa/ e massa-v87/, ou com outra impressao digital): a retomada pularia ids ja feitos e somaria o custo antigo.
    `padrao` = pasta padrao do modo (real ou simulado), a 1a sugestao de pasta nova. `flags` = {flag: bool} gravado no lote.json para
    auditoria, junto com o sha1 do ranking_fontes.json em uso (HANDOFF 6.6-10); retomada com flags ou ranking_sha diferentes acrescenta
    {em, flags, ranking_sha} a "retomadas" (o registro original fica)."""
    sha = hashlib.sha256(json.dumps(perfis, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()[:12]
    lj, resumo = os.path.join(pasta, "lote.json"), os.path.join(pasta, "resumo.jsonl")
    atual = json.load(open(lj, encoding="utf-8")) if os.path.exists(lj) else None
    try:
        with open(os.path.join(HERE, "ranking_fontes.json"), "rb") as fh: rk_sha = hashlib.sha1(fh.read()).hexdigest()
    except FileNotFoundError:
        rk_sha = None
    if atual is not None and atual.get("perfis_sha") == sha:
        # retomada com flags ou ranking diferentes do estado em vigor (o original ou a ultima retomada): historico em "retomadas",
        # sem apagar o original
        vigor = (atual.get("retomadas") or [atual])[-1]
        if flags is not None and (vigor.get("flags") != flags or vigor.get("ranking_sha") != rk_sha):
            atual.setdefault("retomadas", []).append({"em": datetime.datetime.now().isoformat(timespec="seconds"), "flags": flags,
                                                      "ranking_sha": rk_sha})
            json.dump(atual, open(lj, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            print(f"   aviso: lote retomado com flags/ranking diferentes do registrado; historico em {lj} (retomadas)", flush=True)
        return atual
    def livre(d_):
        try: return json.load(open(os.path.join(d_, "lote.json"), encoding="utf-8")).get("perfis_sha") == sha
        except FileNotFoundError: return not os.path.exists(os.path.join(d_, "resumo.jsonl"))
    if atual is not None or os.path.exists(resumo):
        padrao = padrao or os.path.join(HERE, LOTE_PADRAO)
        nova = next((d_ for d_ in (padrao, f"{padrao}-{sha[:6]}", f"{pasta}-{sha[:6]}")
                     if os.path.abspath(d_) != os.path.abspath(pasta) and livre(d_)), pasta + "-novo")
        motivo = (f"foi criada para outro conjunto de perfis (perfis_sha {atual.get('perfis_sha')}, {atual.get('n_perfis')} perfis; o atual e {sha}, "
                  f"{len(perfis)} perfis)" if atual is not None else "ja tem resumo.jsonl de um lote antigo e nao tem lote.json")
        sys.exit(f"ABORTADO: a pasta {pasta} {motivo}. Rodar nela misturaria os resultados, pularia ids ja feitos e somaria o custo "
                 f"antigo ao teto. Use uma pasta nova, por exemplo: --dir {nova}")
    try:
        commit = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=HERE, capture_output=True, text=True, timeout=10).stdout.strip() or None
    except Exception:
        commit = None
    atual = {"perfis_sha": sha, "n_perfis": len(perfis), "criado_em": datetime.datetime.now().isoformat(timespec="seconds"), "commit": commit,
             "ranking_sha": rk_sha}
    if flags is not None: atual["flags"] = flags
    os.makedirs(pasta, exist_ok=True)
    json.dump(atual, open(lj, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    return atual


def lote(args):
    perfis = carregar_perfis()
    flags = {k: bool(getattr(args, k)) for k in ("sim", "sem_esperas", "sem_curados", "sem_listas", "sem_ranking", "sem_prioridade_area",
                                                 "com_prioridade_area", "sem_repeticao", "com_empresas_plano")}
    if args.cassete: flags.update(cassete=args.cassete, cassete_dir=args.cassete_dir)  # so com cassete: lotes antigos nao mudam
    if args.sim_latencia: flags["sim_latencia"] = args.sim_latencia
    if args.semente_filtro_titulo: flags["semente_filtro_titulo"] = args.semente_filtro_titulo
    if args.com_cadastro: flags.update(com_cadastro=True, cadastro_n=args.cadastro_n)  # so quando usado: lotes antigos nao mudam
    if args.sem_fila_jev: flags["sem_fila_jev"] = True  # so quando usada: lotes antigos (antes do C) nao mudam
    if args.teto_vagas: flags["teto_vagas"] = args.teto_vagas
    trava_lote(args.dir, perfis, os.path.join(HERE, "massa-sim" if args.sim else LOTE_PADRAO), flags=flags)
    os.makedirs(os.path.join(args.dir, "runs"), exist_ok=True)
    resumo = os.path.join(args.dir, "resumo.jsonl")
    feitos = set()
    if os.path.exists(resumo):
        for ln in open(resumo, encoding="utf-8"):
            if ln.strip():
                x = json.loads(ln)
                if not x.get("erro"): feitos.add((x["id"], x["rodada"]))  # com erro: roda de novo na retomada
    fila = [(p, 1) for p in perfis] + ([(p, 2) for p in perfis if p["repetir"]] if not args.sem_repeticao else [])
    if args.so: fila = [(p, r) for p, r in fila if p["id"] in args.so.split(",")]
    if args.limite: fila = fila[:args.limite]
    fila = [(p, r) for p, r in fila if (p["id"], r) not in feitos]
    gasto = sum(json.loads(ln).get("usd") or 0 for ln in open(resumo, encoding="utf-8") if ln.strip()) if os.path.exists(resumo) else 0.0
    print(f"{len(fila)} execucoes na fila ({len(feitos)} ja feitas; gasto ate agora US$ {gasto:.4f})", flush=True)
    import descoberta as d
    try: url = d.read_key("SEARXNG_URL")
    except SystemExit: url = "http://localhost:8888"
    if args.cassete != "tocar": d.searx_warmup(url)  # tocando a fita, a busca web (SearXNG via http()) tambem vem dela
    if manter_acordado(True): print("suspensao do Windows bloqueada durante o lote (a tela pode apagar)", flush=True)
    try:
        _lote_fila(args, d, fila, resumo, gasto)
    finally:
        manter_acordado(False)


def _lote_fila(args, d, fila, resumo, gasto):
    t0, durs, sent_cache = time.time(), [], {}
    for i, (p, rod) in enumerate(fila):
        if gasto >= args.teto_total:
            print(f"PARADO: teto total US$ {args.teto_total} atingido"); break
        sen = sentinela(d, sent_cache)
        cmd = [sys.executable, os.path.abspath(__file__), "--um", p["id"], "--rodada", str(rod), "--dir", args.dir,
               "--planner", args.planner, "--planner-model", args.planner_model, "--teto-jev", str(args.teto_jev)]
        if args.sim: cmd.append("--sim")
        if args.sem_esperas: cmd.append("--sem-esperas")
        if args.sem_curados: cmd.append("--sem-curados")
        if args.sem_listas: cmd.append("--sem-listas")
        if args.sem_ranking: cmd.append("--sem-ranking")
        if args.sem_prioridade_area: cmd.append("--sem-prioridade-area")
        if args.com_prioridade_area: cmd.append("--com-prioridade-area")
        if args.semente_filtro_titulo: cmd += ["--semente-filtro-titulo", args.semente_filtro_titulo]
        if args.com_empresas_plano: cmd.append("--com-empresas-plano")
        if args.com_cadastro: cmd += ["--com-cadastro", "--cadastro-n", str(args.cadastro_n)]
        if args.sem_fila_jev: cmd.append("--sem-fila-jev")
        if args.teto_vagas: cmd += ["--teto-vagas", str(args.teto_vagas)]
        if args.cassete: cmd += ["--cassete", args.cassete, "--cassete-dir", args.cassete_dir]
        if args.sim_latencia: cmd += ["--sim-latencia", args.sim_latencia]
        if args.env_file: cmd += ["--env-file", args.env_file]
        log = open(os.path.join(args.dir, "runs", f"{p['id']}-r{rod}.log"), "w", encoding="utf-8")
        s, erro = time.time(), None
        try:
            rc = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, timeout=args.timeout, cwd=HERE,
                                env=dict(os.environ, PYTHONIOENCODING="utf-8",
                                         **({"PYTHONHASHSEED": "0"} if args.cassete else {}))).returncode
            if rc: erro = f"saiu com codigo {rc} (ver runs/{p['id']}-r{rod}.log)"
        except subprocess.TimeoutExpired:
            erro = f"passou de {args.timeout} s"
        finally:
            log.close()
        seg = time.time() - s; durs.append(seg)
        x = resumir(p, rod, arquivo_run(args.dir, p["id"], rod), seg, erro)
        x["sentinela"] = sen
        gasto += x.get("usd") or 0
        with open(resumo, "a", encoding="utf-8") as fo: fo.write(json.dumps(x, ensure_ascii=False) + "\n")
        eta = statistics.mean(durs) * (len(fila) - i - 1) / 60
        fora = [h for h, v in sen.items() if v == "fora"]
        print(f"[{i + 1}/{len(fila)}] {p['id']} r{rod}: {'ERRO ' + x['erro'] if x.get('erro') else str(x['compat']) + ' compativeis'}"
              f"{' ACERTO' if x['acerto'] else ''}{'' if x.get('erro') or x.get('busca_ok') else ' BUSCA WEB DEGRADADA'}"
              f"{' FORA DO AR: ' + ', '.join(fora) if fora else ''}"
              f"{' ALERTA DE FORMATO: ' + ', '.join(f'{k} {v}' for k, v in x['alertas_formato'].items()) if x.get('alertas_formato') else ''}"
              f" | fase1 {x.get('fim_s')} s | {seg:.0f} s | US$ {gasto:.4f} | faltam ~{eta:.0f} min", flush=True)
        time.sleep(args.pausa)
    print(f"fim do lote em {(time.time() - t0) / 60:.1f} min; gere o relatorio com --analisar", flush=True)


# ---------------------------------------------------------------- analise
def wilson(k, n, z=1.96):
    if not n: return (0.0, 0.0, 0.0)
    p = k / n; den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den; h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (p, max(0.0, c - h), min(1.0, c + h))


def pct(xs, q):
    xs = sorted(xs)
    if not xs: return None
    k = (len(xs) - 1) * q; lo = math.floor(k)
    return xs[lo] + (xs[min(lo + 1, len(xs) - 1)] - xs[lo]) * (k - lo)


def sentinela_retro(D, d):
    """Lotes sem sentinela (antes da v8.10): infere do run se BNE/Trabalha Brasil estavam fora do ar. Evidencia: host marcado pela sondagem
    (run.fora_do_ar, v8.10+), pagina com titulo de manutencao no rastro, ou robots.txt redirecionado para a home (Trabalha Brasil na madrugada
    do lote v8.8; nenhum caso fora da janela de manutencao). 'ok' = o host respondeu com uma pagina normal; 'sem_dados' = nao foi sondado."""
    run = D["runs"][0]
    out = {h: "fora" if h in (run.get("fora_do_ar") or {}) else "sem_dados" for h in SENTINELAS}
    for e in run.get("rastro") or []:
        h = next((s for s in SENTINELAS if (e.get("fonte") or "").endswith(s)), None)
        if not h or out[h] == "fora": continue
        a = e.get("achou") if isinstance(e.get("achou"), dict) else {}
        p = (e.get("para") or "").split("://", 1)[-1].removeprefix("www.").rstrip("/")
        if (a.get("titulo") and d.titulo_fora_do_ar(a["titulo"])) or ((e.get("url") or "").endswith("/robots.txt") and p == h):
            out[h] = "fora"
        elif a.get("titulo") and e.get("status") == 200:
            out[h] = "ok"
    return out


def carregar_sentinelas(pasta, xs):
    """Preenche x['sentinela'] (inferida do run) nas linhas sem o campo; devolve quantas foram inferidas."""
    import zipfile
    import descoberta as d
    falta = [x for x in xs if not x.get("sentinela")]
    if not falta: return 0
    rd, zp = os.path.join(pasta, "runs"), os.path.join(pasta, "runs.zip")
    z = zipfile.ZipFile(zp) if os.path.exists(zp) else None
    nomes = set(z.namelist()) if z else set()
    n = 0
    for x in falta:
        fn = f"{x['id']}-r{x['rodada']}.json"
        try:
            if os.path.exists(os.path.join(rd, fn)): D = json.load(open(os.path.join(rd, fn), encoding="utf-8"))
            elif fn in nomes: D = json.loads(z.read(fn))
            else: continue
            x["sentinela"], x["sentinela_inferida"] = sentinela_retro(D, d), True
            n += 1
        except Exception:
            continue
    return n


def analisar(args):
    if not os.path.exists(os.path.join(args.dir, "resumo.jsonl")):
        sys.exit(f"sem {os.path.join(args.dir, 'resumo.jsonl')}: rode o lote antes ou indique a pasta (ex.: --dir massa para o lote v8.6)")
    rows = [json.loads(ln) for ln in open(os.path.join(args.dir, "resumo.jsonl"), encoding="utf-8") if ln.strip()]
    ult = {}
    for x in rows: ult[(x["id"], x["rodada"])] = x  # retomada: vale a ultima linha de cada (perfil, rodada)
    r1 = [x for (i, r), x in ult.items() if r == 1]
    r2 = {i: x for (i, r), x in ult.items() if r == 2}
    validos = [x for x in r1 if not x.get("erro") and x.get("busca_ok")]
    # v8.10: runs com BNE/Trabalha Brasil fora do ar (sentinela do lote ou inferida do rastro): taxa a parte, como a exclusao da busca degradada
    inferidas = carregar_sentinelas(args.dir, list(ult.values()))
    fora_ar = lambda x: any(v == "fora" for v in (x.get("sentinela") or {}).values())
    afetados = [x for x in r1 if fora_ar(x)]
    validos_ar = [x for x in validos if not fora_ar(x)]
    k_ar = sum(1 for x in validos_ar if x["acerto"])
    p_ar, lo_ar, hi_ar = wilson(k_ar, len(validos_ar))
    por_host = {h: sum(1 for x in r1 if (x.get("sentinela") or {}).get(h) == "fora") for h in SENTINELAS}
    sem_sent = sum(1 for x in r1 if not x.get("sentinela"))
    sim = any(x.get("simulado") for x in r1)
    E = html.escape

    def linha_taxa(nome, xs):
        k, n = sum(1 for x in xs if x["acerto"]), len(xs)
        p, lo, hi = wilson(k, n)
        comp = [x["compat"] for x in xs]
        return (f"<tr><td>{E(nome)}</td><td>{n}</td><td>{k}</td><td><b>{p:.0%}</b></td><td>{lo:.0%} a {hi:.0%}</td>"
                f"<td>{statistics.median(comp) if comp else '-'}</td><td>{sum(1 for c in comp if c == 0)}</td></tr>")

    def tabela(chave, titulo):
        grupos = {}
        for x in validos: grupos.setdefault((x[chave] or "SEM_NIVEL") if chave == "nivel" else x[chave], []).append(x)
        corpo = "".join(linha_taxa(g, xs) for g, xs in sorted(grupos.items(), key=lambda kv: -sum(y["acerto"] for y in kv[1]) / len(kv[1])))
        return (f"<h3>Por {titulo}</h3><table><tr><th>{titulo}</th><th>n</th><th>acertos</th><th>taxa</th><th>IC 95%</th>"
                f"<th>mediana compat.</th><th>com 0</th></tr>{corpo}</table>")

    k, n = sum(1 for x in validos if x["acerto"]), len(validos)
    p, lo, hi = wilson(k, n)
    fim = [x["fim_s"] for x in validos if x.get("fim_s") is not None]
    tot = [x["fase2_fim_s"] for x in validos if x.get("fase2_fim_s") is not None]
    comp = [x["compat"] for x in validos]
    gupy_tot, outras_tot = sum(x.get("compat_gupy", 0) for x in validos), sum(x.get("compat_outras", 0) for x in validos)
    so_gupy = sum(1 for x in validos if x.get("compat_gupy", 0) and not x.get("compat_outras", 0))
    fontes = {}
    for x in validos:
        for f in x.get("fontes_compat") or []: fontes[f] = fontes.get(f, 0) + 1
    pares = [(x, r2[x["id"]]) for x in r1 if x["id"] in r2 and not x.get("erro") and not r2[x["id"]].get("erro")]
    conc = sum(1 for a, b in pares if a["acerto"] == b["acerto"])
    difs = [b["compat"] - a["compat"] for a, b in pares]
    erros = [x for x in r1 if x.get("erro")]
    degr = [x for x in r1 if not x.get("erro") and not x.get("busca_ok")]
    piores = sorted(validos, key=lambda x: x["compat"])[:15]
    usd = sum(x.get("usd") or 0 for x in ult.values())
    # dominio generico: aceito pela busca web em perfis de 3+ areas e 3+ cidades e em >= 15% dos perfis (no v8.6: ambev.gupy.io,
    # grupogr, hapvida em 117/120). Mostra em quantos desses perfis ele entregou compativeis (perto de 0 = ruido)
    base_g = [x for x in r1 if not x.get("erro")]
    dom = {}
    for x in base_g:
        for k_ in x.get("fontes_aceitas") or []: dom.setdefault(k_, []).append(x)
    genericos = sorted(((k_, xs) for k_, xs in dom.items() if len(xs) >= max(3, 0.15 * len(base_g))
                        and len({y["grupo"] for y in xs}) >= 3 and len({y.get("cidade") for y in xs}) >= 3), key=lambda kv: -len(kv[1]))
    deg_c = sum(x.get("consultas_degradadas") or 0 for x in base_g)
    tot_c = sum(x.get("consultas") or 0 for x in base_g)
    fmt = {}  # alertas ats_formato_mudou por ATS (runs da 1a rodada)
    for x in r1:
        for k_, v in (x.get("alertas_formato") or {}).items(): fmt[k_] = fmt.get(k_, 0) + v
    fmt_txt = ", ".join(f"{k_} {v}" for k_, v in sorted(fmt.items())) or "nenhum"

    aviso = ("<p class=warn><b>SIMULADO</b>: Jev e planejador simulados (fit 0,8 se o titulo contem um dos cargos do perfil). "
             "Valida o lote, o tempo e as fontes; NAO mede a qualidade real da classificacao.</p>") if sim else ""
    corpo = f"""<!doctype html><meta charset=utf-8><title>Teste em massa do motor</title>
<style>body{{font-family:Segoe UI,Arial;margin:24px;max-width:1100px}}table{{border-collapse:collapse;margin:8px 0 18px}}
td,th{{border:1px solid #ccc;padding:4px 8px;font-size:13px;text-align:left}}th{{background:#f3f3f3}}.warn{{background:#fff3cd;padding:8px}}
.big{{font-size:22px}}</style>
<h1>Teste em massa do motor de descoberta</h1>{aviso}
{f'<p class=warn><b>Alertas de formato (ats_formato_mudou)</b>: {E(fmt_txt)}. O endereco ou o formato de um leitor mudou: veja o README, "Como reagir ao alerta ats_formato_mudou".</p>' if fmt else ''}
<p>Gerado em {datetime.datetime.now():%d/%m/%Y %H:%M}. Criterio de acerto: <b>&ge; {CRITERIO} vagas relevantes compativeis com o local ao fim da fase 2</b>.
Perfis na 1a rodada: {len(r1)}; validos para a taxa: {n} (excluidos: {len(erros)} com erro, {len(degr)} com busca web degradada: &lt; 50% das consultas ok ou 2+ consultas com o mesmo top-5).
Custo total: US$ {usd:.4f}.</p>
<p class=big>Taxa de acerto: <b>{p:.0%}</b> ({k}/{n}), IC 95% de {lo:.0%} a {hi:.0%}</p>
<p>Sem os runs com agregador fora do ar (BNE/Trabalha Brasil em manutencao, pela sentinela do lote{f" ou inferido do rastro em {inferidas} runs sem sentinela" if inferidas else ""}):
<b>{p_ar:.0%}</b> ({k_ar}/{len(validos_ar)}), IC 95% de {lo_ar:.0%} a {hi_ar:.0%}. Runs afetados na 1a rodada: {len(afetados)} de {len(r1)}
({', '.join(f'{h}: {c}' for h, c in por_host.items())}){f"; {sem_sent} sem sentinela nem run para inferir" if sem_sent else ""}.</p>
<table><tr><th>Medida</th><th>Valor</th></tr>
<tr><td>Compativeis por perfil (mediana; p25-p75)</td><td>{statistics.median(comp) if comp else '-'} ({pct(comp, .25)} - {pct(comp, .75)})</td></tr>
<tr><td>Perfis com 0 compativeis</td><td>{sum(1 for c in comp if c == 0)} de {n}</td></tr>
<tr><td>Fase 1 (fim_s) &le; 40 s</td><td>{sum(1 for t in fim if t <= 40)} de {len(fim)} (mediana {round(statistics.median(fim), 1) if fim else '-'} s; p90 {round(pct(fim, .9) or 0, 1)} s)</td></tr>
<tr><td>Tempo total com fase 2 (mediana; p90)</td><td>{round(statistics.median(tot), 1) if tot else '-'} s; {round(pct(tot, .9) or 0, 1)} s</td></tr>
<tr><td>Compativeis vindas da Gupy</td><td>{gupy_tot} de {gupy_tot + outras_tot} ({(gupy_tot / max(1, gupy_tot + outras_tot)):.0%}); perfis que so tiveram Gupy: {so_gupy}</td></tr>
<tr><td>Repeticoes (2a busca do mesmo perfil, com memoria de fontes)</td><td>{len(pares)} pares; mesmo resultado (acerto/erro) em {conc} ({(conc / max(1, len(pares))):.0%});
 diferenca media de compativeis {statistics.mean(difs) if difs else 0:+.1f} (min {min(difs, default=0)}, max {max(difs, default=0)})</td></tr>
</table>
{tabela('grupo', 'grupo de area')}{tabela('nivel', 'nivel')}{tabela('regiao', 'regiao')}{tabela('porte', 'capital/interior')}{tabela('modo', 'modo')}
<h3>Fontes que entregaram compativeis (n de perfis)</h3><table><tr><th>fonte</th><th>perfis</th></tr>
{''.join(f'<tr><td>{E(f)}</td><td>{c}</td></tr>' for f, c in sorted(fontes.items(), key=lambda kv: -kv[1])[:25])}</table>
<h3>15 piores perfis</h3><table><tr><th>perfil</th><th>compat.</th><th>fase 1</th><th>fontes validas</th><th>vagas coletadas</th><th>relevantes</th></tr>
{''.join(f"<tr><td>{E(x['id'])}</td><td>{x['compat']}</td><td>{x.get('fim_s')}</td><td>{x.get('fontes_validas')}</td><td>{x.get('vagas_coletadas')}</td><td>{x.get('relevantes')}</td></tr>" for x in piores)}</table>
<h3>Erros e buscas degradadas</h3><table><tr><th>perfil</th><th>motivo</th></tr>
{''.join(f"<tr><td>{E(x['id'])}</td><td>{E(x.get('erro') or 'busca web: %s/%s consultas ok, %s com o mesmo top-5 de outra consulta' % (x.get('consultas_ok'), x.get('consultas'), x.get('consultas_mesmo_resultado')))}</td></tr>" for x in erros + degr)}</table>
<p>Consultas web com metade ou mais dos resultados sem cidade/UF nem area (degradadas): {deg_c} de {tot_c}.
Resultados descartados como irrelevantes: {sum(x.get('irrelevantes_busca') or 0 for x in base_g)}.
Vagas que ficaram sem classificar pelo teto do Jev: {sum(x.get('nao_classificadas_teto') or 0 for x in base_g)}.</p>
<h3>Dominios genericos (aceitos em perfis de 3+ areas e 3+ cidades, &ge; 15% dos perfis)</h3>
<table><tr><th>dominio</th><th>perfis em que foi aceito</th><th>areas</th><th>cidades</th><th>perfis em que entregou compativeis</th></tr>
{''.join(f"<tr><td>{E(k_)}</td><td>{len(xs)}</td><td>{len({y['grupo'] for y in xs})}</td><td>{len({y.get('cidade') for y in xs})}</td><td>{sum(1 for y in xs if k_ in (y.get('fontes_aceitas_compat') or []))}</td></tr>" for k_, xs in genericos) or '<tr><td colspan=5>nenhum</td></tr>'}</table>
<h3>Todos os perfis (1a rodada)</h3><table><tr><th>perfil</th><th>acerto</th><th>compat.</th><th>fase 1 compat.</th><th>Gupy/outras</th><th>fase 1 s</th><th>total s</th><th>US$</th></tr>
{''.join(f"<tr><td>{E(x['id'])}</td><td>{'sim' if x['acerto'] else ''}</td><td>{x['compat']}</td><td>{x.get('compat_fase1')}</td><td>{x.get('compat_gupy', '-')}/{x.get('compat_outras', '-')}</td><td>{x.get('fim_s')}</td><td>{x.get('fase2_fim_s')}</td><td>{x.get('usd')}</td></tr>" for x in sorted(r1, key=lambda y: y['id']))}</table>
<p>IC 95% pelo metodo de Wilson. Regioes tem o mesmo peso por desenho (cidades intercaladas SE, NE, S, CO, N), entao a taxa geral nao e ponderada pelo mercado.</p>"""
    out = os.path.join(args.dir, "relatorio-massa.html")
    open(out, "w", encoding="utf-8").write(corpo)
    # runs completos (~200 KB cada) compactados para commit; a pasta runs/ fica fora do git
    import zipfile
    rd = os.path.join(args.dir, "runs")
    if os.path.isdir(rd):
        with zipfile.ZipFile(os.path.join(args.dir, "runs.zip"), "w", zipfile.ZIP_DEFLATED) as z:
            for fn in sorted(os.listdir(rd)): z.write(os.path.join(rd, fn), fn)
    print(f"acerto {p:.0%} ({k}/{n}), IC95 {lo:.0%}-{hi:.0%} | mediana compat {statistics.median(comp) if comp else '-'} | "
          f"fase1<=40s {sum(1 for t in fim if t <= 40)}/{len(fim)} | erros {len(erros)} | busca degradada {len(degr)} | "
          f"agregador fora do ar {len(afetados)} ({', '.join(f'{h} {c}' for h, c in por_host.items())}; inferidos {inferidas}), "
          f"acerto sem eles {p_ar:.0%} ({k_ar}/{len(validos_ar)}) | "
          f"dominios genericos {len(genericos)} | consultas degradadas {deg_c}/{tot_c} | alertas de formato: {fmt_txt} | {out}")


def main():
    ap = argparse.ArgumentParser(description="Teste em massa do motor de descoberta (perfis estratificados)")
    ap.add_argument("--gerar-perfis", action="store_true", help="(re)escreve perfis_massa.json e sai")
    ap.add_argument("--analisar", action="store_true", help="gera <dir>/relatorio-massa.html a partir do resumo e sai")
    ap.add_argument("--sim", action="store_true", help="Jev e planejador simulados, caches isolados em <dir> (validacao local)")
    ap.add_argument("--planner", choices=["file", "openai"], default="openai")
    ap.add_argument("--planner-model", default="gpt-4.1-mini")
    ap.add_argument("--dir", default=None, help=f"pasta de saida (padrao {LOTE_PADRAO}/ ou massa-sim/; lote.json trava a pasta ao conjunto de perfis)")
    ap.add_argument("--limite", type=int, default=0, help="roda so as N primeiras execucoes da fila")
    ap.add_argument("--so", default=None, help="so estes ids de perfil (separados por virgula)")
    ap.add_argument("--sem-repeticao", action="store_true", help="nao roda a 2a rodada dos perfis marcados para repetir")
    ap.add_argument("--sem-esperas", action="store_true")
    ap.add_argument("--sem-curados", action="store_true", help="nao usa termos_curados.json (para comparar com o lote anterior)")
    ap.add_argument("--sem-listas", action="store_true", help="nao monta a URL de lista dos agregadores (listas_agregadores.json)")
    ap.add_argument("--sem-ranking", action="store_true", help="nao usa ranking_fontes.json (nem a lista evitar nem as sementes por area)")
    ap.add_argument("--sem-prioridade-area", action="store_true", help="forca desligar as sementes por area (padrao; vence se vier com --com-prioridade-area)")
    ap.add_argument("--com-prioridade-area", action="store_true", help="liga as sementes por area; limita cada semente a 10 vagas enviadas ao Jev")
    ap.add_argument("--semente-filtro-titulo", choices=["estrito", "genericos"], default=None,
                    help="experimento da fase 1 com sementes: titulo da area ou titulo da area e cargos genericos")
    ap.add_argument("--com-empresas-plano", action="store_true", help="volta a sondar os empregadores (employers) do plano de IA (desligados por padrao)")
    ap.add_argument("--com-cadastro", action="store_true", help="injeta empresas do empresas_ats.json (experimental, HANDOFF 6.6-11 Fase B; desligado por padrao)")
    ap.add_argument("--cadastro-n", type=int, default=2, help="empresas do cadastro por busca (padrao 2)")
    ap.add_argument("--teto-vagas", type=int, default=None, help="teto global de vagas enviadas ao Jev por busca (padrao 100; H2 do HANDOFF 6.6-13)")
    ap.add_argument("--sem-fila-jev", action="store_true", help="Jev em FIFO por lote e teto por ordem de chegada (antes do C, HANDOFF 6.6-12)")
    ap.add_argument("--cassete", choices=["gravar", "tocar", "gravar-faltantes"], default=None,
                    help="A/B deterministico (HANDOFF 6.6-12): grava ou toca as respostas HTTP de cada run (um .json.gz por run); "
                         "gravar-faltantes toca o que a fita tem e grava ao vivo o que falta")
    ap.add_argument("--cassete-dir", default=None, help="pasta das fitas (padrao <dir>/fitas)")
    ap.add_argument("--sim-latencia", default=None, help="com --sim: o Jev simulado dorme uma latencia sorteada deste JSON (lista de "
                                                         "segundos; ex.: massa-v88/lat_jev_v88.json), semente perfil|rodada|vaga")
    ap.add_argument("--timeout", type=int, default=360, help="segundos por perfil antes de matar o subprocesso")
    ap.add_argument("--pausa", type=float, default=5, help="segundos entre perfis (alivia os motores do SearXNG)")
    ap.add_argument("--teto-jev", type=float, default=0.05, help="teto do Jev por perfil (US$)")
    ap.add_argument("--teto-total", type=float, default=1.0, help="para o lote quando o gasto somado passa disso (US$)")
    ap.add_argument("--env-file", default=None)
    ap.add_argument("--um", default=None, help=argparse.SUPPRESS)
    ap.add_argument("--rodada", type=int, default=1, help=argparse.SUPPRESS)
    args = ap.parse_args()
    args.dir = os.path.abspath(args.dir or os.path.join(HERE, "massa-sim" if args.sim else LOTE_PADRAO))
    if args.cassete: args.cassete_dir = os.path.abspath(args.cassete_dir or os.path.join(args.dir, "fitas"))
    if args.sim_latencia:
        if not args.sim: ap.error("--sim-latencia so vale com --sim (o Jev real ja tem a latencia dele)")
        args.sim_latencia = os.path.abspath(args.sim_latencia)
    if args.gerar_perfis:
        ps = gerar_perfis(); print(f"{len(ps)} perfis ({sum(p['repetir'] for p in ps)} com repeticao) em {PERFIS_FILE}"); return
    if args.analisar: return analisar(args)
    if args.um: return rodar_um(args)
    lote(args)


if __name__ == "__main__":
    main()
