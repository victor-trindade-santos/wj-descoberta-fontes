"""HANDOFF 6.6-8: URL de lista dos agregadores (BNE, Trabalha Brasil, Melhores Empregos, portal Solides) por area e nivel.

No lote v8.9 a entrada nesses hosts era a 1a URL que a busca web trouxe (ou a aprendida): as vezes a lista de outra cidade
(Lanchonete no Rio entrou por /vagas-em-santarem-pa/) ou a home. Com o termo certo de cada host o motor monta a lista do lugar do
perfil (descoberta.agg_entries). Cada host aceita um formato:
  BNE                 /vagas-de-emprego-para-{cargo}-em-{cidade}-{uf}   cargo = slug exato do catalogo, com preposicao
                                                                         ("tecnico-de-enfermagem"); cargo fora do catalogo -> 302 p/ a home
  Trabalha Brasil     /vagas-de-emprego-em-{cidade}-{uf}/{termo}        busca tolerante (com ou sem preposicao)
  Melhores Empregos   /vagas-de-{termo}-em-{uf}/                        sem preposicao rende mais; estagio = "estagio-{curso}"
  Portal Solides      /vagas/{termo}/{cidade}-{uf}                      (HANDOFF 6.6-9) busca tolerante; o motor cai para /{UF} com a
                                                                         cidade vazia e usa /vagas/{termo}/remoto no perfil so remoto

Candidatos por area: cargos do lote (teste_massa.AREAS), titulos que o Jev julgou relevantes (fit >= 0,7) no BNE no lote
(massa-v88/runs.zip, so runs com o BNE no ar) e termos curados (termos_curados.json). Cada um e testado ao vivo em Sao Paulo/SP e
conta as vagas cujo titulo contem as palavras do termo (a pagina pode ter vagas "parecidas" quando nao acha o termo); vence o 1o
na ordem de preferencia com >= 5 (BOM_CASAM), senao o que mais casa (>= 2). Professor de X so aceita "professor-X" (minimo 2 palavras).
Estagio: "estagio-{curso}" / "estagiario-{curso}" (curso = nome da area); no BNE so "estagiario-de-{curso}"/"estagio-de-{curso}" se
o catalogo tiver (vaga de estagio no titulo); sem isso o host fica sem URL montada no estagio.

Saida: listas_agregadores.json (versionado) = {"areas": {area: {host: {"*": termo, "ESTAGIO": termo}}}, "_validacao": ...}.
Com --so, so as areas filtradas mudam (as outras ficam como estavam); --dry nao grava nem o JSON nem o cache.
Cache das respostas: termos/listas_cache.json (versionado; rerodar nao repete requisicao; --sem-cache refaz). So entra no cache:
200 (lista lida), 404/410 e redirect para a home do proprio host (catalogo do BNE) = "sem lista", com a home no ar. Respeita o
robots.txt (leitor do motor). Erro persistente (rede, timeout, 5xx, manutencao, redirect para outro lugar, robots.txt inacessivel)
nao e "sem lista": nao entra no cache e o termo nunca e escolhido. 429 para o host no 1o (sem insistir): os pares restantes dele
viram erro. O resumo lista os (area, host, nivel) com erro, o JSON guarda o termo anterior deles e o script sai com codigo 1.

Uso:
  python minerar_listas.py                 # gera listas_agregadores.json (~10 min na 1a vez; 1 req/s por host)
  python minerar_listas.py --so Enfermagem --dry
"""
import argparse, collections, json, os, re, sys, threading, time, zipfile
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlparse

import truststore
truststore.inject_into_ssl()
import requests
from bs4 import BeautifulSoup

import descoberta as d
import teste_massa as tm

HERE = os.path.dirname(os.path.abspath(__file__))
SAIDA = os.path.join(HERE, "listas_agregadores.json")
CACHE = os.path.join(HERE, "termos", "listas_cache.json")
CIDADE, UF = "sao-paulo", "sp"
PAUSA = 1.1
MIN_CASAM = 2  # vagas com o termo no titulo para o termo valer
BOM_CASAM = 5  # com isso o termo mais preferido vence um generico que casa mais ("professor", "repositor" em Varejo)
PREP = {"de", "da", "do", "das", "dos", "em", "e", "para", "na", "no"}
HOSTS = ("bne.com.br", "trabalhabrasil.com.br", "melhoresempregos.com", "vagas.solides.com.br")


def slug(s, prep=True):
    ws = re.findall(r"[a-z0-9]+", d.norm(s))
    return "-".join(w for w in ws if prep or w not in PREP)


def url_de(host, termo, cidade=CIDADE, uf=UF):
    if host == "bne.com.br": return f"https://www.bne.com.br/vagas-de-emprego-para-{termo}-em-{cidade}-{uf}"
    if host == "trabalhabrasil.com.br": return f"https://www.trabalhabrasil.com.br/vagas-de-emprego-em-{cidade}-{uf}/{termo}"
    if host == "vagas.solides.com.br": return f"https://vagas.solides.com.br/vagas/{termo}/{cidade}-{uf}"
    return f"https://www.melhoresempregos.com/vagas-de-{termo}-em-{uf}/"


def casa(titulo, termo):
    """O titulo contem cada palavra do termo (radical de 5 letras: enfermeiro == enfermeira, garcom == garconete)."""
    ts = re.findall(r"[a-z0-9]+", d.norm(titulo))
    ws = [w for w in termo.split("-") if w not in PREP]
    return bool(ws) and all(any(t.startswith(w[:5]) for t in ts) for w in ws)


ERRO = object()  # erro persistente (rede, timeout, 429, 5xx, manutencao, redirect para outro lugar): nao e "sem lista", nao entra no cache
ROBOTS = object()  # Disallow no robots.txt: a pagina nao e lida (nao entra no cache)
HOME_TTL = 300  # segundos que vale a checagem "home do host no ar" (redirect para a home so e "sem lista" com a home no ar)


class Leitor:
    def __init__(self, usar_cache=True, gravar=True):
        self.cache = {}
        if usar_cache and os.path.exists(CACHE): self.cache = json.load(open(CACHE, encoding="utf-8"))
        self.lock, self.ultimo, self.novas, self.erros = threading.RLock(), {}, 0, collections.Counter()
        self.gravar = gravar  # --dry: nao regrava o cache
        self.parado = {}  # host -> motivo: no 1o 429 o host para neste run (nao insiste)
        self.home = {}  # host -> (instante, home no ar?)
        self.ctx = d.Ctx()  # leitor de robots.txt do motor (cache por host)

    def _get(self, host, url, tentativa=0, **kw):
        espera = self.ultimo.get(host, 0) + PAUSA * (1 + 20 * tentativa) - time.time()
        if espera > 0: time.sleep(espera)
        self.ultimo[host] = time.time()
        r = requests.get(url, headers={"User-Agent": d.UA}, timeout=30, **kw)
        if r.status_code == 429:
            self.parado[host] = f"HTTP 429 em {url}"
            print(f"   {host}: 429, host parado neste run (os termos restantes dele ficam com erro)", flush=True)
        return r

    def _robots(self, host, url):
        """True = pode ler; False = Disallow; None = robots.txt inacessivel, bloqueado ou em manutencao."""
        try: return self.ctx.robots_ok(url, None, "minerar")
        except d.Blocked as e:
            if "429" in str(e): self.parado[host] = f"robots.txt {e}"
        except Exception:
            pass
        return None

    def _home_no_ar(self, host, url):
        t, ok = self.home.get(host, (0, None))
        if time.time() - t < HOME_TTL: return ok
        home = f"{urlparse(url).scheme}://{urlparse(url).netloc}/"
        ok = False
        if self._robots(host, home):
            try:
                r = self._get(host, home)
                ok = r.status_code == 200 and not d.pagina_fora_do_ar(r.status_code, r.text)
            except requests.RequestException:
                pass
        self.home[host] = (time.time(), ok)
        return ok

    def titulos(self, host, url):
        """Titulos da lista; None = sem lista (404/410 ou redirect para a home do proprio host com a home no ar: o catalogo nao tem
        o termo); ROBOTS = Disallow. Erro transitorio (rede, 5xx, pagina de manutencao, outro status) tenta de novo apos uma pausa;
        redirect para outro lugar, robots.txt inacessivel e 429 (para o host) nao insistem. Erro nao entra no cache: devolve ERRO."""
        if url in self.cache: return self.cache[url]
        for tentativa in range(3):
            if host in self.parado: break
            pode = self._robots(host, url)
            if pode is False: return ROBOTS
            if pode is None: break
            try:
                r = self._get(host, url, tentativa, allow_redirects=False)
            except requests.RequestException:
                continue
            if host in self.parado: break
            if r.status_code == 200 and not d.html_fora_do_ar(r.text):
                try: out = [j["title"] for j in d.list_jobs(BeautifulSoup(r.text, "lxml"), url)]
                except d.FormatoMudou as e:
                    # o formato do portal mudou (initialData da Solides): erro, nao "lista vazia"; nao insiste neste termo
                    print(f"   {host}: ALERTA ats_formato_mudou em {url} ({e})", flush=True)
                    break
            elif r.status_code in (404, 410) and not d.html_fora_do_ar(r.text):
                out = None
            elif 300 <= r.status_code < 400:
                loc = urlparse(urljoin(url, r.headers.get("Location", "")))
                if not (loc.netloc.lower().removeprefix("www.") == host and loc.path in ("", "/") and self._home_no_ar(host, url)): break
                out = None
            else:
                continue
            with self.lock:
                self.cache[url] = out; self.novas += 1
                if self.novas % 25 == 0: self.salvar()
            return out
        self.erros[host] += 1
        return ERRO

    def salvar(self):
        if not self.gravar: return
        os.makedirs(os.path.dirname(CACHE), exist_ok=True)
        with self.lock:
            tmp = CACHE + ".tmp"
            json.dump(self.cache, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
            os.replace(tmp, CACHE)


def titulos_bne(lote):
    """{area: Counter(slug do titulo)} das vagas relevantes do BNE no lote (runs com o BNE no ar)."""
    out = collections.defaultdict(collections.Counter)
    zp = os.path.join(HERE, lote, "runs.zip")
    if not os.path.exists(zp): return out
    seen = set()
    z = zipfile.ZipFile(zp)
    for n in z.namelist():
        if not n.endswith(".json"): continue
        D = json.loads(z.read(n))
        if tm.sentinela_retro(D, d).get("bne.com.br") == "fora": continue
        for r in D.get("runs", []):
            for j in r.get("vagas", []):
                if (j.get("fit") or 0) < 0.7 or not (j.get("source") or "").endswith("bne.com.br") or j.get("url") in seen: continue
                seen.add(j.get("url"))
                s = slug(j.get("title") or "")
                if s and len(s.split("-")) <= 4: out[r["profile"]["area"]][s] += 1
    return out


def niveis(area, operacional):
    return tm.NIVEIS.get(area) or (["JUNIOR", "PLENO", "SENIOR"] if operacional else ["ESTAGIO", "JUNIOR", "PLENO", "SENIOR"])


def aceitavel(area, termo):
    """Professor de X: o termo tem de ser 'professor(-de)-X...' (sem 'professor' sozinho nem o X sem o professor: 'quimico')."""
    if not area.startswith("Professor"): return True
    ws = termo.split("-")
    return ws[0] in ("professor", "professora", "docente") and len([w for w in ws[1:] if w not in PREP]) >= 1


def candidatos(area, cargos, bne_tit, curados):
    """{(host, nivel): [termos]} em ordem de preferencia: cargos do lote, termos curados, titulos relevantes do BNE."""
    tit = [s for s, n in bne_tit.most_common(4) if n >= 2]
    cur = [t for k, v in curados.items() for t in v]
    base_bne = [s for s in dict.fromkeys([slug(c) for c in cargos] + tit) if aceitavel(area, s)][:6]
    base = [s for s in dict.fromkeys([slug(c, prep=False) for c in cargos] + [slug(t, prep=False) for t in cur + tit]) if aceitavel(area, s)][:6]
    curso_p, curso = slug(area), slug(area, prep=False)
    return {("bne.com.br", "*"): base_bne, ("trabalhabrasil.com.br", "*"): base, ("melhoresempregos.com", "*"): base,
            ("vagas.solides.com.br", "*"): base,
            ("bne.com.br", "ESTAGIO"): [f"estagiario-de-{curso_p}", f"estagio-de-{curso_p}"],
            ("trabalhabrasil.com.br", "ESTAGIO"): [f"estagio-{curso}", f"estagiario-{curso}"],
            ("melhoresempregos.com", "ESTAGIO"): [f"estagio-{curso}", f"estagiario-{curso}"],
            ("vagas.solides.com.br", "ESTAGIO"): [f"estagio-{curso}", f"estagiario-{curso}"]}


def pontuar(leitor, host, nivel, termo):
    ts = leitor.titulos(host, url_de(host, termo))
    if ts is ERRO: return {"termo": termo, "status": "erro", "vagas": 0, "casam": 0}
    if ts is ROBOTS: return {"termo": termo, "status": "robots", "vagas": 0, "casam": 0}
    if ts is None: return {"termo": termo, "status": "sem_lista", "vagas": 0, "casam": 0}
    if nivel == "ESTAGIO":
        alvo = termo.split("-", 1)[1].removeprefix("de-")
        n = sum(1 for t in ts if re.search(r"estagi", d.norm(t)) and casa(t, alvo))
    else:
        n = sum(1 for t in ts if casa(t, termo))
    return {"termo": termo, "status": "ok", "vagas": len(ts), "casam": n}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=tm.LOTE_PADRAO, help="lote com runs.zip (titulos relevantes do BNE)")
    ap.add_argument("--so", nargs="*", help="so estas areas")
    ap.add_argument("--sem-cache", action="store_true")
    ap.add_argument("--dry", action="store_true", help="nao grava listas_agregadores.json nem o cache")
    a = ap.parse_args()
    bne = titulos_bne(a.dir)
    cur_all = {d.norm(k): v for k, v in (json.load(open(d.CURADOS_FILE, encoding="utf-8")).get("areas") or {}).items()} \
        if os.path.exists(d.CURADOS_FILE) else {}
    leitor = Leitor(not a.sem_cache, gravar=not a.dry)
    tarefas = collections.defaultdict(list)  # host -> [(area, nivel, termo)]
    cands = {}
    for _g, area, cargos, oper, _r in tm.AREAS:
        if a.so and area not in a.so: continue
        cs = candidatos(area, cargos, bne.get(area, collections.Counter()), cur_all.get(d.norm(area), {}))
        if "ESTAGIO" not in niveis(area, oper): cs = {k: v for k, v in cs.items() if k[1] != "ESTAGIO"}
        cands[area] = cs
        for (h, nv), ts in cs.items(): tarefas[h] += [(area, nv, t) for t in ts]
    print(f"{len(cands)} areas, {sum(len(v) for v in tarefas.values())} termos a testar", flush=True)
    res = collections.defaultdict(dict)

    def rodar(h):
        for i, (area, nv, t) in enumerate(tarefas[h], 1):
            res[(area, h, nv)][t] = pontuar(leitor, h, nv, t)
            if i % 50 == 0: print(f"   {h}: {i}/{len(tarefas[h])}", flush=True)
    with ThreadPoolExecutor(len(HOSTS)) as ex: list(ex.map(rodar, HOSTS))
    leitor.salvar()

    antigo = {}
    if os.path.exists(SAIDA):
        try: antigo = json.load(open(SAIDA, encoding="utf-8"))
        except Exception as e: print(f"aviso: {os.path.basename(SAIDA)} anterior ilegivel ({type(e).__name__}); nao sera fundido")
    out = {"_doc": "HANDOFF 6.6-8: termo da URL de lista de cada agregador por area ('*' = qualquer nivel exceto estagio; 'ESTAGIO'). "
                   "Gerado por minerar_listas.py (validado ao vivo em Sao Paulo/SP); descoberta.agg_entries monta a URL do lugar do perfil.",
           "areas": {}, "_validacao": {}}
    if a.so:
        # --so: as outras areas ficam como estavam no arquivo
        for k in ("areas", "_validacao"):
            out[k] = {ar: v for ar, v in (antigo.get(k) or {}).items() if ar not in cands}
    for area, cs in cands.items():
        for (h, nv) in cs:
            r = res[(area, h, nv)]
            ok = [x for x in r.values() if x["status"] != "erro"]
            # 1o termo (na ordem de preferencia) com BOM_CASAM vagas que casam; senao o que mais casa (empate: o 1o); termo com erro nunca vence
            melhor = next((x for x in ok if x["casam"] >= BOM_CASAM), None) or max(ok, key=lambda x: x["casam"], default=None)
            out["_validacao"].setdefault(area, {}).setdefault(h, {})[nv] = sorted(r.values(), key=lambda x: -x["casam"])
            if melhor and melhor["casam"] >= MIN_CASAM:
                out["areas"].setdefault(area, {}).setdefault(h, {})[nv] = melhor["termo"]
    com_erro = sorted({(ar, h, nv) for (ar, h, nv), r in res.items() for x in r.values() if x["status"] == "erro"})
    bloqueados = sorted({(ar, h) for (ar, h, _nv), r in res.items() for x in r.values() if x["status"] == "robots"})
    for ar, h, nv in com_erro:
        # nivel com erro: fica o termo anterior dele (a escolha de agora pode ter perdido um termo preferido que deu erro); os outros
        # niveis do mesmo host seguem a escolha de agora
        velho = (((antigo.get("areas") or {}).get(ar) or {}).get(h) or {}).get(nv)
        if velho: out["areas"].setdefault(ar, {}).setdefault(h, {})[nv] = velho
        else: out["areas"].get(ar, {}).get(h, {}).pop(nv, None)
    out["areas"] = {ar: {h: t for h, t in v.items() if t} for ar, v in out["areas"].items()}
    out["areas"] = {ar: v for ar, v in out["areas"].items() if v}
    ordem = {ar: i for i, (_g, ar, *_x) in enumerate(tm.AREAS)}
    for k in ("areas", "_validacao"):
        out[k] = {ar: {h: out[k][ar][h] for h in sorted(out[k][ar], key=lambda h: HOSTS.index(h) if h in HOSTS else len(HOSTS))}
                  for ar in sorted(out[k], key=lambda ar: ordem.get(ar, len(ordem)))}
    sem = [(ar, h) for ar in cands for h in HOSTS if "*" not in out["areas"].get(ar, {}).get(h, {})]
    for area in cands:
        print(f"{area[:28]:28} " + "  ".join(f"{h.split('.')[0][:5]}={json.dumps(out['areas'].get(area, {}).get(h, {}), ensure_ascii=False)}"
                                              for h in HOSTS))
    print(f"\n{len(out['areas'])} areas com alguma lista; {len(sem)} (area, host) sem termo; {leitor.novas} requisicoes novas; erros persistentes: {dict(leitor.erros) or 0}")
    for h in HOSTS:
        print(f"   {h}: '*' em {sum(1 for v in out['areas'].values() if '*' in v.get(h, {}))} areas, "
              f"'ESTAGIO' em {sum(1 for v in out['areas'].values() if 'ESTAGIO' in v.get(h, {}))}")
    if leitor.parado: print(f"hosts parados (429): {leitor.parado}")
    if bloqueados:
        print(f"\n{len(bloqueados)} (area, host) com termo bloqueado pelo robots.txt (nao lido):")
        for ar, h in bloqueados: print(f"   {ar} @ {h}")
    if com_erro:
        print(f"\n{len(com_erro)} (area, host, nivel) com erro (ficou o termo anterior; rode de novo: o cache guarda o que ja deu certo):")
        for ar, h, nv in com_erro: print(f"   {ar} @ {h} [{nv}]")
    if not a.dry:
        json.dump(out, open(SAIDA, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print(f"-> {SAIDA}")
    if com_erro: sys.exit(1)


if __name__ == "__main__":
    main()
