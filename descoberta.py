"""Prototipo de medicao: descoberta de fontes de vagas por perfil (nichos desconhecidos).
Mede o tempo real de E0, E3a, E3b, E4, E5, E6, E7. E1 nunca e medido aqui.
E2 (planejador por IA) so e medido com --planner openai; sem a flag usa o plano escrito em plans.json.
Nada e gravado fora desta pasta.

Uso:
  python descoberta.py                                   # plano de plans.json (E2 nao medido)
  python descoberta.py --planner openai                  # E2 medido com a API da OpenAI (OPENAI_API_KEY)
  python descoberta.py --planner openai --planner-model gpt-4.1-mini
  python descoberta.py --only "aeroespacial#run 1,enfermagem#run 1"
Chaves (variavel de ambiente ou arquivo .env na pasta do script / --env-file): TYPESAFE_API_KEY (Jev), OPENAI_API_KEY.
"""
import argparse, json, os, re, sys, time, socket, threading, html as htmllib, unicodedata, datetime
from concurrent.futures import ThreadPoolExecutor, wait
from urllib.parse import urlparse, urljoin, parse_qs, urlencode, quote
from urllib import robotparser
import requests, truststore
truststore.inject_into_ssl()
from bs4 import BeautifulSoup

HERE = os.path.dirname(os.path.abspath(__file__))
UA = "WatchJobsDiscoveryProbe/0.1"
UA_TOKEN = "WatchJobsDiscoveryProbe"
BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/124.0.0.0 Safari/537.36")
now = time.perf_counter

MAX_CANDIDATES = 14
PROBE_PAR, PROBE_DEADLINE, PROBE_PAGE_BUDGET = 5, 15.0, 8
COLLECT_BUDGET, COLLECT_PAGES = 8.0, 8
JEV_URL, JEV_MODEL, JEV_PRICE = "https://api.typesafe.ai/v1/systemone", "jev-1.14.0", 0.042
JEV_BUDGET_USD = 0.05
MAX_JOBS_E7, JEV_PAR = 60, 6
JOBS_PER_SOURCE = 50
UF_STATE = {"GO": "Goiás"}
UF_NAMES = {"GO": ["goias", "go"]}
EST = {"E0": [0.01, 0.03, 0.05], "E1": [1, 2, 3], "E2": [2, 3, 5], "E3a": [1, 3, 10], "E3b": [1, 1.5, 3],
       "E4": [0.1, 0.3, 1], "E5": [4, 10, 15], "E6": [5, 12, 20], "E7": [2, 6, 12],
       "E8": [0.2, 0.5, 1], "E9": [0.05, 0.1, 0.3]}

BLOCK_POLICY = [
    ("generalista bloqueado/restrito", ["indeed.", "glassdoor.", "linkedin.com", "catho.com.br", "vagas.com.br",
                                        "programathor.com.br", "infojobs.com.br"]),
    ("rede social", ["facebook.com", "instagram.com", "twitter.com", "x.com", "youtube.com", "youtu.be", "tiktok.com",
                     "pinterest.", "reddit.com", "quora.com", "whatsapp.com", "t.me", "threads.net", "kwai.com"]),
    ("wikipedia", ["wikipedia.org", "wikimedia.org"]),
    ("noticias", ["g1.globo.com", "globo.com", "uol.com.br", "folha.uol", "estadao.com.br", "cnnbrasil.com.br",
                  "terra.com.br", "r7.com", "metropoles.com", "correiobraziliense.com.br", "exame.com", "infomoney.com.br",
                  "noticias", "jornal", "news", "opopular.com.br", "mais.opovo", "veja.abril"]),
    ("buscador", ["google.", "bing.com", "duckduckgo.com", "yahoo.com", "microsoft.com/search"]),
]
ATS_SUPPORTED = ("greenhouse", "lever", "ashby", "gupy")
ATS_PATTERNS = [
    ("greenhouse", r"(?:boards-api\.greenhouse\.io/v1/boards/|(?:job-)?boards(?:\.eu)?\.greenhouse\.io/(?:embed/job_board(?:/js)?\?for=)?)([a-z0-9_-]+)"),
    ("lever", r"(?:jobs(?:\.eu)?\.lever\.co/|api\.lever\.co/v0/postings/)([a-z0-9_-]+)"),
    ("ashby", r"(?:jobs\.ashbyhq\.com/|api\.ashbyhq\.com/posting-api/job-board/)([a-z0-9_.%-]+)"),
    ("gupy", r"\b([a-z0-9-]+)\.gupy\.io"),
    ("workable", r"(?:apply\.workable\.com/|\b)([a-z0-9_-]+)(?:\.workable\.com)?(?=/|\b)"),
    ("pandape", r"\b([a-z0-9-]+)\.pandape\.infojobs\.com\.br"),
    ("solides", r"\b([a-z0-9-]+)\.(?:vagas\.solides\.com\.br|solides\.jobs)"),
    ("kenoby", r"\b([a-z0-9-]+)\.kenoby\.com"),
    ("inhire", r"\b([a-z0-9-]+)\.inhire\.app"),
    ("recruitee", r"\b([a-z0-9-]+)\.recruitee\.com"),
    ("smartrecruiters", r"(?:careers|jobs)\.smartrecruiters\.com/([a-z0-9_-]+)"),
    ("workday", r"\b([a-z0-9-]+)\.(?:wd\d+\.)?myworkdayjobs\.com"),
]
# workable usa dois formatos; padrao propriio abaixo para evitar falso positivo do generico acima
ATS_PATTERNS[4] = ("workable", r"(?:apply\.workable\.com/([a-z0-9_-]+)|\b([a-z0-9-]+)\.workable\.com)")
SLUG_STOP = {"www", "portal", "api", "static", "assets", "attachments", "embed", "widget", "cdn", "app", "jobs", "careers",
             "js", "img", "images", "boards", "job-boards", "apply", "v1", "help", "support", "company", "login", "career"}
ATS_COMPILED = [(n, re.compile(p, re.I)) for n, p in ATS_PATTERNS]
JOB_PATH = re.compile(r"/(vaga|vagas|job|jobs|career|careers|carreira|carreiras|oportunidade|oportunidades|position|positions|opening|openings|trabalhe)", re.I)
CAREER_HINT = re.compile(r"carreira|trabalhe|vagas|careers|jobs", re.I)
GUESS_PATHS = ["/carreiras", "/trabalhe-conosco", "/vagas", "/careers", "/jobs"]
MULTITENANT = ("lever.co", "greenhouse.io", "ashbyhq.com", "workable.com", "smartrecruiters.com", "recruitee.com")

# ---------------------------------------------------------------- erros
class Blocked(Exception): pass
class RobotsDisallow(Exception): pass
class RobotsUnavailable(Exception): pass
class DeadlineExceeded(Exception): pass
class DnsError(Exception): pass
class ConnError(Exception): pass
class BudgetExhausted(Exception): pass
class Skipped(Exception): pass
class Gone(Exception): pass
class JevBudget(Exception): pass

# ---------------------------------------------------------------- utilidades
def norm(s):
    s = unicodedata.normalize("NFKD", s or "")
    return "".join(ch for ch in s if not unicodedata.combining(ch)).lower().strip()

def clean(s):
    return re.sub(r"\s+", " ", htmllib.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()

def short(s, n):
    s = s or ""
    return s if len(s) <= n else s[: n - 1] + "…"

def tokens(s):
    return {t for t in re.findall(r"[a-z0-9]{4,}", norm(s))}

RL_LOCK, RL_NEXT = threading.Lock(), {}

def rate_wait(host, deadline):
    with RL_LOCK:
        t = now()
        start = max(t, RL_NEXT.get(host, 0.0))
        if deadline is not None and start > deadline:
            raise DeadlineExceeded("espera de rate limit estourou o prazo")
        RL_NEXT[host] = start + 1.0
    if start > t:
        time.sleep(start - t)

class Resp:
    def __init__(self, status, url, text, headers):
        self.status, self.url, self.text, self.headers = status, url, text, headers

class Counter:
    def __init__(self, cap): self.n, self.cap = 0, cap
    def hit(self):
        if self.n >= self.cap: raise BudgetExhausted()
        self.n += 1

DNS_PAT = re.compile(r"getaddrinfo|Name or service not known|NameResolutionError|No address associated|nodename nor servname", re.I)
CHALLENGE = re.compile(r"just a moment|attention required|captcha|cf-chl|access denied|unusual traffic", re.I)


class Ctx:
    """Estado de uma execucao de nicho: relogio t0, eventos, contadores, cache de robots."""
    def __init__(self):
        self.t0 = now()
        self.events, self.lock = [], threading.Lock()
        self.reqs, self.robots, self.robots_locks = {}, {}, {}
        self.ddg_blocked = False

    def rel(self, t=None): return round((now() if t is None else t) - self.t0, 3)
    def at(self, seconds_from_now): return now() + seconds_from_now

    def ev(self, stage, item, start, end, ok, detail="", **extra):
        e = {"stage": stage, "item": item, "lane": 0, "start_s": self.rel(start), "end_s": self.rel(end), "ok": ok, "detail": detail}
        e.update(extra)
        with self.lock:
            self.events.append(e)
        return e

    def count(self, stage):
        with self.lock:
            self.reqs[stage] = self.reqs.get(stage, 0) + 1

    def robots_info(self, key, deadline, stage):
        with self.lock:
            lk = self.robots_locks.setdefault(key, threading.Lock())
        with lk:
            if key not in self.robots:
                try:
                    self.robots[key] = self._load_robots(key, deadline, stage)
                except Exception as e:
                    self.robots[key] = e
            info = self.robots[key]
        if isinstance(info, Exception):
            raise info
        return info

    def _load_robots(self, key, deadline, stage):
        r = http(self, key + "/robots.txt", stage=stage, deadline=deadline, robots=False)
        if r.status in (401, 403, 429):
            raise Blocked(f"robots.txt HTTP {r.status}")
        if r.status >= 500:
            raise RobotsUnavailable(f"robots.txt HTTP {r.status}")
        if r.status != 200 or r.text.lstrip()[:1] == "<":
            return {"rp": None, "sitemaps": []}
        rp = robotparser.RobotFileParser()
        rp.parse(r.text.splitlines())
        return {"rp": rp, "sitemaps": list(rp.site_maps() or [])}

    def robots_ok(self, url, deadline, stage):
        p = urlparse(url)
        info = self.robots_info(p.scheme + "://" + p.netloc, deadline, stage)
        return info["rp"] is None or info["rp"].can_fetch(UA_TOKEN, url)


def http(ctx, url, *, stage, deadline=None, robots=True, method="GET", data=None, headers=None, counter=None,
         pre_send=None, max_hops=4, timeout=8, ua=UA, max_bytes=1_500_000):
    hdrs = {"User-Agent": ua, "Accept": "text/html,application/xhtml+xml,application/xml,application/json;q=0.9,*/*;q=0.5",
            "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.5"}
    hdrs.update(headers or {})
    for _ in range(max_hops + 1):
        host = urlparse(url).netloc.lower()
        if robots and not ctx.robots_ok(url, deadline, stage):
            raise RobotsDisallow(url)
        if counter: counter.hit()
        rate_wait(host, deadline)
        if pre_send and not pre_send():
            raise Skipped()
        rem = None if deadline is None else deadline - now()
        if rem is not None and rem <= 0.2:
            raise DeadlineExceeded("prazo")
        to = timeout if rem is None else min(timeout, rem)
        ctx.count(stage)
        try:
            r = requests.request(method, url, data=data, headers=hdrs, timeout=to, allow_redirects=False, stream=True)
            chunks, size = [], 0
            for ch in r.iter_content(65536):
                chunks.append(ch); size += len(ch)
                if size > max_bytes or (deadline is not None and now() > deadline + 1): break
            r.close()
            body = b"".join(chunks)
        except requests.exceptions.Timeout:
            raise DeadlineExceeded("timeout")
        except requests.exceptions.ConnectionError as e:
            s = str(e)
            raise (DnsError(s[:150]) if DNS_PAT.search(s) else ConnError(s[:150]))
        except requests.exceptions.RequestException as e:
            raise ConnError(repr(e)[:150])
        if 300 <= r.status_code < 400 and r.headers.get("Location"):
            url, method, data = urljoin(url, r.headers["Location"]), "GET", None
            continue
        try:
            text = body.decode("utf-8")
        except UnicodeDecodeError:
            text = body.decode(r.encoding or "latin-1", errors="replace")
        if r.status_code in (401, 403, 429) or (r.status_code == 503 and CHALLENGE.search(text[:4000])):
            raise Blocked(f"HTTP {r.status_code}")
        return Resp(r.status_code, url, text, r.headers)
    raise ConnError("redirecionamentos demais")

# ---------------------------------------------------------------- extracao
def detect_ats(text):
    found = []
    for name, rx in ATS_COMPILED:
        for m in rx.finditer(text or ""):
            slug = next((g for g in m.groups() if g), None)
            if slug and slug.lower() not in SLUG_STOP and len(slug) > 1:
                found.append((name, slug)); break
    found.sort(key=lambda x: (x[0] not in ATS_SUPPORTED, ATS_SUPPORTED.index(x[0]) if x[0] in ATS_SUPPORTED else 99))
    return found

def jobpostings(soup):
    out = []
    def walk(o):
        if isinstance(o, dict):
            t = o.get("@type")
            ts = t if isinstance(t, list) else [t]
            if "JobPosting" in ts:
                out.append(o)
            for v in o.values():
                if isinstance(v, (dict, list)): walk(v)
        elif isinstance(o, list):
            for v in o: walk(v)
    for tag in soup.find_all("script", attrs={"type": re.compile("ld\\+json", re.I)}):
        raw = tag.string or tag.get_text() or ""
        try:
            walk(json.loads(raw, strict=False))
        except Exception:
            try: walk(json.loads(re.sub(r"[\x00-\x1f]", " ", raw)))
            except Exception: pass
    return out

def analyze(url, text):
    soup = BeautifulSoup(text, "lxml")
    feeds = []
    for l in soup.find_all("link", href=True):
        ty = (l.get("type") or "").lower()
        if "rss" in ty or "atom" in ty:
            feeds.append(urljoin(url, l["href"]))
    links = []
    for a in soup.find_all("a", href=True):
        h = a["href"].strip()
        if h.startswith(("mailto:", "javascript:", "tel:", "#")): continue
        links.append((clean(a.get_text(" "))[:80], urljoin(url, h)))
    return {"ld": jobpostings(soup), "ats": detect_ats(text), "feeds": feeds, "links": links, "soup": soup}

def mkjob(title, company, location, url, source, snippet, remote=None, uf=None, city=None, new=False):
    return {"title": short(clean(title), 200), "company": short(clean(company), 120), "location": short(clean(location), 120),
            "url": url, "source": source, "snippet": short(clean(snippet), 300), "remote": remote, "uf": uf, "city": city,
            "new_source": new}

def ld_job(o, page_url, source, host):
    org = o.get("hiringOrganization")
    company = org.get("name") if isinstance(org, dict) else (org if isinstance(org, str) else "") or host
    locs = o.get("jobLocation")
    locs = locs if isinstance(locs, list) else ([locs] if locs else [])
    city = region = country = None
    for l in locs:
        a = l.get("address") if isinstance(l, dict) else None
        if isinstance(a, dict):
            city, region = a.get("addressLocality") or city, a.get("addressRegion") or region
            c = a.get("addressCountry")
            country = (c.get("name") if isinstance(c, dict) else c) or country
    loc = ", ".join(str(x) for x in (city, region, country) if x)
    remote = True if str(o.get("jobLocationType", "")).upper() == "TELECOMMUTE" else (False if loc else None)
    return mkjob(o.get("title") or o.get("name") or "", company, loc, o.get("url") or page_url, source,
                 o.get("description") or "", remote, region, city, new=True)

def remote_from_text(loc):
    n = norm(loc)
    if not n: return None
    return bool(re.search(r"remot|home ?office|anywhere|worldwide", n))

def local_check(profile, job):
    """Deterministico: (local_ok, city_match). None = campo ausente."""
    modo = profile["modo"]
    want_remote = "REMOTO" in modo and "PRESENCIAL" not in modo
    remote = job.get("remote")
    if want_remote:
        return remote, None
    if remote is True:
        return False, None
    uf = profile.get("uf")
    if not uf: return None, None
    names = UF_NAMES.get(uf, [norm(uf)])
    ju = norm(job.get("uf") or "")
    loc = norm(job.get("location") or "") + " " + norm(job.get("title") or "")
    city_match = None
    if profile.get("cidade"):
        c = norm(profile["cidade"])
        city_match = (norm(job.get("city") or "") == c) if job.get("city") else (True if c in loc else None)
    if ju:
        return ju in names, city_match
    if not norm(job.get("location") or ""):
        return None, city_match
    hit = any(re.search(rf"(?<![a-z]){n}(?![a-z])", loc) for n in names) or (
        profile.get("cidade") and norm(profile["cidade"]) in loc)
    return bool(hit), city_match

# ---------------------------------------------------------------- E3a / E3b
def e3a(ctx, niche):
    prof, terms = niche["profile"], niche["plan"]["terms_pt"]
    jobs, seen = [], set()
    for term in terms:
        for page in range(2):
            params = {"jobName": term, "limit": 12, "offset": page * 12}
            if prof.get("uf"): params["state"] = UF_STATE[prof["uf"]]
            if "REMOTO" in prof["modo"] and "PRESENCIAL" not in prof["modo"]: params["workplaceType"] = "remote"
            s = now()
            try:
                r = http(ctx, "https://portal.gupy.io/api/job-search/jobs?" + urlencode(params), stage="E3a", robots=False, timeout=20)
                if r.status != 200: raise ConnError(f"HTTP {r.status}")
                j = json.loads(r.text)
                total = j.get("pagination", {}).get("total", 0)
                n_new = 0
                for k, d in enumerate(j.get("data", [])):
                    if d["id"] in seen: continue
                    seen.add(d["id"]); n_new += 1
                    wt = d.get("workplaceType")
                    jb = mkjob(d.get("name"), d.get("careerPageName"), ", ".join(x for x in (d.get("city"), d.get("state")) if x),
                               (d.get("jobUrl") or "").split("?")[0], "gupy-portal", d.get("description") or "",
                               remote=(wt == "remote") if wt else None, uf=d.get("state"), city=d.get("city"))
                    jb["rank"], jb["term"] = k + page * 12, term
                    jobs.append(jb)
                ctx.ev("E3a", f"{term} p{page + 1}", s, now(), True, f"{len(j.get('data', []))} vagas ({n_new} novas), total na API {total}")
                if (page + 1) * 12 >= total: break
            except Exception as e:
                ctx.ev("E3a", f"{term} p{page + 1}", s, now(), False, f"{type(e).__name__}: {str(e)[:100]}")
                break
    return jobs


def ddg_query(ctx, q):
    s = now()
    try:
        r = http(ctx, "https://html.duckduckgo.com/html/", method="POST", data={"q": q}, ua=BROWSER_UA, stage="E3b",
                 robots=False, timeout=20, pre_send=lambda: not ctx.ddg_blocked)
    except Skipped:
        ctx.ev("E3b", q, s, now(), False, "PULADA: bloqueio anterior detectado (nao insistimos)")
        return {"query": q, "ok": False, "status": "PULADA", "results": [], "detail": "bloqueio anterior"}
    except Exception as e:
        ctx.ev("E3b", q, s, now(), False, f"{type(e).__name__}: {str(e)[:100]}")
        return {"query": q, "ok": False, "status": "ERRO", "results": [], "detail": str(e)[:100]}
    soup = BeautifulSoup(r.text, "lxml")
    if r.status == 202 or "anomaly" in r.text[:20000] or (r.status != 200):
        ctx.ddg_blocked = True
        ctx.ev("E3b", q, s, now(), False, f"BLOQUEADO (HTTP {r.status}, desafio anti-bot do DuckDuckGo); nao contornado")
        return {"query": q, "ok": False, "status": "BLOQUEADO", "results": [], "detail": f"HTTP {r.status} anomaly"}
    res = []
    for a in soup.select("a.result__a"):
        h = a.get("href", "")
        if "/y.js" in h or "ad_provider" in h: continue
        if "uddg=" in h:
            h = parse_qs(urlparse("https:" + h if h.startswith("//") else h).query).get("uddg", [""])[0]
        if h.startswith("http"):
            res.append({"url": h, "title": clean(a.get_text(" "))[:120]})
    ctx.ev("E3b", q, s, now(), True, f"{len(res)} resultados")
    return {"query": q, "ok": True, "status": "OK", "results": res, "detail": f"{len(res)} resultados"}

# ---------------------------------------------------------------- E4
def canon(url):
    p = urlparse(url if "//" in url else "https://" + url)
    host = p.netloc.lower().split(":")[0]
    if host.startswith("www."): host = host[4:]
    parts = [x for x in p.path.split("/") if x]
    if any(host == d or host.endswith("." + d) for d in MULTITENANT) and parts and not host.startswith("api."):
        return f"{host}/{parts[0].lower()}", host
    return host, host

def policy(key, host):
    if host in ("portal.gupy.io", "gupy.io") or key.startswith(("portal.gupy.io", "gupy.io/")):
        return "ja conectada (E3a: Gupy portal)"
    if "pandape.infojobs.com.br" in host:
        return None
    for reason, pats in BLOCK_POLICY:
        for p in pats:
            hit = (p in host) if "." not in p else re.search(r"(^|\.)" + re.escape(p.rstrip(".")) + r"(\.|$)", host)
            if hit:
                return f"ignorado por politica (bloqueio/ToS): {reason}"
    return None

def e4(ctx, niche, searches):
    s = now()
    cands, order_plan, order_search = {}, [], []
    ignored, dups = [], 0
    def add(url, origem, nome=None, search_url=None, query=None):
        nonlocal dups
        key, host = canon(url)
        if not host or "." not in host: return
        if key in cands:
            c = cands[key]
            if origem not in c["origem"]: c["origem"].append(origem)
            if search_url and not c.get("result_url"): c["result_url"] = search_url
            if search_url: c["queries"].append(query)
            dups += 1
            return
        reason = policy(key, host)
        c = {"key": key, "host": host, "origem": [origem], "nome": nome, "result_url": search_url, "queries": [query] if query else [],
             "status": "IGNORADO" if reason else "PENDENTE", "motivo": reason, "estrategia": None, "ats": None, "slug": None,
             "e6": None}
        cands[key] = c
        if not reason:
            (order_plan if origem == "plano IA" else order_search).append(key)
    for e in niche["plan"]["employers"]:
        add(e["domain_hint"], "plano IA", nome=e["name"])
    raw_domains = set(canon(e["domain_hint"])[0] for e in niche["plan"]["employers"])
    for sr in searches:
        for rr in sr["results"]:
            raw_domains.add(canon(rr["url"])[0])
            add(rr["url"], "busca web", search_url=rr["url"], query=sr["query"])
    keep, i = [], 0
    pl, se = list(order_plan), list(order_search)
    # intercala plano IA e busca web ate o teto
    while len(keep) < MAX_CANDIDATES and (pl or se):
        for lst in (pl, se):
            if lst and len(keep) < MAX_CANDIDATES:
                keep.append(lst.pop(0))
    for k in pl + se:
        cands[k]["status"], cands[k]["motivo"] = "ADIADO", f"limite de {MAX_CANDIDATES} candidatos sondados por nicho"
    for pos, k in enumerate(keep): cands[k]["posicao"] = pos + 1
    ctx.ev("E4", "filtro e dedup", s, now(), True,
           f"{len(raw_domains)} dominios brutos, {len(order_plan) + len(order_search)} apos politica, {len(keep)} a sondar, {dups} duplicados")
    return cands, keep, {"dominios_brutos": len(raw_domains), "pos_filtro": len(order_plan) + len(order_search), "duplicados": dups,
                         "ignorados_politica": sum(1 for c in cands.values() if c["status"] == "IGNORADO")}

# ---------------------------------------------------------------- E5
def rank_links(links, host_set):
    out = []
    for text, h in links:
        p = urlparse(h)
        if p.netloc.lower().removeprefix("www.") not in host_set: continue
        if re.search(r"\.(pdf|jpg|png|zip|docx?)$", p.path, re.I): continue
        if CAREER_HINT.search(text) or CAREER_HINT.search(p.path):
            sc = 0 if re.search(r"carreira|careers|trabalhe", text + p.path, re.I) else 1
            out.append((sc, h))
    out.sort(key=lambda x: x[0])
    seen, res = set(), []
    for _, h in out:
        if h.split("#")[0] not in seen:
            seen.add(h.split("#")[0]); res.append(h.split("#")[0])
    return res

def sitemap_urls(ctx, base, dl, cnt, host_robots):
    cand = host_robots.get("sitemaps") or [base + "/sitemap.xml"]
    cand = sorted(cand, key=lambda u: not JOB_PATH.search(u))[:2]
    urls = []
    for sm in cand:
        r = http(ctx, sm, stage="E5", deadline=dl, counter=cnt)
        if r.status != 200 or "<" not in r.text[:200]: continue
        soup = BeautifulSoup(r.text, "lxml-xml")
        subs = [x.get_text().strip() for x in soup.select("sitemap > loc")]
        if subs:
            pick = [u for u in subs if JOB_PATH.search(u)]
            if not pick: continue
            r = http(ctx, pick[0], stage="E5", deadline=dl, counter=cnt)
            if r.status != 200: continue
            soup = BeautifulSoup(r.text, "lxml-xml")
        urls += [x.get_text().strip() for x in soup.select("url > loc") if JOB_PATH.search(urlparse(x.get_text().strip()).path)]
        if urls: break
    return urls

def feed_items(text, base):
    soup = BeautifulSoup(text, "lxml-xml")
    items = []
    for it in soup.find_all(["item", "entry"]):
        link = it.find("link")
        href = (link.get("href") if link is not None and link.get("href") else (link.get_text().strip() if link is not None else ""))
        t = it.find("title"); d = it.find(["description", "summary", "content"])
        items.append({"title": clean(t.get_text()) if t else "", "url": href, "snippet": clean(d.get_text()) if d else ""})
    return items

def probe(ctx, c):
    s, dl, cnt = now(), ctx.at(PROBE_DEADLINE), Counter(PROBE_PAGE_BUDGET)
    x = {}
    try:
        res = _probe(ctx, c, dl, cnt, x)
    except RobotsDisallow: res = ("REJEITADO", "robots", None, "Disallow para o nosso User-Agent")
    except Blocked as e: res = ("REJEITADO", "captcha/403", None, f"BLOQUEADO ({e}); nao contornado")
    except DnsError as e: res = ("REJEITADO", "dominio_inexistente", None, "dns: dominio nao resolve")
    except Gone as e: res = ("REJEITADO", "dominio_inexistente", None, str(e))
    except RobotsUnavailable as e: res = ("ADIADO", "robots inacessivel", None, str(e))
    except DeadlineExceeded: res = ("REJEITADO", "timeout", None, f"prazo de {PROBE_DEADLINE:.0f} s")
    except ConnError as e: res = ("REJEITADO", "erro_conexao", None, str(e)[:100])
    except Exception as e: res = ("REJEITADO", "erro_interno", None, f"{type(e).__name__}: {str(e)[:100]}")
    c["status"], c["motivo"], c["estrategia"], c["detalhe"] = res
    c["_x"] = x
    if x.get("ats"): c["ats"], c["slug"] = x["ats"]
    c["paginas_lidas"], c["requisicoes_e5"] = x.get("pages", 0), cnt.n
    c["e5_start_s"], c["e5_end_s"] = ctx.rel(s), ctx.rel()
    ctx.ev("E5", c["key"], s, now(), c["status"] == "ACEITO",
           f"{c['status']} {c['estrategia'] or c['motivo'] or ''} ({cnt.n} pag.)".strip())
    return c

def _probe(ctx, c, dl, cnt, x):
    host, keyhost = c["host"], c["key"].split("/")[0]
    hosts = {keyhost, keyhost.removeprefix("www.")}
    # candidato que ja e um ATS (vindo da busca ou do plano): detecta pela URL
    if c.get("result_url") and any(keyhost.endswith(d) for d in MULTITENANT + ("gupy.io", "pandape.infojobs.com.br")) or keyhost.endswith(".gupy.io"):
        ats = detect_ats(c.get("result_url") or "https://" + c["key"])
        if ats:
            x["ats"] = ats[0]
            if ats[0][0] == "gupy":
                ctx.robots_ok(f"https://{keyhost}/", dl, "E5")
            return ("ACEITO", None, "ATS_API", f"ATS {ats[0][0]} slug {ats[0][1]} (pela URL)")
    base = None
    st = {"robots": 0, "blocked": None, "timeout": False, "ld": [], "ats": [], "feeds": [], "links": [], "pages": 0}
    first = c.get("result_url")
    tried_hosts = [host] if host.startswith("www.") else [host, "www." + host]
    home = None
    for h in tried_hosts:
        try:
            http_probe = http(ctx, f"https://{h}/", stage="E5", deadline=dl, counter=cnt) if not first else None
            home, base = http_probe, f"https://{h}"
            break
        except DnsError:
            if h == tried_hosts[-1]: raise
    seen, queue = set(), []
    base_home = f"{base}/"
    def grab(u, first_page=False):
        try:
            return http(ctx, u, stage="E5", deadline=dl, counter=cnt)
        except RobotsDisallow:
            st["robots"] += 1
            if first_page: raise
        except Blocked as e:
            st["blocked"] = str(e)
            if first_page: raise
        except BudgetExhausted:
            pass
        except (ConnError, DnsError):
            if first_page: raise
        return None
    def hit(): return bool(st["ats"] or st["ld"])
    def take(resp, u):
        a = analyze(resp.url, resp.text)
        st["pages"] += 1
        st["ld"] += [ld_job(o, resp.url, "", urlparse(resp.url).netloc) for o in a["ld"]]
        if a["ld"]:
            x["listing_url"] = resp.url
            x["job_links"] = [h for t, h in a["links"] if JOB_PATH.search(urlparse(h).path) and h != resp.url
                              and urlparse(h).netloc.lower().removeprefix("www.") in hosts]
        st["ats"] += a["ats"]; st["feeds"] += a["feeds"]
        return a
    try:
        if first:
            queue += [first, base_home]
        pages_done = 0
        if home is not None:
            seen.add(base_home)
            if home.status in (404, 410):
                raise Gone(f"http {home.status} na home")
            pages_done = 1
            if 200 <= home.status < 300:
                a = take(home, base)
                hosts.add(urlparse(home.url).netloc.lower().removeprefix("www."))
                queue = rank_links(a["links"], hosts)[:3]
        guess_added = False
        while pages_done < 5 and not hit():
            if not queue:
                if guess_added: break
                queue += [base + g for g in GUESS_PATHS]; guess_added = True
            u = queue.pop(0)
            if u in seen: continue
            seen.add(u)
            resp = grab(u, first_page=(pages_done == 0))
            pages_done += 1
            if resp is None or not (200 <= resp.status < 300): continue
            a = take(resp, u)
            hosts.add(urlparse(resp.url).netloc.lower().removeprefix("www."))
            if st["pages"] <= 2:
                queue += [l for l in rank_links(a["links"], hosts)[:3] if l not in seen]
        if st["ats"]:
            x["ats"] = st["ats"][0]
            return ("ACEITO", None, "ATS_API", f"ATS {st['ats'][0][0]} slug {st['ats'][0][1]}")
        if st["ld"]:
            x["ld_jobs"] = st["ld"]
            return ("ACEITO", None, "JSON_LD", f"{len(st['ld'])} JobPosting em {x.get('listing_url')}")
        # sitemap
        if st["pages"]:
            try:
                info = ctx.robots_info(base, dl, "E5")
                urls = sitemap_urls(ctx, base, dl, cnt, info)
                tk = tokens(c.get("nome") or "")
                if urls:
                    r = grab(urls[0])
                    if r and r.status == 200:
                        ld = jobpostings(BeautifulSoup(r.text, "lxml"))
                        if ld:
                            x["sitemap_urls"] = urls
                            x["ld_jobs"] = [ld_job(o, r.url, "", urlparse(r.url).netloc) for o in ld]
                            return ("ACEITO", None, "SITEMAP_JSON_LD", f"{len(urls)} URLs de vaga no sitemap; JobPosting verificado")
            except (BudgetExhausted, RobotsDisallow, Blocked):
                pass
            for fu in dict.fromkeys(st["feeds"]):
                r = grab(fu)
                if r and r.status == 200:
                    items = feed_items(r.text, fu)
                    if any(JOB_PATH.search(urlparse(i["url"]).path) or re.search(r"vaga|job|carreir|estagi|oportunidade", norm(i["title"])) for i in items):
                        x["feed_items"] = items
                        return ("ACEITO", None, "FEED", f"feed com {len(items)} itens")
                break
    except DeadlineExceeded:
        st["timeout"] = True
    if st["blocked"] and not st["pages"]:
        return ("REJEITADO", "captcha/403", None, f"BLOQUEADO ({st['blocked']}); nao contornado")
    if st["robots"] and not st["pages"]:
        return ("REJEITADO", "robots", None, "Disallow para o nosso User-Agent")
    if st["timeout"]:
        return ("REJEITADO", "timeout", None, f"prazo de {PROBE_DEADLINE:.0f} s apos {st['pages']} pag.")
    extra = f" ({st['robots']} pag. bloqueadas por robots)" if st["robots"] else ""
    return ("REJEITADO", "sem_vagas_legiveis_por_maquina", None, f"{st['pages']} pag. lidas, sem ATS/JSON-LD/sitemap/feed{extra}")

# ---------------------------------------------------------------- E6
def find_jobs(o, out=None):
    out = [] if out is None else out
    if isinstance(o, list):
        if o and all(isinstance(i, dict) for i in o) and sum(1 for i in o if ("name" in i or "title" in i) and ("id" in i or "jobUrl" in i)) >= max(1, len(o) // 2):
            out.append(o)
        for i in o: find_jobs(i, out)
    elif isinstance(o, dict):
        for v in o.values(): find_jobs(v, out)
    return out

def collect(ctx, c, term_tokens):
    s, dl = now(), ctx.at(COLLECT_BUDGET)
    x, jobs, status, detail, total = c.get("_x", {}), [], "OK", "", None
    est, host = c["estrategia"], c["host"]
    src = c["key"]
    reqs0 = 0
    try:
        if est == "ATS_API":
            name, slug = x["ats"]
            if name == "greenhouse":
                r = http(ctx, f"https://boards-api.greenhouse.io/v1/boards/{slug}/jobs", stage="E6", deadline=dl, robots=False)
                if r.status != 200: raise ConnError(f"greenhouse HTTP {r.status} (slug invalido?)")
                for d in json.loads(r.text).get("jobs", []):
                    loc = (d.get("location") or {}).get("name", "")
                    jobs.append(mkjob(d.get("title"), slug, loc, d.get("absolute_url"), src, "", remote_from_text(loc), new=True))
            elif name == "lever":
                r = http(ctx, f"https://api.lever.co/v0/postings/{slug}?mode=json", stage="E6", deadline=dl, robots=False)
                if r.status != 200: raise ConnError(f"lever HTTP {r.status} (slug invalido?)")
                for d in json.loads(r.text):
                    loc = (d.get("categories") or {}).get("location", "")
                    jobs.append(mkjob(d.get("text"), slug, loc, d.get("hostedUrl"), src, d.get("descriptionPlain") or "", remote_from_text(loc), new=True))
            elif name == "ashby":
                r = http(ctx, f"https://api.ashbyhq.com/posting-api/job-board/{slug}", stage="E6", deadline=dl, robots=False)
                if r.status != 200: raise ConnError(f"ashby HTTP {r.status} (slug invalido?)")
                for d in json.loads(r.text).get("jobs", []):
                    loc = d.get("location") or ""
                    rem = True if d.get("isRemote") else remote_from_text(loc)
                    jobs.append(mkjob(d.get("title"), slug, loc, d.get("jobUrl"), src, d.get("descriptionPlain") or "", rem, new=True))
            elif name == "gupy":
                r = http(ctx, f"https://{slug}.gupy.io/", stage="E6", deadline=dl)
                if r.status != 200: raise ConnError(f"gupy empresa HTTP {r.status}")
                soup = BeautifulSoup(r.text, "lxml")
                nd = soup.find("script", id="__NEXT_DATA__")
                lists = find_jobs(json.loads(nd.string)) if nd and nd.string else []
                for lst in lists:
                    for d in lst:
                        w = d.get("workplace") or {}
                        ad = w.get("address") or {}
                        city, state = ad.get("city") or d.get("city"), ad.get("state") or d.get("state")
                        wt = w.get("workplaceType") or d.get("workplaceType")
                        jobs.append(mkjob(d.get("name") or d.get("title"), d.get("careerPageName") or slug,
                                          ", ".join(x2 for x2 in (city, state) if x2),
                                          f"https://{slug}.gupy.io/jobs/{d['id']}" if d.get("id") else f"https://{slug}.gupy.io/",
                                          src, d.get("description") or d.get("department") or "",
                                          (wt == "remote") if wt else None, state, city, new=True))
                    break
                if not jobs:
                    for o in jobpostings(soup):
                        jobs.append(ld_job(o, r.url, src, slug))
                if not jobs:
                    status, detail = "LIMITACAO", "pagina Gupy da empresa sem __NEXT_DATA__ com vagas nem JSON-LD (lista carregada via JS); coletor nao cobre"
            else:
                status, detail = "LIMITACAO", f"coletor para o ATS '{name}' nao implementado no prototipo (so greenhouse/lever/ashby/gupy)"
        elif est in ("JSON_LD", "SITEMAP_JSON_LD"):
            base_jobs = list(x.get("ld_jobs", []))
            for j in base_jobs: j["source"] = src
            seen_urls = {j["url"] for j in base_jobs}
            pool = x.get("job_links", []) if est == "JSON_LD" else x.get("sitemap_urls", [])
            pool = [u for u in dict.fromkeys(pool) if u not in seen_urls and u != x.get("listing_url")]
            pool.sort(key=lambda u: -len(tokens(urlparse(u).path) & term_tokens))
            jobs += base_jobs
            fetched = 0
            for u in pool[: max(0, COLLECT_PAGES - (1 if est == "SITEMAP_JSON_LD" else 0))]:
                try:
                    r = http(ctx, u, stage="E6", deadline=dl)
                except (RobotsDisallow, Blocked) as e:
                    detail += f"[{type(e).__name__}] "; continue
                fetched += 1
                if r.status == 200:
                    for o in jobpostings(BeautifulSoup(r.text, "lxml")):
                        jobs.append(ld_job(o, r.url, src, host))
            detail += f"{fetched} paginas de vaga lidas"
            if not jobs: status = "VAZIO"
        elif est == "FEED":
            for i in x.get("feed_items", []):
                jobs.append(mkjob(i["title"], host, "", i["url"], src, i["snippet"], new=True))
    except DeadlineExceeded:
        status, detail = "TIMEOUT", f"orcamento de {COLLECT_BUDGET:.0f} s estourou ({len(jobs)} vagas parciais mantidas)"
    except Blocked as e:
        status, detail = "BLOQUEADO", f"{e}; nao contornado"
    except RobotsDisallow:
        status, detail = "BLOQUEADO", "robots.txt proibe a pagina de coleta"
    except Exception as e:
        status, detail = "FALHA", f"{type(e).__name__}: {str(e)[:120]}"
    if status == "OK" and not jobs: status = "VAZIO"
    total = len(jobs)
    jobs = [j for j in jobs if j["title"]]
    jobs.sort(key=lambda j: -len(tokens(j["title"]) & term_tokens))
    jobs = jobs[:JOBS_PER_SOURCE]
    c["e6"] = {"status": status, "detalhe": detail or f"{total} vagas", "total_na_fonte": total, "vagas": len(jobs),
               "start_s": ctx.rel(s), "end_s": ctx.rel()}
    ctx.ev("E6", c["key"], s, now(), status == "OK", f"{status}: {len(jobs)} vagas. {detail}".strip())
    return jobs

# ---------------------------------------------------------------- E7 (Jev)
ENV_FILES = [os.path.join(HERE, ".env")]

def read_key(name):
    """Le a chave do ambiente ou de um .env (so a linha da variavel pedida; nunca imprime)."""
    if os.environ.get(name): return os.environ[name]
    for path in ENV_FILES:
        if not os.path.isfile(path): continue
        for line in open(path, encoding="utf-8"):
            if line.startswith(name + "="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit(f"{name} ausente: defina a variavel de ambiente ou coloque {name}=... em um .env ao lado do script")

class Jev:
    def __init__(self):
        self.key, self.tokens, self.lock = read_key("TYPESAFE_API_KEY"), 0, threading.Lock()
    def cost(self): return self.tokens * JEV_PRICE / 1e6
    def ask(self, state, questions):
        for attempt in range(5):
            if self.cost() > JEV_BUDGET_USD: raise JevBudget(f"teto US$ {JEV_BUDGET_USD} atingido")
            r = requests.post(JEV_URL, json={"model": JEV_MODEL, "state": state, "questions": questions}, timeout=60,
                              headers={"Authorization": "Bearer " + self.key})
            if r.status_code == 200:
                j = r.json()
                with self.lock: self.tokens += j["usage"]["input_tokens"]
                return j["answers"]
            if r.status_code in (429, 500, 502, 503):
                time.sleep(min(30.0, float(r.headers.get("retry-after", 2 ** attempt)))); continue
            raise ConnError(f"Jev HTTP {r.status_code}: {r.text[:150].replace(self.key, '***')}")
        raise ConnError("Jev falhou apos tentativas")

OPENAI_URL = "https://api.openai.com/v1/chat/completions"
OPENAI_PRICES = {"gpt-4o-mini": (0.15, 0.60), "gpt-4.1-mini": (0.40, 1.60), "gpt-4.1-nano": (0.10, 0.40)}  # US$/1M tokens (entrada, saida)
PLAN_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "required": ["familias_adjacentes", "terms_pt", "terms_en", "web_queries", "employers", "source_types"],
    "properties": {
        "familias_adjacentes": {"type": "array", "items": {"type": "string"}},
        "terms_pt": {"type": "array", "items": {"type": "string"}},
        "terms_en": {"type": "array", "items": {"type": "string"}},
        "web_queries": {"type": "array", "items": {"type": "string"}},
        "employers": {"type": "array", "items": {
            "type": "object", "additionalProperties": False, "required": ["name", "domain_hint"],
            "properties": {"name": {"type": "string"}, "domain_hint": {"type": "string"}}}},
        "source_types": {"type": "array", "items": {"type": "string"}},
    },
}
PLAN_SYSTEM = (
    "Voce e o planejador de fontes de um agregador de vagas brasileiro. Dado o perfil de um candidato, devolva um plano para "
    "encontrar vagas dele: familias profissionais adjacentes; 4 a 6 termos de busca em portugues (terms_pt) e 2 a 4 em ingles "
    "(terms_en), do mais especifico ao mais amplo; 4 a 5 consultas de busca na web (web_queries) para achar portais de vagas e "
    "paginas de carreira desse nicho e da regiao; 5 a 8 empregadores provaveis (name e domain_hint = dominio principal, ex.: "
    "empresa.com.br, SOMENTE se tiver certeza de que o dominio existe; nao invente); e tipos de fonte (source_types). "
    "Nao inclua grandes portais generalistas (Indeed, LinkedIn, Glassdoor, Catho, Vagas.com). Responda apenas com o JSON do esquema.")

class Planner:
    """E2 real: pede a um LLM da OpenAI o plano de fontes para o perfil. Registra tokens, custo e tempo."""
    def __init__(self, model):
        self.model, self.key = model, read_key("OPENAI_API_KEY")
        if model not in OPENAI_PRICES: print(f"aviso: preco de {model} desconhecido; custo E2 sera 0", flush=True)
    def plan(self, prof):
        user = (f"Perfil: area {prof['area']}; nivel {prof['nivel']}; modo de trabalho {prof['modo']}; "
                f"local {prof['local']}; UF {prof.get('uf') or 'n/a'}.")
        body = {"model": self.model, "max_completion_tokens": 900,
                "messages": [{"role": "system", "content": PLAN_SYSTEM}, {"role": "user", "content": user}],
                "response_format": {"type": "json_schema", "json_schema": {"name": "plano", "strict": True, "schema": PLAN_SCHEMA}}}
        for attempt in range(3):
            r = requests.post(OPENAI_URL, json=body, timeout=45, headers={"Authorization": "Bearer " + self.key})
            if r.status_code == 200:
                j = r.json()
                plan = json.loads(j["choices"][0]["message"]["content"])
                u = j.get("usage", {})
                pin, pout = OPENAI_PRICES.get(self.model, (0, 0))
                usd = u.get("prompt_tokens", 0) * pin / 1e6 + u.get("completion_tokens", 0) * pout / 1e6
                return plan, {"tokens_in": u.get("prompt_tokens", 0), "tokens_out": u.get("completion_tokens", 0), "usd": round(usd, 6)}
            if r.status_code in (429, 500, 502, 503):
                time.sleep(min(10.0, float(r.headers.get("retry-after", 2 ** attempt)))); continue
            raise ConnError(f"OpenAI HTTP {r.status_code}: {r.text[:150].replace(self.key, '***')}")
        raise ConnError("OpenAI falhou apos tentativas")

FIT_Q = {"fit": {"type": "noul", "instructions":
         "Does this job posting suit the candidate profile (professional area and seniority level)? "
         "If the job belongs to a different professional area than the profile, it does not fit."}}

def e7(ctx, niche, jobs, jev):
    prof = niche["profile"]
    pdesc = (f"Candidate profile: area {prof['area']}; level {prof['nivel']}; work mode {prof['modo']}; location {prof['local']}.")
    def uniq_key(j): return (j["url"] or "").split("?")[0] or (norm(j["title"]) + "|" + norm(j["company"]))
    seen, seen2, uniq = set(), set(), []
    for j in jobs:
        k = uniq_key(j)
        k2 = norm(j["title"]) + "|" + norm(j["company"]) + "|" + norm(j["location"])
        if k in seen or k2 in seen2: continue
        seen.add(k); seen2.add(k2); uniq.append(j)
    uniq.sort(key=lambda j: (not j["new_source"], j.get("local_ok") is False, j.get("rank", 0)))
    sel = uniq[:MAX_JOBS_E7]
    def one(j):
        s = now()
        state = (f"{pdesc} Job posting: title: {j['title']}; company: {j['company']}; location: {j['location'] or 'n/a'}; "
                 f"excerpt: {j['snippet'] or 'n/a'}")
        try:
            a = jev.ask(state, FIT_Q)
            j["fit"] = round(float(a["fit"]["noul"]), 4)
            ctx.ev("E7", short(j["title"], 50), s, now(), True, f"fit {j['fit']:.2f}")
        except JevBudget as e:
            j["fit"] = None; j["erro"] = str(e)
            ctx.ev("E7", short(j["title"], 50), s, now(), False, str(e))
        except Exception as e:
            j["fit"] = None; j["erro"] = str(e)[:100]
            ctx.ev("E7", short(j["title"], 50), s, now(), False, f"{type(e).__name__}: {str(e)[:80]}")
        j["e7_start_s"], j["e7_end_s"] = ctx.rel(s), ctx.rel()
    with ThreadPoolExecutor(JEV_PAR) as ex:
        list(ex.map(one, sel))
    return uniq, len(sel)

# ---------------------------------------------------------------- run
def assign_lanes(events):
    by = {}
    for e in events:
        if e["start_s"] is not None: by.setdefault(e["stage"], []).append(e)
    for evs in by.values():
        ends = []
        for e in sorted(evs, key=lambda e: e["start_s"]):
            for i, en in enumerate(ends):
                if en <= e["start_s"] + 1e-9:
                    e["lane"], ends[i] = i, e["end_s"]; break
            else:
                e["lane"] = len(ends); ends.append(e["end_s"])

def run_niche(niche, label, jev, planner=None):
    ctx = Ctx()
    prof = niche["profile"]
    tok0 = jev.tokens
    # E0: lookup trivial da "ficha" (dict), sempre miss para nicho desconhecido
    s = now(); FICHAS = {}; _ = FICHAS.get((prof["area"], prof.get("uf"))); ctx.ev("E0", "lookup ficha (miss)", s, now(), True, "nicho desconhecido: sem ficha")
    pinfo = {"modo": "arquivo (plans.json)", "modelo": None, "e2_medido": False, "usd": 0.0, "erro": None}
    if planner:
        s = now()
        try:
            plan, u = planner.plan(prof)
            niche = dict(niche, plan=plan)
            pinfo.update({"modo": "openai", "modelo": planner.model, "e2_medido": True, "usd": u["usd"]})
            ctx.ev("E2", f"planejador {planner.model}", s, now(), True,
                   f"{u['tokens_in']} tok entrada, {u['tokens_out']} tok saida, US$ {u['usd']:.5f}; {len(plan['employers'])} empregadores, {len(plan['web_queries'])} consultas")
        except Exception as e:
            pinfo.update({"modo": "openai_falhou", "modelo": planner.model, "erro": f"{type(e).__name__}: {str(e)[:150]}"})
            ctx.ev("E2", f"planejador {planner.model}", s, now(), False, f"falhou: {pinfo['erro']}; usando o plano de plans.json")
            print(f"   E2 falhou ({pinfo['erro']}); usando plans.json", flush=True)
    pending = [("E1", "corpus atual + avisos: nao medido aqui")]
    if not pinfo["e2_medido"]:
        pending.append(("E2", "planejador por IA: nao medido; plano escrito em plans.json"))
    for st, txt in pending:
        ctx.events.append({"stage": st, "item": txt, "lane": 0, "start_s": None, "end_s": None, "ok": None,
                           "detail": f"nao medido, estimado {EST[st][0]}-{EST[st][2]} s", "medido": False, "est": EST[st]})
    term_tokens = tokens(" ".join(niche["plan"]["terms_pt"] + niche["plan"]["terms_en"] + [prof["area"]]))
    with ThreadPoolExecutor(2) as top:
        fa = top.submit(e3a, ctx, niche)
        with ThreadPoolExecutor(3) as sp:
            searches = list(sp.map(lambda q: ddg_query(ctx, q), niche["plan"]["web_queries"]))
        cands, keep, f4 = e4(ctx, niche, searches)
        t_e4 = ctx.rel()
        e6_futs = []
        e6_jobs = []
        e6_pool = ThreadPoolExecutor(5)
        def probe_then_collect(k):
            c = probe(ctx, cands[k])
            if c["status"] == "ACEITO":
                e6_futs.append(e6_pool.submit(collect, ctx, c, term_tokens))
            return c
        with ThreadPoolExecutor(PROBE_PAR) as pp:
            list(pp.map(probe_then_collect, keep))
        wait(e6_futs)
        for f in e6_futs: e6_jobs += f.result()
        e6_pool.shutdown()
        gupy_jobs = fa.result()
    all_jobs = e6_jobs + gupy_jobs
    for j in all_jobs:
        j["local_ok"], j["city_match"] = local_check(prof, j)
    s7 = now()
    uniq, n_sel = e7(ctx, niche, all_jobs, jev)
    for j in uniq:
        j["classificada"] = j.get("fit") is not None
        j["fit_class"] = None if j.get("fit") is None else ("relevante" if j["fit"] >= 0.7 else ("borderline" if j["fit"] >= 0.5 else "descartada"))
    total_s = ctx.rel()
    assign_lanes(ctx.events)
    rel = [j for j in uniq if j.get("fit_class") == "relevante"]
    ev5 = [e for e in ctx.events if e["stage"] == "E5" and e["ok"]]
    ev7r = [j["e7_end_s"] for j in rel]
    plan_c = [c for c in cands.values() if "plano IA" in c["origem"] and c["status"] not in ("ADIADO", "IGNORADO", "PENDENTE")]
    invalid = [c["key"] for c in plan_c if c["motivo"] == "dominio_inexistente"]
    cost = (jev.tokens - tok0) * JEV_PRICE / 1e6
    run = {
        "id": f"{niche['id']}#{label}", "nicho": niche["id"], "run": label, "titulo": niche["titulo"], "profile": prof,
        "plan": niche["plan"],
        "eventos": ctx.events,
        "consultas": [{"query": s_["query"], "status": s_["status"], "n_resultados": len(s_["results"]), "detalhe": s_["detail"],
                       "resultados": s_["results"]} for s_ in searches],
        "candidatos": [{k: v for k, v in c.items() if k != "_x"} for c in cands.values()],
        "vagas": uniq,
        "funil": {"consultas": len(searches), "consultas_ok": sum(1 for s_ in searches if s_["ok"]),
                  "dominios_brutos": f4["dominios_brutos"], "pos_filtro": f4["pos_filtro"], "sondados": len(keep),
                  "aceitos": sum(1 for c in cands.values() if c["status"] == "ACEITO"),
                  "aceitos_com_vagas": sum(1 for c in cands.values() if c["status"] == "ACEITO" and c["e6"] and c["e6"]["vagas"] > 0),
                  "vagas_e3a": len(gupy_jobs), "vagas_e6": len(e6_jobs), "vagas_coletadas": len(all_jobs),
                  "vagas_unicas": len(uniq), "classificadas": n_sel,
                  "relevantes": len(rel), "borderline": sum(1 for j in uniq if j.get("fit_class") == "borderline"),
                  "relevantes_local_ok": sum(1 for j in rel if j["local_ok"] is True),
                  "relevantes_local_desconhecido": sum(1 for j in rel if j["local_ok"] is None),
                  "relevantes_fonte_nova": sum(1 for j in rel if j["new_source"]),
                  "duplicados": f4["duplicados"], "ignorados_politica": f4["ignorados_politica"]},
        "custo": {"tokens_in": jev.tokens - tok0, "usd": round(cost, 6), "e2_estimado_usd": 0.0005, "e2_usd": pinfo["usd"]},
        "planner": pinfo,
        "marcos": {"primeiro_candidato_s": t_e4, "primeira_fonte_aceita_s": min((e["end_s"] for e in ev5), default=None),
                   "primeira_vaga_relevante_s": min(ev7r, default=None), "fim_s": total_s},
        "requisicoes": {"por_etapa": ctx.reqs, "total": sum(ctx.reqs.values())},
        "alucinacao": {"employers_plano": len(niche["plan"]["employers"]), "sondados": len(plan_c), "invalidos": invalid},
    }
    return run


def main():
    ap = argparse.ArgumentParser(description="Teste de descoberta de fontes de vagas por perfil")
    ap.add_argument("--planner", choices=["file", "openai"], default="file",
                    help="file = plano de plans.json (E2 nao medido); openai = chama a API e mede o E2")
    ap.add_argument("--planner-model", default="gpt-4o-mini", help="modelo OpenAI do planejador (padrao gpt-4o-mini)")
    ap.add_argument("--only", default=None, help='lista separada por virgula, ex.: "aeroespacial#run 1,enfermagem#run 1"')
    ap.add_argument("--env-file", default=None, help="caminho de um .env com as chaves")
    ap.add_argument("--out", default="results.json", help="arquivo de saida (padrao results.json)")
    args = ap.parse_args()
    if args.env_file: ENV_FILES.insert(0, args.env_file)
    niches = {n["id"]: n for n in json.load(open(os.path.join(HERE, "plans.json"), encoding="utf-8"))["niches"]}
    seq = [("aeroespacial", "run 1"), ("agronomia", "run 1"), ("enfermagem", "run 1"), ("aeroespacial", "run 2")]
    only = [x.strip() for x in args.only.split(",")] if args.only else None
    planner = Planner(args.planner_model) if args.planner == "openai" else None
    jev, runs = Jev(), []
    for i, (nid, label) in enumerate(seq):
        if only and f"{nid}#{label}" not in only: continue
        print(f"== {nid} {label}", flush=True)
        try:
            run = run_niche(niches[nid], label, jev, planner)
        except JevBudget as e:
            print("ABORTADO:", e); break
        runs.append(run)
        f = run["funil"]
        print(f"   total {run['marcos']['fim_s']} s | aceitos {f['aceitos']} | vagas {f['vagas_coletadas']} | relevantes {f['relevantes']} "
              f"| US$ {run['custo']['usd']:.5f} | req {run['requisicoes']['total']} | jev acumulado US$ {jev.cost():.5f}", flush=True)
        out = {"gerado_em": datetime.datetime.now().isoformat(timespec="seconds"), "user_agent": UA, "estimativas": EST,
               "jev": {"modelo": JEV_MODEL, "tokens_in": jev.tokens, "usd": round(jev.cost(), 6), "teto_usd": JEV_BUDGET_USD},
               "runs": runs}
        json.dump(out, open(os.path.join(HERE, args.out), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        if jev.cost() > JEV_BUDGET_USD:
            print("ABORTADO: teto de gasto do Jev atingido"); break
        time.sleep(3)

if __name__ == "__main__":
    main()
