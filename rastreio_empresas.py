#!/usr/bin/env python
"""Rastreio de empresas fora da Gupy (HANDOFF 6.6-11, Fase B): grava empresas_ats.json, o cadastro que `descoberta.py --com-cadastro` usa.

Fontes:
  - Pandape: sitemap publico (pandapeindexofertas.xml.gz, liberado no robots.txt) -> slugs das empresas -> pagina de cada slug lida com
    o proprio leitor do motor (collect/pandape_collect). Incremental: os --k slugs nunca lidos ou mais antigos por execucao.
  - Greenhouse/Lever (TI): slugs de empresas_sementes.json e das fontes ATS ja aprendidas em cache_fontes.json; 1 leitura por slug.
Regras: robots.txt respeitado (o do motor), no maximo 1 requisicao por segundo no total, User-Agent do motor, nada de curl, sem
busca reversa e sem Workday. A area de cada vaga vem do casamento do titulo com os radicais de termos_curados.json (sem IA); vaga sem
area conta so em vagas_total. Grava em .tmp e renomeia (os.replace); em erro o arquivo anterior fica como estava.
Durabilidade: empresa sem vaga em 3 rastreios seguidos sai do arquivo.

Uso: python rastreio_empresas.py [--k 1000] [--so pandape|ats] [--slugs a,b] [--arquivo empresas_ats.json]
"""
import argparse, collections, datetime, gzip, json, os, re, sys, threading, time

import descoberta as d

HERE = os.path.dirname(os.path.abspath(__file__))
SITEMAP_INDICE = "https://www.pandape.com.br/pandapeindexofertas.xml.gz"
SLUG_PANDAPE = re.compile(r"https?://([a-z0-9-]+)\.pandape\.infojobs\.com\.br/", re.I)
SLUGS_PANDAPE_FORA = {"www", "empregos", "pandape"}  # portal agregador e institucionais: nao sao empresa
VAZIOS_MAX = 3
TITULOS_MAX = 5
GAP_S = 1.0

_gate, _next = threading.Lock(), [0.0]

def esperar_1s():
    """No maximo 1 requisicao por segundo no total (todas as hosts), alem da cortesia por host do motor."""
    with _gate:
        t = time.monotonic()
        if t < _next[0]: time.sleep(_next[0] - t)
        _next[0] = max(t, _next[0]) + GAP_S

def instalar_limite():
    orig = d.rate_wait
    def rate_wait(host, deadline, gap=1.0):
        esperar_1s()
        return orig(host, deadline, gap)
    d.rate_wait = rate_wait

DF_MAX = 3  # radical de termo presente nos termos de mais areas que isto e generico de cargo (opera, produ, loja, auxil...): nao conta

def area_stems_curados(path=None):
    """{area normalizada: radicais}: o nome da area mais os radicais dos termos curados que sao distintivos (em termos de no maximo
    DF_MAX areas). Radical generico de cargo creditava a mesma vaga a areas sem relacao ("Operador de Loja" em financas/logistica)."""
    with open(path or d.CURADOS_FILE, encoding="utf-8") as fh: areas = json.load(fh).get("areas") or {}
    nome_st, termo_st = {}, {}
    for nome, ent in areas.items():
        termos = [t for v in (ent or {}).values() if isinstance(v, list) for t in v]
        nome_st[d.norm(nome)] = d.area_stems(d.tokens(nome))
        termo_st[d.norm(nome)] = d.area_stems(d.tokens(" ".join(termos)))
    df = collections.Counter(s for st in termo_st.values() for s in st)
    nome_de = collections.Counter(s for st in nome_st.values() for s in st)
    return {a: nome_st[a] | {s for s in termo_st[a] if df[s] <= DF_MAX and (nome_de[s] == 0 or s in nome_st[a])} for a in nome_st}

def uf_da_vaga(j):
    uf = (j.get("uf") or "").strip().upper()
    if uf in d.UF_STATE: return uf
    loc, tit = d.norm(j.get("location") or ""), ""
    return next((u for u in d.UF_STATE if loc and d.uf_hit(u, loc, tit)), None)

def resumir_vagas(jobs, stems_por_area):
    """(vagas_total, por_area_uf, remotas_por_area) das vagas lidas de uma empresa."""
    por, rem = {}, collections.Counter()
    for j in jobs:
        areas = [a for a, st in stems_por_area.items() if d.area_hit(j["title"], st)]
        if not areas: continue
        if j.get("remote") is True:
            if j.get("br") is True or d.tem_sinal_br(j.get("location") or ""):
                for a in areas: rem[a] += 1
            continue
        uf = uf_da_vaga(j)
        if not uf or j.get("br") is False: continue
        for a in areas:
            e = por.setdefault(f"{a}|{uf}", {"vagas": 0, "titulos": []})
            e["vagas"] += 1
            if len(e["titulos"]) < TITULOS_MAX: e["titulos"].append(j["title"])
    return len(jobs), por, dict(rem)

def ler_empresa(ctx, ats, slug):
    """(status, jobs, detalhe) pela leitura do motor; collect() grava o status em c["e6"]."""
    host = {"pandape": f"{slug}.pandape.infojobs.com.br", "greenhouse": "boards.greenhouse.io", "lever": "jobs.lever.co"}[ats]
    c = {"key": f"{ats}:{slug}", "host": host, "origem": ["rastreio"], "estrategia": "ATS_API", "_x": {"ats": (ats, slug)}}
    jobs = d.collect(ctx, c, set())
    return c["e6"]["status"], jobs, c["e6"].get("detalhe") or ""

def slugs_pandape(ctx, limite_arquivos=None):
    """{slug: ofertas no sitemap}: indice -> arquivos .xml.gz (robots do motor; 1 req/s)."""
    def baixar(url):
        if not ctx.robots_ok(url, None, "E6"): raise d.RobotsDisallow(url)
        esperar_1s()
        status, hdrs, corpo, cortado, _ = d._baixar("GET", url, None, {"User-Agent": d.UA}, 30, 20_000_000, None)
        if status != 200 or cortado: raise RuntimeError(f"{url}: HTTP {status}{' (cortado)' if cortado else ''}")
        try: corpo = gzip.decompress(corpo)
        except OSError: pass
        return corpo.decode("utf-8", "replace")
    arquivos = re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", baixar(SITEMAP_INDICE))
    if limite_arquivos: arquivos = arquivos[:limite_arquivos]
    cont = collections.Counter()
    for u in arquivos:
        try: texto = baixar(u)
        except Exception as e:
            print(f"   aviso: sitemap {u} ignorado ({str(e)[:100]})", flush=True); continue
        for m in SLUG_PANDAPE.finditer(texto):
            s = m.group(1).lower()
            if s not in SLUGS_PANDAPE_FORA: cont[s] += 1
    return cont

def slugs_ats(sementes_path, fontes_path):
    """{("greenhouse"|"lever", slug)}: lista manual de TI e as fontes ATS ja aprendidas."""
    out = set()
    try:
        for ats, lst in json.load(open(sementes_path, encoding="utf-8")).items():
            if ats in ("greenhouse", "lever"): out |= {(ats, s.lower()) for s in lst if isinstance(s, str) and not s.startswith("_")}
    except (OSError, ValueError, AttributeError): pass
    try:
        for ent in json.load(open(fontes_path, encoding="utf-8")).values():
            for v in ((ent or {}).get("fontes") or {}).values():
                at = v.get("ats")
                if isinstance(at, str): at = [at, v.get("slug")]
                if isinstance(at, (list, tuple)) and len(at) >= 2 and at[0] in ("greenhouse", "lever") and at[1]:
                    out.add((at[0], str(at[1]).lower()))
    except (OSError, ValueError, AttributeError): pass
    return out

def carregar(path):
    """Cadastro existente (mesmo velho). Arquivo ausente = vazio; ilegivel = erro (nao sobrescreve um arquivo que nao entendemos)."""
    if not os.path.exists(path): return {"versao": 1, "empresas": {}}
    dados = json.load(open(path, encoding="utf-8"))
    if not isinstance(dados.get("empresas"), dict): raise ValueError(f"{path}: sem 'empresas'")
    return dados

def gravar(path, dados):
    """Escrita atomica: .tmp e os.replace."""
    dados["versao"], dados["atualizado"] = 1, datetime.datetime.now().isoformat(timespec="seconds")
    tmp = path + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as fh: json.dump(dados, fh, ensure_ascii=False, indent=1)
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp): os.remove(tmp)
        raise

def atualizar_empresa(empresas, chave, ats, slug, status, jobs, stems, hoje):
    """Aplica a leitura: empresa com vagas (re)grava; sem vagas soma 1 em `vazios` e sai no 3o rastreio seguido."""
    ant = empresas.get(chave) or {}
    if jobs:
        total, por, rem = resumir_vagas(jobs, stems)
        empresas[chave] = {"ats": ats, "slug": slug, "nome": jobs[0].get("company") or slug, "lido_em": hoje, "vagas_total": total,
                           "por_area_uf": por, "remotas_por_area": rem, "vazios": 0}
    elif status in ("OK", "VAZIO", "FALHA", "LIMITACAO", "FORMATO_MUDOU"):
        n = ant.get("vazios", 0) + 1
        if n >= VAZIOS_MAX: empresas.pop(chave, None)
        else: empresas[chave] = dict(ant or {"ats": ats, "slug": slug, "nome": slug, "por_area_uf": {}, "remotas_por_area": {}, "vagas_total": 0},
                                     lido_em=hoje, vazios=n)

def recalcular(empresas, stems):
    """Refaz o resumo por area x UF a partir dos titulos ja gravados (sem rede). Titulo que nao casa mais sai; a chave que guardou
    todos os titulos fica exata; a cortada em TITULOS_MAX e estimada pela proporcao que casou. Remotas nao guardam titulos e ficam
    vazias: devolve os slugs Pandape que tinham remotas, para reler com --slugs."""
    reler = []
    for chave, v in empresas.items():
        if v.get("remotas_por_area") and v.get("ats") == "pandape": reler.append(v["slug"])
        novo = {}
        for k, e in (v.get("por_area_uf") or {}).items():
            area = k.split("|")[0]
            hit = [t for t in e["titulos"] if d.area_hit(t, stems.get(area, set()))]
            if not hit: continue
            n = e["vagas"] if len(hit) == len(e["titulos"]) else max(len(hit), round(e["vagas"] * len(hit) / len(e["titulos"])))
            novo[k] = {"vagas": n, "titulos": hit}
        v["por_area_uf"], v["remotas_por_area"] = novo, {}
    return reler

def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--recalcular", action="store_true", help="refaz o resumo do arquivo com os radicais atuais, sem rede (lista os slugs a reler)")
    ap.add_argument("--arquivo", default=d.CADASTRO_FILE)
    ap.add_argument("--k", type=int, default=1000, help="slugs Pandape lidos por execucao (os nunca lidos e os mais antigos primeiro)")
    ap.add_argument("--so", choices=["pandape", "ats"], default=None)
    ap.add_argument("--slugs", default=None, help="slugs Pandape separados por virgula (pula o sitemap; para teste)")
    ap.add_argument("--sementes", default=os.path.join(HERE, "empresas_sementes.json"))
    ap.add_argument("--fontes", default=d.FONTES_FILE)
    ap.add_argument("--sitemap-arquivos", type=int, default=None, help="le so os N primeiros arquivos do sitemap (teste)")
    a = ap.parse_args(argv)
    dados = carregar(a.arquivo)
    empresas, stems = dados["empresas"], area_stems_curados()
    hoje = datetime.date.today().isoformat()
    if a.recalcular:
        reler = recalcular(empresas, stems)
        gravar(a.arquivo, dados)
        print(f"OK: resumo recalculado ({len(empresas)} empresas); reler {len(reler)} com remotas: --slugs {','.join(reler)}", flush=True)
        return
    instalar_limite()
    d.JOBS_PER_SOURCE = 10 ** 6
    ctx = d.Ctx()
    fila = []
    if a.so != "ats":
        if a.slugs: ofertas = collections.Counter({s.strip().lower(): 1 for s in a.slugs.split(",") if s.strip()})
        else: ofertas = slugs_pandape(ctx, a.sitemap_arquivos)
        print(f"Pandape: {len(ofertas)} slugs no sitemap", flush=True)
        lido = lambda s: (empresas.get(f"pandape:{s}") or {}).get("lido_em") or ""
        fila += [("pandape", s) for s in sorted(ofertas, key=lambda s: (lido(s), -ofertas[s], s))[:a.k]]
    if a.so != "pandape":
        fila += sorted(slugs_ats(a.sementes, a.fontes))
    n = bloqueios = 0
    for i, (ats, slug) in enumerate(fila, 1):
        try:
            status, jobs, detalhe = ler_empresa(ctx, ats, slug)
        except Exception as e:
            status, jobs, detalhe = "FALHA", [], ""
            print(f"   {ats}:{slug}: {type(e).__name__}", flush=True)
        if status == "BLOQUEADO":
            if "robots" in detalhe: continue  # robots proibe so este host: pula, sem contar como bloqueio
            bloqueios += 1
            if bloqueios >= 3:
                print("3 bloqueios seguidos (403/429/robots): rastreio interrompido, nada contornado.", flush=True); break
            continue
        bloqueios = 0
        atualizar_empresa(empresas, f"{ats}:{slug}", ats, slug, status, jobs, stems, hoje)
        n += 1
        if i % 100 == 0:
            gravar(a.arquivo, dados)
            print(f"   {i}/{len(fila)} lidas; {len(empresas)} no cadastro", flush=True)
    gravar(a.arquivo, dados)
    print(f"OK: {n} empresas lidas, {len(empresas)} no cadastro ({a.arquivo})", flush=True)

if __name__ == "__main__":
    main()
