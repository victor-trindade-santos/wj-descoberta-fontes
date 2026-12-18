"""Prototipo de medicao: descoberta de fontes de vagas por perfil (nichos desconhecidos).
Mede o tempo real de E0, E3a, E3b, E4, E5, E6, E7. E1 nunca e medido aqui.
E2 (planejador por IA) so e medido com --planner openai; sem a flag usa o plano escrito em plans.json.
Nada e gravado fora desta pasta.

Uso:
  python descoberta.py                                   # plano de plans.json (E2 nao medido)
  python descoberta.py --planner openai                  # E2 medido com a API da OpenAI (OPENAI_API_KEY)
  python descoberta.py --planner openai --planner-model gpt-4.1-mini
  python descoberta.py --planner openai --search brave   # busca web por API (BRAVE_API_KEY); tambem: tavily (TAVILY_API_KEY)
  python descoberta.py --only "aeroespacial#run 1,enfermagem#run 1"
Chaves (variavel de ambiente ou arquivo .env na pasta do script / --env-file): TYPESAFE_API_KEY (Jev), OPENAI_API_KEY,
BRAVE_API_KEY ou TAVILY_API_KEY (opcional; sem elas a busca usa o HTML do DuckDuckGo, que costuma bloquear).
"""
import argparse, json, os, re, sys, time, socket, threading, html as htmllib, unicodedata, datetime, heapq, itertools, statistics
from concurrent.futures import ThreadPoolExecutor, Future, wait
from itertools import zip_longest
from urllib.parse import urlparse, urljoin, parse_qs, urlencode, quote
from urllib import robotparser
import requests, truststore
truststore.inject_into_ssl()
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
import warnings
warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)  # feeds/sitemaps lidos pelo parser de HTML: so para achar links

HERE = os.path.dirname(os.path.abspath(__file__))
UA = "WatchJobsDiscoveryProbe/0.1"
UA_TOKEN = "WatchJobsDiscoveryProbe"
BROWSER_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
              "Chrome/124.0.0.0 Safari/537.36")
now = time.perf_counter

MAX_CANDIDATES = 20
EARLY_CANDS = 6  # candidatos da busca web basica sondados antes de o E2 terminar (o resto espera o plano para disputar as vagas com os empregadores)
PROBE_PAR, PROBE_DEADLINE, PROBE_PAGE_BUDGET, PROBE_MAX_PAGES = 8, 10.0, 8, 5
# prazo da sondagem adaptativo: PROBE_LAT_K requisicoes na mediana de latencia medida ate agora, entre PROBE_DEADLINE e PROBE_DEADLINE_MAX
PROBE_LAT_K, PROBE_DEADLINE_MAX, PROBE_LAT_MIN_N = 5, 15.0, 3
# fonte promissora (pagina com lista de vagas) que estourou o prazo: re-sondada 1 vez com o prazo x REPROBE_FATOR, se ainda couber ate FASE1_ALVO_S
REPROBE_FATOR, FASE1_ALVO_S = 1.5, 35.0
# fase 1 = 1a entrega ao usuario: fecha (fim_s + contagem) ao bater a meta de compativeis ou em FASE1_MAX_S, o que vier primeiro.
# Nada e cancelado: sondagens, coletas e Jev em voo terminam depois e somam no total (e na decisao da fase 2)
FASE1_MAX_S = 40.0
EARLY_SITEMAP_WAIT = 3.0  # com desistencia antecipada, espera no maximo isto pelo sitemap antes de rejeitar
PROBE_HOST_GAP, PROBE_BATCH = 0.4, 3   # sondagem: ate 2,5 req/s por host (so E5; coleta de API continua em 1 req/s) e 3 paginas em paralelo
COLLECT_BUDGET, COLLECT_PAGES = 8.0, 8
JEV_URL, JEV_MODEL, JEV_PRICE = "https://api.typesafe.ai/v1/systemone", "jev-1.14.0", 0.042
JEV_BUDGET_USD = 0.05
MAX_JOBS_E7, JEV_PAR = 100, 8
JEV_FILA = True  # C (HANDOFF 6.6-12): fila global do Jev por prioridade com troca no teto; --sem-fila-jev volta ao FIFO por lote
CASSETE = None  # HANDOFF 6.6-12: cassete.Cassete que grava/toca as respostas de http() (teste A/B); None = rede ao vivo
JOBS_PER_SOURCE = 50
# coleta por empresa: vaga de outro local sai antes do JOBS_PER_SOURCE (collect); pandape/greenhouse/workday/ashby no item 6.6-11
FILTRO_LOCAL_ATS = ("inhire", "lever", "gupy", "pandape", "greenhouse", "workday", "ashby")
UF_STATE = {"AC": "Acre", "AL": "Alagoas", "AP": "Amapá", "AM": "Amazonas", "BA": "Bahia", "CE": "Ceará", "DF": "Distrito Federal",
            "ES": "Espírito Santo", "GO": "Goiás", "MA": "Maranhão", "MT": "Mato Grosso", "MS": "Mato Grosso do Sul",
            "MG": "Minas Gerais", "PA": "Pará", "PB": "Paraíba", "PR": "Paraná", "PE": "Pernambuco", "PI": "Piauí",
            "RJ": "Rio de Janeiro", "RN": "Rio Grande do Norte", "RS": "Rio Grande do Sul", "RO": "Rondônia", "RR": "Roraima",
            "SC": "Santa Catarina", "SP": "São Paulo", "SE": "Sergipe", "TO": "Tocantins"}
# A busca da Gupy exige TODAS as palavras do termo: palavras de enchimento zeram o resultado ("vagas agronomia" = 0, "agronomia" = 40)
STOP_TERM = {"vaga", "vagas", "emprego", "empregos", "carreira", "carreiras", "oportunidade", "oportunidades", "trabalho", "trabalhos",
             "trabalhe", "conosco", "de", "da", "do", "das", "dos", "em", "para", "na", "no", "nas", "nos", "a", "o", "e", "as", "os",
             "area", "areas", "programa", "pleno", "plena", "junior", "jr", "senior", "sr", "remoto", "remota", "presencial",
             "hibrido", "home", "office", "com", "por", "sobre", "brasil", "brazil", "job", "jobs", "opening", "openings"}
GENERIC_TERM = {"estagio", "estagiario", "engenheiro", "engenheira", "engenharia", "analista", "assistente", "tecnico", "trainee",
                "auxiliar", "gerente", "coordenador", "profissional", "especialista"}
# degraus ENCURTADOS da escada (prefixos / sem o nivel) que sao so palavras destas nao valem uma consulta; o termo completo sempre roda
SHORTEN_STOP = GENERIC_TERM | {"consultor", "consultora", "pesquisador", "pesquisadora", "supervisor", "supervisora"}
E3A_MAX_QUERIES, GUPY_MIN_LOCAL = 8, 10
# teto da E3a inteira (area + prioritarios + reserva + passada nacional): tempo de parede desde o inicio do run e n. de consultas
E3A_WALL_S, E3A_MAX_REQ = 20.0, 30
LEVEL_WORDS = {"estagio", "trainee"}
# palavras genericas de nome de empresa: nao servem como palpite de slug ("grupo.gupy.io" e outra empresa)
SLUG_NAME_STOP = {"grupo", "hospital", "banco", "instituto", "universidade", "empresa", "companhia", "cia", "centro", "clinica",
                  "laboratorio", "sistema", "servicos", "industria", "comercio", "associacao", "fundacao", "cooperativa", "santa", "sao"}
NIVEL_PT = {"ESTAGIO": "estágio", "JUNIOR": "júnior", "SENIOR": "sênior", "TRAINEE": "trainee"}
# vagas sem pais conhecido (Workday sem faceta de pais): so passam para o Jev com algum sinal de Brasil na localidade (nome do pais,
# estado, ou cidade grande/polo); lista curta por desenho, nao e um gazetteer completo
BR_CIDADES = {"sao paulo", "rio de janeiro", "belo horizonte", "brasilia", "curitiba", "porto alegre", "salvador", "fortaleza", "recife",
              "goiania", "manaus", "belem", "florianopolis", "vitoria", "natal", "joao pessoa", "maceio", "aracaju", "teresina", "sao luis",
              "campo grande", "cuiaba", "palmas", "porto velho", "rio branco", "macapa", "boa vista", "campinas", "santos", "sorocaba",
              "ribeirao preto", "sao jose dos campos", "sao jose do rio preto", "jundiai", "itajuba", "petropolis", "guarulhos", "osasco",
              "barueri", "joinville", "blumenau", "uberlandia", "londrina", "maringa", "niteroi", "betim", "contagem", "anapolis", "macae",
              "gravatai", "caxias do sul", "taubate", "resende", "volta redonda", "mogi das cruzes", "santo andre", "sao bernardo do campo",
              "sao caetano do sul", "diadema", "cajamar", "hortolandia", "paulinia", "indaiatuba", "americana", "piracicaba", "bauru"}
# titulos de formacao/cargo de OUTRO patamar (tecnico, auxiliar) nao servem a um perfil de nivel superior: o fit e limitado a borderline
TIER_LOW = {"tecnico", "tecnica", "auxiliar"}
TIER_CAP = 0.69
# areas em que auxiliar/tecnico e o proprio cargo-alvo (nomes normalizados por norm()); perfis sem nivel tambem ficam fora do teto
TIER_OK_AREAS = {"producao industrial", "trabalho agropecuario", "manutencao predial e zeladoria", "seguranca do trabalho",
                 "qualidade", "quimica", "logistica", "mecanico de manutencao", "cozinha"}
# E2: termos de busca do plano (validados em codigo) e pais do perfil
MAX_TERMS, PRIORITY_TERMS, TERM_MAX_WORDS, E3A_MAX_RESERVE = 10, 4, 3, 4
DEFAULT_COUNTRY = ("Brasil", "BR")
COUNTRY_CODES = {"brasil": "BR", "brazil": "BR", "portugal": "PT", "estados unidos": "US", "united states": "US", "usa": "US",
                 "argentina": "AR", "chile": "CL", "colombia": "CO", "mexico": "MX", "uruguai": "UY", "uruguay": "UY",
                 "espanha": "ES", "spain": "ES", "reino unido": "GB", "united kingdom": "GB", "canada": "CA",
                 "alemanha": "DE", "germany": "DE", "franca": "FR", "france": "FR", "italia": "IT", "italy": "IT"}
USE_CACHE = True  # banco de sinonimos/termos por (area, nivel, pais); so e lido/gravado com o planejador openai (--sem-cache desliga)
CACHE_FILE = os.path.join(HERE, "cache_areas.json")
# termos curados por area/nivel (versionado; HANDOFF 6.6-7, curar_termos.py): vem antes do banco e do planejador (--sem-curados desliga)
USE_CURADOS = True
CURADOS_FILE = os.path.join(HERE, "termos_curados.json")
# URL de lista dos agregadores montada com o termo da area + lugar do perfil (HANDOFF 6.6-8, minerar_listas.py; --sem-listas desliga)
USE_LISTAS = True
LISTAS_FILE = os.path.join(HERE, "listas_agregadores.json")
# ranking de fontes por area (HANDOFF 6.6-10, ranquear_fontes.py; versionado): lista "evitar" (0 relevantes em >= 3 sondagens) e
# sementes por area (origem "ranking area"); cada entrada vence em 30 dias. --sem-ranking desliga os dois. As sementes ficam DESLIGADAS por
# padrao (A/B nao passou no criterio por perfil mesmo limitando a 10 vagas por semente); --com-prioridade-area liga.
RANKING_FILE = os.path.join(HERE, "ranking_fontes.json")
USE_RANKING = True
USE_PRIORIDADE_AREA = False
SEMENTE_JEV_MAX = 10  # so limita fontes de sementes quando a prioridade por area esta ativa
SEMENTE_FILTRO_TITULO = None  # experimento: None, "estrito" ou "genericos"
SEMENTE_TITULOS_GENERICOS = frozenset({"assistente", "auxiliar", "analista"})
# empregadores do plano de IA (antigo item 3, HANDOFF 6.6-11 A1, decisao 1A do Victor): DESLIGADOS por padrao em todas as areas. No v88
# deram 11 compativeis em 3.542 (0,31%) e, no A/B, 0 compativeis so do plano e +7,7% de tempo. --com-empresas-plano religa. O campo
# employers continua no schema e no prompt do planejador (mudar o prompt invalidaria o cache_areas.json); so nao vira candidato.
USE_EMPRESAS_PLANO = False
# cadastro de empresas fora da Gupy (HANDOFF 6.6-11, Fase B): empresas_ats.json (rastreio_empresas.py; fora do git) diz quantas vagas
# cada empresa Pandape/Greenhouse/Lever tem por area x UF; ate CADASTRO_N com evidencia na area e na UF do perfil entram como fonte
# (origem "cadastro", fora do teto de candidatos, como a fonte aprendida). Cada uma manda ao Jev no maximo CADASTRO_VAGAS_MAX vagas do
# local, com o filtro de titulo V2 estrito (o mesmo das sementes). DESLIGADO por padrao: --com-cadastro liga, --cadastro-n muda o N.
USE_CADASTRO = False
CADASTRO_FILE = os.path.join(HERE, "empresas_ats.json")
CADASTRO_N = 2
CADASTRO_VAGAS_MAX = 10
CADASTRO_VALIDADE_DIAS = 7  # cadastro mais velho que isto e ignorado
RANKING_SEMENTES_MAX = 2
RANKING_EVITAR = "ranking_evitar"
# o banco de sinonimos de (area, nivel, pais) cresce a cada execucao (o E2 gera de SYN_MIN ate as vagas restantes) ate SYN_ENOUGH; completo, o E2 deixa de gerar termos
SYN_ENOUGH, SYN_MIN = 10, 2   # teto do banco; minimo pedido ao E2 (o modelo pode gerar ate as vagas restantes do banco)
SYN_WAIT_S = 10.0  # a 2a classificacao do Jev (com sinonimos) espera ate isto pelos sinonimos do plano
SYN_FIT_MIN = 0.2  # so vagas com fit original entre isto e 0,7 ganham a 2a classificacao com sinonimos (menos que isso e outra area)
# v8.5: desligados pelos relatorios 2-15 (todos os perfis): a 2a classificacao com sinonimos fez ~600 chamadas e nenhuma vaga virou relevante;
# os palpites de slug Gupy custavam ~5 s de slot cada e renderam 2 relevantes em ~40 execucoes (o portal da Gupy ja cobre essas empresas)
SYN_FIT_2A = False
GUPY_SLUG_GUESS = False
BASE_KEYS = ("terms_en", "web_queries", "employers", "familias_adjacentes", "source_types")
# memoria de fontes: as fontes que ENTREGARAM vaga relevante para (area, pais) sao salvas e sondadas primeiro nas proximas execucoes
# (--sem-fontes ou --sem-cache desligam)
USE_FONTES = True
FONTES_FILE = os.path.join(HERE, "cache_fontes.json")
LEARNED_MAX, FONTES_MAX, FONTE_SEM_VAGA_MAX = 6, 30, 3  # fontes aprendidas sondadas por execucao; teto salvo por area; descarta apos N execucoes seguidas sem vaga
TRACE_MAX = 900  # teto de requisicoes registradas no rastro por nicho
SEARX_RETRY_S = (4.0, 8.0)  # esperas antes de repetir uma consulta do SearXNG que voltou com 0 resultados (motor suspenso apos falha)
# memoria negativa: fonte sondada que nao deu vaga relevante fica em ESPERA (nao e sondada de novo) por SECA_BASE_H horas, dobrando a cada seca seguida
# (ate SECA_MAX_DIAS). Vale so para o mesmo conjunto de filtros (area, nivel, modo, UF, pais): em outro conjunto a fonte volta a ser sondada.
# Rejeicao estrutural (robots, dominio inexistente, sem vaga legivel por maquina...) nao depende do filtro e vale para todos.
SECA_BASE_H, SECA_MAX_DIAS = 24, 30
SECA_FILTRO_MAX_H = 72  # espera por filtro (fonte sem vaga relevante HOJE) tem teto curto: vagas mudam todo dia; a estrutural vai ate SECA_MAX_DIAS
USE_ESPERAS = True  # --sem-esperas: nao le nem grava a memoria negativa (mantem as fontes aprendidas)
SECA_ESTRUTURAL = ("dominio_inexistente", "slug_gupy_inexistente", "slug_ats_inexistente", "robots")  # certas mesmo com a sondagem lenta
# "ats_sem_leitor" (HANDOFF 6.6-9): o site so aponta para um ATS sem leitor no prototipo (Solides por empresa, Kenoby...) = sem vaga legivel
SECA_ESTRUTURAL_RAPIDA = ("sem_vagas_legiveis_por_maquina", "captcha/403", "ats_sem_leitor")  # so contam se a sondagem terminou com folga (< 80% do prazo): lenta = inconclusiva
REPROBE_MOTIVOS = ("sem_vagas_legiveis_por_maquina", "timeout", "erro_conexao", "lista_montada_vazia")  # rejeicoes que uma URL melhor (resultado da busca) pode reverter
# v8.10: rejeicoes transitorias nao contam seca/espera nem descontam das fontes aprendidas. "fora_do_ar" = site em manutencao (titulo
# "Em Manutencao", HTTP 503, robots/lista redirecionados para uma home de manutencao; BNE e Trabalha Brasil na madrugada de 10-11/12).
# Fica fora do REPROBE_MOTIVOS: a manutencao nao volta em segundos e o host fica marcado no run (a re-sondagem cairia no mesmo atalho).
# "lista_montada_vazia" (HANDOFF 6.6-8): a URL montada redirecionou ou abriu sem vagas legiveis; e falha da URL, nao do site.
# "ats_formato_mudou" (HANDOFF 6.6-9): a resposta de um leitor (InHire, initialData da Solides, Lever) veio num formato inesperado; e alerta
# para o mantenedor (run["alertas_formato"]), nao defeito do site
MOTIVOS_TRANSITORIOS = ("timeout", "erro_conexao", "erro_interno", "fora_do_ar", "lista_montada_vazia", "ats_formato_mudou")
# fase 2: depois da 1a entrega, se faltam vagas relevantes COMPATIVEIS para a meta, pagina as fontes que ja entregaram (mais paginas da Gupy,
# mais paginas de vaga das fontes que estouraram o orcamento) e classifica so o que parece da area. Para por meta, tempo, custo ou falta de paginas.
FASE2 = True
META_COMPATIVEIS, FASE2_S, FASE2_USD = 10, 45.0, 0.01
FASE2_LOTES, FASE2_JOBS, FASE2_COLLECT_BUDGET, FASE2_PAR = 3, 60, 12.0, 4  # lotes por fonte; vagas extras no Jev; prazo de cada lote; lotes em paralelo
# flexibilizacao (depois das fases 1 e 2): cada vaga ganha o MENOR passo em que entra; o passo 0 e o filtro original. Um passo so relaxa uma
# variavel e mantem as demais do filtro original; a area so relaxa no ultimo. Corte de fit menor a cada passo.
FLEX = True
FLEX_PASSOS = ("filtro original", "modo de trabalho diferente", "senioridade acima", "outra localizacao", "area adjacente")
FLEX_CORTE = (0.70, 0.65, 0.60, 0.55, 0.50)
FLEX_JOBS, FLEX_USD, FLEX_S = 40, 0.004, 15.0  # vagas por consulta extra ao Jev; custo e tempo maximos da flexibilizacao
NIVEL_ACIMA = {"ESTAGIO": "JUNIOR", "TRAINEE": "JUNIOR", "JUNIOR": "PLENO", "PLENO": "SENIOR"}
# vaga que e cadastro de curriculo e nao oportunidade aberta (so o titulo conta; "Pagina de Carreiras" e nome de empresa no Gupy).
# Titulo normalizado (sem acento/pontuacao): marca so se o titulo COMECA com o cadastro ("banco de talentos - X", "cadastro de curriculo");
# "Analista de Banco de Talentos", "Talent Pool Manager", "Banco de Dados" e "Tecnico de Enfermagem - Cadastro Reserva" sao vagas reais.
TP_START = re.compile(r"^(bancos? (de )?(talentos?|curriculos?)|cadastros? (de )?(curriculos?|talentos?)|"
                      r"(cadastre|envie|deixe)( o| seu| sua)? (curriculo|cv))\b")
TP_WHOLE = re.compile(r"^(cadastros? (de )?reserva|(join )?(our |the )?talent (pool|community|network))$")
TP_SEP = re.compile(r"^(join )?(our |the )?talent (pool|community|network)\s*[-:|(]")
# prioridade dos resultados da busca web na fila de sondagem (E4)
ATS_HOSTS = ("gupy.io", "kenoby", "izirh", "solides", "recrutei", "pandape", "greenhouse", "lever.co", "ashbyhq", "workable",
             "smartrecruiters", "recruitee", "breezy.hr", "bamboohr", "jobvite", "inhire", "abler.", "vagas.solides", "talentos.")
CAREER_HOST = ("careers.", "carreiras.", "carreira.", "jobs.", "vagas.", "trabalheconosco.", "trabalhe-conosco.", "oportunidades.", "talent")
LOW_VALUE = re.compile(r"(^|\.)(usp|unicamp|unesp|unb|uerj)\.br$|(^|\.)uf[a-z]{1,5}\.(edu\.)?br$|\.edu\.br$|\.gov\.br$|univers|faculdade|"
                       r"blog|wiki|kickresume|querobolsa|grancursos|anhembi|escola", re.I)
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
    # "concurso" (substring do host) cobre jcconcursos, pciconcursos, qconcursos, concursosnobrasil, etc.
    ("site de concursos publicos (vagas de concurso, fora do escopo)",
     ["concurso", "folhadirigida.com.br"]),
]
ATS_SUPPORTED = ("greenhouse", "lever", "ashby", "gupy", "workday", "pandape", "inhire")
ATS_PATTERNS = [
    ("greenhouse", r"(?:boards-api\.greenhouse\.io/v1/boards/|(?:job-)?boards(?:\.eu)?\.greenhouse\.io/(?:embed/job_board(?:/js)?\?for=)?)([a-z0-9_-]+)"),
    ("lever", r"(?:jobs(?:\.eu)?\.lever\.co/|api\.lever\.co/v0/postings/)([a-z0-9_-]+)"),
    ("ashby", r"(?:jobs\.ashbyhq\.com/|api\.ashbyhq\.com/posting-api/job-board/)([a-z0-9_.%-]+)"),
    ("gupy", r"\b([a-z0-9-]+)\.gupy\.io"),
    ("workable", r"(?:apply\.workable\.com/|\b)([a-z0-9_-]+)(?:\.workable\.com)?(?=/|\b)"),
    ("pandape", r"\b([a-z0-9-]+)\.pandape\.(?:infojobs\.)?com\.br"),  # {slug}.pandape.com.br = 301 para {slug}.pandape.infojobs.com.br
    ("solides", r"\b([a-z0-9-]+)\.(?:vagas\.solides\.com\.br|solides\.jobs)"),
    ("kenoby", r"\b([a-z0-9-]+)\.kenoby\.com"),
    ("inhire", r"\b([a-z0-9-]+)\.inhire\.app"),
    ("recruitee", r"\b([a-z0-9-]+)\.recruitee\.com"),
    ("smartrecruiters", r"(?:careers|jobs)\.smartrecruiters\.com/([a-z0-9_-]+)"),
    ("workday", r"\b([a-z0-9-]+)\.(wd\d+)\.myworkdayjobs\.com(?:/(?:[a-z]{2}-[a-z]{2}/)?(?![a-z]{2}-[a-z]{2}\b)([a-z0-9_-]+))?"),
]
# workable usa dois formatos; padrao propriio abaixo para evitar falso positivo do generico acima
ATS_PATTERNS[4] = ("workable", r"(?:apply\.workable\.com/([a-z0-9_-]+)|\b([a-z0-9-]+)\.workable\.com)")
SLUG_STOP = {"www", "portal", "api", "static", "assets", "attachments", "embed", "widget", "cdn", "app", "jobs", "careers",
             "js", "img", "images", "boards", "job-boards", "apply", "v1", "help", "support", "company", "login", "career",
             "solides", "files",  # solides.vagas.solides.com.br = link institucional do portal; files.inhire.app = anexos
             "blog", "ajuda", "suporte", "www2", "site"}  # subdominios institucionais (blog.pandape.com.br), HANDOFF 6.6-11
ATS_COMPILED = [(n, re.compile(p, re.I)) for n, p in ATS_PATTERNS]
JOB_PATH = re.compile(r"/(vaga|vagas|job|jobs|career|careers|carreira|carreiras|oportunidade|oportunidades|position|positions|opening|openings|trabalhe)", re.I)
CAREER_HINT = re.compile(r"carreira|trabalhe|vagas|careers|jobs", re.I)
GUESS_PATHS = ["/carreiras", "/trabalhe-conosco", "/vagas"]
MULTITENANT = ("lever.co", "greenhouse.io", "ashbyhq.com", "workable.com", "smartrecruiters.com", "recruitee.com")
GUPY_SUB = re.compile(r"^https://(?!portal\.)[a-z0-9-]+\.gupy\.io$")
ATS_HOSTS_LEITOR = MULTITENANT + ("gupy.io", "pandape.infojobs.com.br", "pandape.com.br", "myworkdayjobs.com", "inhire.app")
ATS_ENTRADA = {"inhire": "https://{}.inhire.app/", "lever": "https://jobs.lever.co/{}", "greenhouse": "https://boards.greenhouse.io/{}",
               "ashby": "https://jobs.ashbyhq.com/{}", "gupy": "https://{}.gupy.io/", "pandape": "https://{}.pandape.infojobs.com.br/"}

def ats_entrada(ats):
    """URL de entrada de uma fonte ATS_API (ats = (nome, slug)): a fonte aprendida volta direto ao leitor no run seguinte, sem
    passar pela home (SPA do InHire = sem vagas legiveis; JSON da CI&T = timeout). Workday (slug composto) fica sem."""
    return ATS_ENTRADA[ats[0]].format(ats[1]) if ats and ats[0] in ATS_ENTRADA and ats[1] else None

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
class ForaDoAr(Exception): pass

class FormatoMudou(Exception):
    """A resposta de um leitor de ATS/portal veio num formato inesperado (status, JSON, chave ou campos): o endereco ou o formato mudou."""
    def __init__(self, ats, url, porque, status=None, chaves=None):
        super().__init__(f"{ats}: {porque}")
        self.info = {"ats": ats, "url": url[:300], "status": status, "porque": porque[:200],
                     "chaves": [str(k)[:40] for k in list(chaves or [])[:15]]}

# ---------------------------------------------------------------- utilidades
def norm(s):
    s = unicodedata.normalize("NFKD", s or "")
    return "".join(ch for ch in s if not unicodedata.combining(ch)).lower().strip()

UF_NAMES = {uf: [norm(n), uf.lower()] for uf, n in UF_STATE.items()}  # [nome, sigla] normalizados (antes so havia GO)

def clean(s):
    return re.sub(r"\s+", " ", htmllib.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()

def short(s, n):
    s = s or ""
    return s if len(s) <= n else s[: n - 1] + "…"

def tokens(s):
    return {t for t in re.findall(r"[a-z0-9]{4,}", norm(s))}

AREA_STEM = 5  # radical: "enfermeiro" e "enfermagem" casam ("enfer"); no lote v8.6 o radical cobriu 782/788 compativeis contra 721 da palavra exata

def area_stems(toks):
    """Radicais das palavras da area (sem palavras genericas de cargo, nivel ou enchimento)."""
    return {t[:AREA_STEM] for t in set(toks) - GENERIC_TERM - STOP_TERM - SLUG_NAME_STOP - LEVEL_WORDS}

def area_hit(title, stems):
    return bool({t[:AREA_STEM] for t in tokens(title)} & stems)

RL_LOCK, RL_NEXT = threading.Lock(), {}

def rate_wait(host, deadline, gap=1.0):
    if host.split(":")[0] in ("localhost", "127.0.0.1"): return  # servidor proprio (SearXNG), sem limite de cortesia
    with RL_LOCK:
        t = now()
        start = max(t, RL_NEXT.get(host, 0.0))
        if deadline is not None and start > deadline:
            raise DeadlineExceeded("espera de rate limit estourou o prazo")
        RL_NEXT[host] = start + gap
    if start > t:
        time.sleep(start - t)

class Resp:
    def __init__(self, status, url, text, headers):
        self.status, self.url, self.text, self.headers = status, url, text, headers
        self.tr = None  # entrada do rastro desta requisicao (o chamador a enriquece com o que achou na pagina)
        self.cortada = False  # corpo cortado pelo prazo ou pelo teto de bytes (incompleto)

class Counter:
    def __init__(self, cap): self.n, self.cap, self.lock = 0, cap, threading.Lock()
    def hit(self):
        with self.lock:
            if self.n >= self.cap: raise BudgetExhausted()
            self.n += 1

class PrioPool:
    """Pool de threads com fila de prioridade (menor primeiro; FIFO entre iguais). Na sondagem, resultado da busca e fonte aprendida passam
    a frente de palpites (dominios do plano de IA e slugs Gupy chutados), que antes ocupavam os slots enquanto as fontes reais esperavam."""
    def __init__(self, n):
        self.heap, self.cv, self.seq, self.stop = [], threading.Condition(), itertools.count(), False
        for _ in range(n): threading.Thread(target=self._work, daemon=True).start()
    def submit(self, prio, fn, *a):
        f = Future()
        with self.cv:
            heapq.heappush(self.heap, (prio, next(self.seq), f, fn, a)); self.cv.notify()
        return f
    def _work(self):
        while True:
            with self.cv:
                while not self.heap and not self.stop: self.cv.wait()
                if not self.heap: return
                _, _, f, fn, a = heapq.heappop(self.heap)
            if not f.set_running_or_notify_cancel(): continue
            try: f.set_result(fn(*a))
            except BaseException as e: f.set_exception(e)
    def shutdown(self):
        with self.cv:
            self.stop = True; self.cv.notify_all()

FORA_DO_TETO = ("fonte aprendida", "lista montada", "ranking area", "cadastro")  # origens sondadas fora do teto de candidatos (MAX_CANDIDATES) em todas as chamadas do E4

def probe_prio(c):
    """0 = lista montada, fonte aprendida, semente do ranking ou resultado da busca web; 1 = dominio do plano de IA; 2 = slug Gupy chutado."""
    if {"lista montada", "fonte aprendida", "ranking area", "cadastro", "busca web"} & set(c["origem"]): return 0
    return 2 if c.get("guess_gupy") else 1

DNS_PAT = re.compile(r"getaddrinfo|Name or service not known|NameResolutionError|No address associated|nodename nor servname", re.I)
CHALLENGE = re.compile(r"just a moment|attention required|captcha|cf-chl|access denied|unusual traffic", re.I)
# pagina de "fora do ar" (sobre o texto normalizado: minusculo e sem acento). Frase forte em qualquer ponto do titulo; "em manutencao" como
# trecho inteiro do titulo (entre " | ", " - ", ":"); "manutencao"/"fora do ar" so como o titulo inteiro. Nao casam: "Manutencao Predial" e
# "Tecnico em Manutencao" (areas de vaga) nem "Manutencao - Dicio" (dicionario), vistos no lote v8.8. "site/sistema/portal/pagina em manutencao"
# e "... indisponivel" so no inicio do titulo ou de um trecho ("Tecnico de Sistema em Manutencao" e cargo)
FORA_FRASE = re.compile(r"\b(estamos|esta|estara|encontra-se|encontra se) (em|sob) manutencao|em manutencao programada|under maintenance"
                        r"|maintenance mode|down for maintenance|temporariamente (fora do ar|indisponivel)|service (temporarily )?unavailable"
                        r"|(^|[|:·\-–—] ?)(o |a |nosso |nossa )?(site|sistema|portal|pagina|servico) ((em|sob) manutencao|indisponivel)"
                        r"|em breve voltaremos|voltaremos em breve|we'?ll be back|we will be back")
FORA_TRECHO = re.compile(r"em manutencao( programada)?")
FORA_TITULO = re.compile(r"(site |sistema |portal )?(em )?(manutencao( programada)?|maintenance|fora do ar)")

def titulo_fora_do_ar(t):
    t = norm(t).strip(" .!…")
    if not t: return False
    if FORA_FRASE.search(t) or FORA_TITULO.fullmatch(t): return True
    return any(FORA_TRECHO.fullmatch(p.strip(" .!…")) for p in re.split(r"\s+[|\-–—:·]\s+|\s*\|\s*", t))

def html_fora_do_ar(text):
    """A pagina HTML e um aviso de manutencao (pelo <title> ou, sem titulo, pelo 1o <h1>)."""
    head = (text or "")[:200_000]
    m = re.search(r"<title[^>]*>(.*?)</title>", head, re.I | re.S) or re.search(r"<h1[^>]*>(.*?)</h1>", head, re.I | re.S)
    return bool(m and titulo_fora_do_ar(clean(m.group(1))))

def pagina_fora_do_ar(status, text):
    """HTTP 503 (sem desafio anti-robo) ou pagina de manutencao. Usado na sondagem e na sentinela do teste em massa."""
    return (status == 503 and not CHALLENGE.search((text or "")[:4000])) or html_fora_do_ar(text)

def marcar_fora(ctx, url, porque):
    """Marca o host como fora do ar neste run (as proximas sondagens dele nem fazem requisicao) e devolve a excecao a lancar."""
    h = urlparse(url).netloc.lower().split(":")[0].removeprefix("www.")
    with ctx.lock: ctx.fora.setdefault(h, porque)
    return ForaDoAr(f"{h} fora do ar: {porque}")


class Ctx:
    """Estado de uma execucao de nicho: relogio t0, eventos, contadores, cache de robots."""
    def __init__(self):
        self.t0 = now()
        self.events, self.lock = [], threading.Lock()
        self.reqs, self.robots, self.robots_locks = {}, {}, {}
        self.ddg_blocked = False
        self.gupy_queries = {}  # consultas ja feitas ao portal da Gupy: total da API e proxima pagina (a fase 2 continua de onde parou)
        self.gupy_lidas = []  # (nacional, estagio, palavras) das consultas da Gupy lidas por inteiro: termos que contem essas palavras sao podados
        self.espera = {}  # fontes em espera (memoria negativa) para este conjunto de filtros: o E4 nao as sonda
        self.evitar = {}  # ranking_fontes.json: fontes com 0 relevantes em >= 3 sondagens (entradas validas); o E4 as ignora (ranking_evitar)
        self.trace = []  # rastro: uma entrada por requisicao HTTP (onde foi, como respondeu e o que se achou na pagina)
        self.entradas = {}  # fontes aprendidas: chave -> URL de entrada que deu vagas da ultima vez
        self.prof = None  # perfil do nicho (a coleta usa o local para escolher quais vagas de uma pagina grande seguem para o Jev)
        self.fora = {}  # hosts (sem www) em manutencao neste run -> evidencia; a sondagem nao gasta mais requisicoes com eles
        self.alertas_formato = []  # ats_formato_mudou: {ats, url, status, chaves, porque, fonte} (run["alertas_formato"]; alerta no relatorio)
        self.parados = {}  # host de API -> motivo: no 1o 403/429 o host para neste run (InHire)
        self.cortadas = set()  # URLs cujo corpo o http() cortou (prazo/tamanho): formato "quebrado" nelas e prazo, nao alerta

    def alerta_formato(self, e, fonte=""):
        """Registra a mudanca de formato de um leitor (FormatoMudou) uma vez por fonte. Devolve False (sem alerta) se a pagina foi
        cortada pelo prazo: o chamador trata como timeout."""
        if e.info.get("url") in self.cortadas: return False
        a = dict(e.info, fonte=fonte)
        with self.lock:
            if not any(x["fonte"] == fonte and x["ats"] == a["ats"] for x in self.alertas_formato): self.alertas_formato.append(a)
        print(f"   ALERTA ats_formato_mudou: {a['ats']} em {fonte or a['url']} ({a['porque']})", flush=True)
        return True

    def tr(self, stage, url, status, t_req, nbytes=0, erro=None, para=None):
        p = urlparse(url)
        e = {"t": self.rel(t_req), "ms": round((now() - t_req) * 1000), "etapa": stage, "fonte": p.netloc.lower().removeprefix("www."),
             "url": url[:300], "status": status, "bytes": nbytes}
        if erro: e["erro"] = erro
        if para: e["para"] = para[:200]
        with self.lock:
            if len(self.trace) < TRACE_MAX: self.trace.append(e)
        return e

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

    def lat_med(self):
        """Mediana (ms) das requisicoes a sites ja respondidas nesta execucao (sem o SearXNG local), ou None com poucas amostras."""
        with self.lock:
            ms = [e["ms"] for e in self.trace if e["status"] is not None and e["etapa"] in ("E3a", "E5", "E6") and "localhost" not in e["fonte"]]
        return statistics.median(ms) if len(ms) >= PROBE_LAT_MIN_N else None

    def robots_info(self, key, deadline, stage, _chain=()):
        if key.startswith("http://") and key not in self.robots:
            sec = self.robots.get("https://" + key[7:])  # link http:// de um host ja lido por https: mesmas regras
            if isinstance(sec, dict): return sec
        if GUPY_SUB.match(key) and key not in self.robots:
            # os subdominios slug.gupy.io tem as mesmas regras (so a linha Sitemap muda): baixa um e reaproveita as regras nos outros
            with self.lock:
                glk = self.robots_locks.setdefault("*.gupy.io", threading.Lock())
            with glk:
                sh = self.robots.get("*.gupy.io")
                if sh is None:
                    info = self._robots_cached(key, deadline, stage, _chain)
                    if info.get("rp") is not None: self.robots["*.gupy.io"] = info
                    return info
                with self.lock:
                    self.robots.setdefault(key, {"rp": sh["rp"], "sitemaps": [key + "/sitemap.xml"], "final": None, "compartilhado": True})
        return self._robots_cached(key, deadline, stage, _chain)

    def _robots_cached(self, key, deadline, stage, _chain=()):
        with self.lock:
            lk = self.robots_locks.setdefault(key, threading.Lock())
        with lk:
            if key not in self.robots:
                try:
                    self.robots[key] = self._load_robots(key, deadline, stage, _chain + (key,))
                    fk = self.robots[key].get("final") if isinstance(self.robots[key], dict) else None
                    if fk and fk != key: self.robots.setdefault(fk, self.robots[key])  # apex -> www: o robots.txt que veio do redirect vale para os dois hosts
                except Exception as e:
                    self.robots[key] = e
            info = self.robots[key]
        if isinstance(info, tuple):  # alias (o robots.txt redireciona para outro host): resolvido fora da trava, pelo cache do destino
            info = self.robots_info(info[1], deadline, stage, _chain + (key,))
            with self.lock: self.robots[key] = info
        if isinstance(info, Exception):
            raise info
        return info

    def _load_robots(self, key, deadline, stage, _chain=()):
        r = http(self, key + "/robots.txt", stage=stage, deadline=deadline, robots=False, follow=False)
        if 300 <= r.status < 400:
            loc = urljoin(r.url, r.headers.get("Location", ""))
            pl = urlparse(loc)
            other = f"{pl.scheme}://{pl.netloc}"
            if pl.path == "/robots.txt" and other not in _chain and len(_chain) < 4:
                return ("alias", other)  # apex -> www (ou http -> https): nao baixa de novo se outra sondagem ja baixou
            r = http(self, loc, stage=stage, deadline=deadline, robots=False)
        if r.status in (401, 403, 429):
            raise Blocked(f"robots.txt HTTP {r.status}")
        if pagina_fora_do_ar(r.status, r.text):
            raise marcar_fora(self, r.url or key, f"robots.txt HTTP {r.status}" + (" (pagina de manutencao)" if r.status != 503 else ""))
        if r.status >= 500:
            raise RobotsUnavailable(f"robots.txt HTTP {r.status}")
        pf = urlparse(r.url or "")
        final = f"{pf.scheme}://{pf.netloc}" if pf.path == "/robots.txt" else None
        if r.status != 200 or r.text.lstrip()[:1] == "<":
            return {"rp": None, "sitemaps": [], "final": final}
        rp = robotparser.RobotFileParser()
        rp.parse(r.text.splitlines())
        return {"rp": rp, "sitemaps": list(rp.site_maps() or []), "final": final}

    def robots_ok(self, url, deadline, stage):
        p = urlparse(url)
        info = self.robots_info(p.scheme + "://" + p.netloc, deadline, stage)
        return info["rp"] is None or info["rp"].can_fetch(UA_TOKEN, url)


def _baixar_vivo(method, url, data, hdrs, to, max_bytes, deadline, _marca=None):
    r = requests.request(method, url, data=data, headers=hdrs, timeout=to, allow_redirects=False, stream=True)
    if _marca is not None: _marca.append(now())  # cabecalhos recebidos (o cassete grava essa demora a parte)
    chunks, size, cut = [], 0, False
    for ch in r.iter_content(65536):
        chunks.append(ch); size += len(ch)
        if size > max_bytes or (deadline is not None and now() > deadline + 1): cut = True; break
    r.close()
    return r.status_code, r.headers, b"".join(chunks), cut, r.encoding

def _baixar(method, url, data, hdrs, to, max_bytes, deadline, extra_headers=None):
    """Uma requisicao sem seguir redirect: (status, headers, corpo, cortado, encoding) ou as excecoes do requests.
    Com CASSETE (teste A/B, HANDOFF 6.6-12) a resposta vem da fita ou e gravada nela; sem ele, rede ao vivo."""
    if CASSETE is not None:
        return CASSETE.baixar(_baixar_vivo, method, url, data, hdrs, to, max_bytes, deadline, extra_headers, now)
    return _baixar_vivo(method, url, data, hdrs, to, max_bytes, deadline)


def http(ctx, url, *, stage, deadline=None, robots=True, method="GET", data=None, headers=None, counter=None,
         pre_send=None, max_hops=4, timeout=8, ua=UA, max_bytes=1_500_000, follow=True):
    hdrs = {"User-Agent": ua, "Accept": "text/html,application/xhtml+xml,application/xml,application/json;q=0.9,*/*;q=0.5",
            "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.5"}
    hdrs.update(headers or {})
    for _ in range(max_hops + 1):
        host = urlparse(url).netloc.lower()
        if stage == "E5" and ctx.fora and host.split(":")[0].removeprefix("www.") in ctx.fora:
            raise ForaDoAr(f"{host} fora do ar neste run (sem nova requisicao)")
        if robots and not ctx.robots_ok(url, deadline, stage):
            raise RobotsDisallow(url)
        if counter: counter.hit()
        if pre_send and not pre_send():
            raise Skipped()
        rate_wait(host, deadline, PROBE_HOST_GAP if stage == "E5" else 1.0)
        if pre_send and not pre_send():
            raise Skipped()
        rem = None if deadline is None else deadline - now()
        if rem is not None and rem <= 0.2:
            raise DeadlineExceeded("prazo")
        to = timeout if rem is None else min(timeout, rem)
        ctx.count(stage)
        t_req = now()
        try:
            status, rh, body, cut, enc = _baixar(method, url, data, hdrs, to, max_bytes, deadline, headers)
        except requests.exceptions.Timeout:
            ctx.tr(stage, url, None, t_req, erro="timeout")
            raise DeadlineExceeded("timeout")
        except requests.exceptions.ConnectionError as e:
            s = str(e)
            dns = bool(DNS_PAT.search(s))
            ctx.tr(stage, url, None, t_req, erro="dominio nao resolve" if dns else "erro de conexao")
            raise (DnsError(s[:150]) if dns else ConnError(s[:150]))
        except requests.exceptions.RequestException as e:
            ctx.tr(stage, url, None, t_req, erro=type(e).__name__)
            raise ConnError(repr(e)[:150])
        tr = ctx.tr(stage, url, status, t_req, len(body),
                    para=urljoin(url, rh["Location"]) if 300 <= status < 400 and rh.get("Location") else None)
        if 300 <= status < 400 and rh.get("Location"):
            if not follow:
                resp = Resp(status, url, "", rh)
                resp.tr = tr
                return resp
            url, method, data = urljoin(url, rh["Location"]), "GET", None
            continue
        try:
            text = body.decode("utf-8")
        except UnicodeDecodeError:
            text = body.decode(enc or "latin-1", errors="replace")
        if status in (401, 403, 429) or (status == 503 and CHALLENGE.search(text[:4000])):
            tr["erro"] = "bloqueio (nao contornado)"
            raise Blocked(f"HTTP {status}")
        resp = Resp(status, url, text, rh)
        resp.tr = tr
        if cut:
            resp.cortada = True
            if hasattr(ctx, "cortadas"): ctx.cortadas.add(url)
        return resp
    raise ConnError("redirecionamentos demais")

def tnote(r, como, n=None, amostra=()):
    """Anota no rastro da requisicao por que foi feita e quantas vagas ela trouxe."""
    if r is not None and r.tr is not None:
        r.tr["como"] = como
        if n is not None: r.tr["achou"] = {"vagas": n, "amostra": [short(a, 70) for a in list(amostra)[:4] if a]}

# ---------------------------------------------------------------- extracao
WORKDAY_NOT_SITE = {"wday", "job", "jobs", "login", "assets", "apply", "details", "userhome", "robots.txt", "sitemap.xml"}

def detect_ats(text):
    found = []
    for name, rx in ATS_COMPILED:
        for m in rx.finditer(text or ""):
            if name == "workday":
                # slug composto tenant/wdN/site, o que a API publica cxs precisa (o site e opcional na URL)
                refs = []
                for m2 in rx.finditer(text or ""):
                    tenant, wd, site = m2.groups()
                    if tenant.lower() in SLUG_STOP: continue
                    site = "" if (site or "").lower() in WORKDAY_NOT_SITE else (site or "")
                    refs.append(f"{tenant.lower()}/{wd.lower()}/{site}")
                if refs: found.append((name, next((r for r in refs if not r.endswith("/")), refs[0])))
                break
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

# ---- listas de vagas sem JSON-LD (v8.7): uma requisicao na pagina de lista rende ~15-20 vagas, em vez de 1 por pagina de vaga.
# Leitura autorizada pelo robots.txt e pelos termos de uso (verificados pelo Victor em 10/12/2026): bne, trabalhabrasil, melhoresempregos.
def _posting(title, company, city, region, url, desc="", remote=None):
    o = {"@type": "JobPosting", "title": title, "hiringOrganization": {"name": company or ""}, "url": url, "description": desc or ""}
    if city or region: o["jobLocation"] = {"address": {"addressLocality": city, "addressRegion": region, "addressCountry": "BR"}}
    if remote: o["jobLocationType"] = "TELECOMMUTE"
    return o

def _md_item(el):
    """Propriedades de um item de microdados (schema.org) sem invadir itens aninhados."""
    out = {}
    for p in el.find_all(attrs={"itemprop": True}):
        if p.find_parent(attrs={"itemscope": True}) is not el: continue
        name = p["itemprop"].split()[0]
        val = _md_item(p) if p.has_attr("itemscope") else (p.get("content") or p.get("datetime") or clean(p.get_text(" ")))
        out.setdefault(name, val)
    return out

def microdata_jobs(soup, page_url):
    """JobPosting em microdados (itemtype schema.org/JobPosting), ex.: melhoresempregos.com. A URL vem de itemprop=url ou do 1o link do item."""
    out = []
    for el in soup.find_all(attrs={"itemtype": re.compile(r"schema\.org/JobPosting", re.I)}):
        o = _md_item(el)
        if not o.get("title"): continue
        a = el.find("a", href=True)
        o["url"] = urljoin(page_url, o["url"] if isinstance(o.get("url"), str) and o["url"] else (a["href"] if a else page_url))
        o["@type"] = "JobPosting"
        org = o.get("hiringOrganization")
        if isinstance(org, dict) and isinstance(org.get("name"), str):
            org["name"] = re.sub(r"\(\s*cadastre-se\s*\)", "", org["name"], flags=re.I).strip()
        out.append(o)
    return out

def bne_jobs(soup, page_url):
    """bne.com.br: a lista vem num <input hidden id=jobInfoLocal> com JSON (cargo, cidade, UF, empresa, descricao, URL)."""
    out = []
    for inp in soup.find_all("input", value=re.compile(r"^\s*\[\s*\{")):
        try: data = json.loads(inp["value"])
        except Exception: continue
        for d in data if isinstance(data, list) else []:
            if not isinstance(d, dict) or not (d.get("Function") or d.get("Titulo")): continue
            title = d.get("Titulo") or (d.get("Function") or {}).get("Name") or ""
            title = title[:1].upper() + title[1:]
            company = "Empresa confidencial" if str(d.get("Confidential")).lower() == "true" else d.get("CompanyName")
            desc = " ".join(str(d.get(k)) for k in ("GeneralDescription", "Attributions", "Requirements") if d.get(k))
            url = d.get("Url") or (urljoin(page_url, d["PathUrlJob"]) if d.get("PathUrlJob") else page_url)
            out.append(_posting(title, company, (d.get("City") or {}).get("Name"), d.get("StateAbbreviation"), url, desc,
                                remote=str(d.get("Home_Office")).lower() == "true"))
    return out

def trabalhabrasil_jobs(soup, page_url):
    """trabalhabrasil.com.br: cartoes a.job-link (titulo, empresa, 'Cidade/UF', modalidade); sem descricao na lista."""
    out = []
    for a in soup.select("a.job-link[href]"):
        g = lambda c: clean(a.find(class_=c).get_text(" ")) if a.find(class_=c) else ""
        card = a.find_parent("article") or a
        h = lambda c: clean(card.find(class_=c).get_text(" ")) if card.find(class_=c) else ""
        title = re.sub(r"^vaga de\s+", "", g("job-title"), flags=re.I)
        if not title: continue
        city, _, uf = g("job-location").partition("/")
        wp = h("workplace")
        out.append(_posting(title, g("job-company"), city.strip() or None, uf.strip() or None, urljoin(page_url, a["href"]),
                            "; ".join(x for x in (wp, h("employment-type")) if x), remote=bool(re.search(r"remot|home", norm(wp)))))
    return out

SOLIDES_PORTAL = "vagas.solides.com.br"
SOLIDES_PUSH = re.compile(r"self\.__next_f\.push\(\[1,(\"(?:[^\"\\]|\\.)*\")\]\)")

def solides_data(soup):
    """initialData do portal da Solides: o Next.js embute os dados em self.__next_f.push([1,"..."]) (texto escapado, em partes).
    Devolve o dict {count, totalPages, currentPage, data: [...]} ou None se nao achar."""
    flight = []
    for s in soup.find_all("script"):
        for m in SOLIDES_PUSH.finditer(s.string or s.get_text() or ""):
            try: flight.append(json.loads(m.group(1)))
            except Exception: pass
    flight = "".join(flight)
    i = flight.find('"initialData":')
    if i < 0: return None
    try: o, _ = json.JSONDecoder().raw_decode(flight, i + len('"initialData":'))
    except Exception: return None
    return o if isinstance(o, dict) else None

def solides_jobs(soup, page_url):
    """vagas.solides.com.br/vagas/{termo|todas}/{cidade-uf|UF|remoto}: 14 vagas por pagina no initialData (HANDOFF 6.6-9).
    Pagina de lista 200 sem initialData legivel (ou com vagas sem titulo) = FormatoMudou. Pagina por empresa ({slug}.vagas...) nao e lida."""
    p = urlparse(page_url)
    if p.netloc.lower().removeprefix("www.") != SOLIDES_PORTAL or not p.path.startswith("/vagas/"): return []
    o = solides_data(soup)
    if o is None or not isinstance(o.get("data"), list):
        raise FormatoMudou("solides", page_url, "pagina de lista sem initialData.data legivel", 200, list(o) if o else [])
    out = []
    for v in o["data"]:
        if not isinstance(v, dict) or not v.get("title") or not v.get("id"): continue
        slug = v.get("slug")
        url = f"https://{slug}.vagas.solides.com.br/vaga/{v['id']}" if slug else f"https://{SOLIDES_PORTAL}/vaga/{v['id']}"
        tipo = str(v.get("jobType") or "").lower()
        sen = ", ".join(s.get("name") for s in v.get("seniority") or [] if isinstance(s, dict) and s.get("name"))
        desc = v.get("description") if isinstance(v.get("description"), str) and not v["description"].startswith("$") else ""
        desc = clean(BeautifulSoup(desc, "lxml").get_text(" ")) if desc else ""
        out.append(_posting(v["title"], v.get("companyName") or "Empresa confidencial", (v.get("city") or {}).get("name"),
                            (v.get("state") or {}).get("code"), url, "; ".join(x for x in (tipo, sen, desc) if x),
                            remote=tipo == "remoto" or (not tipo and v.get("homeOffice") is True)))
    if o["data"] and not out:
        raise FormatoMudou("solides", page_url, f"{len(o['data'])} itens no initialData sem title/id", 200, list(o["data"][0]) if isinstance(o["data"][0], dict) else [])
    return out

def solides_paginas(soup, page_url, ate=10):
    """URLs das paginas seguintes da lista do portal Solides (?page=2..totalPages, ate `ate`): entram no fim de job_links."""
    p = urlparse(page_url)
    if p.netloc.lower().removeprefix("www.") != SOLIDES_PORTAL or not p.path.startswith("/vagas/"): return []
    o = solides_data(soup) or {}
    try: tot = int(o.get("totalPages") or 1)
    except (TypeError, ValueError): tot = 1
    base = page_url.split("?")[0]
    return [f"{base}?page={n}" for n in range(2, min(tot, ate) + 1)]

LIST_EXTRACTORS = {"bne.com.br": bne_jobs, "trabalhabrasil.com.br": trabalhabrasil_jobs, SOLIDES_PORTAL: solides_jobs}

def list_jobs(soup, page_url):
    """Vagas de uma pagina de lista sem JSON-LD: extrator do site (se houver) e microdados schema.org.
    FormatoMudou do extrator (formato do site mudou) sobe: quem chamou registra o alerta."""
    host = urlparse(page_url).netloc.lower().removeprefix("www.")
    for h, fn in LIST_EXTRACTORS.items():
        if host == h or host.endswith("." + h):
            try:
                out = fn(soup, page_url)
                if out: return out
            except FormatoMudou:
                raise
            except Exception:
                pass
    try: return microdata_jobs(soup, page_url)
    except Exception: return []

def page_jobs(soup, page_url):
    """JobPosting da pagina: JSON-LD; sem ele, a lista legivel do site (extrator proprio ou microdados)."""
    return jobpostings(soup) or list_jobs(soup, page_url)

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
    return {"ld": page_jobs(soup, url), "ats": detect_ats(text), "feeds": feeds, "links": links, "soup": soup}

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
    hit = uf_hit(uf, norm(job.get("location") or ""), norm(job.get("title") or "")) or (
        profile.get("cidade") and norm(profile["cidade"]) in loc)
    return bool(hit), city_match

# corte pre-Jev dos ATS por empresa (collect, FILTRO_LOCAL_ATS): local sem cidade/UF = desconhecido, a vaga fica e o Jev decide
# (HANDOFF 6.6-11, rodada 2). So o corte usa isto; o local_ok (contagem de compativeis) continua no local_check.
_LOCAL_SO_PAIS = re.compile(r"^(?:(?:remote|remoto|home ?office|hibrido|hybrid)\s*[-,/|:]?\s*)?(?:todo\s+(?:o\s+)?)?(?:brasil|brazil)"
                            r"(?:\s*[-,/|:(]?\s*(?:remote|remoto|home ?office|hibrido|hybrid)\)?)?$")
_LOCAL_N_LOCAIS = re.compile(r"^\d+\s+(?:locais|locations|localidades)$")
_LOCAL_SO_PCD = re.compile(r"^(?:vaga\s+(?:exclusiva\s+)?(?:para\s+)?)?(?:pessoas?\s+com\s+deficiencia|pcd)(?:\s*\(?pcd\)?)?$")

def local_desconhecido(job):
    """Local que nao diz a cidade/UF: so pais ("Brasil", "Todo Brasil", "Remote - Brazil"), "2 Locais" (Workday) ou so
    "Pessoa com deficiência" (card PCD da Pandape sem cidade). Vaga com UF estruturada (job["uf"]) nunca e desconhecida."""
    if job.get("uf"): return False
    loc = re.sub(r"\s+", " ", norm(job.get("location") or "")).strip(" -,/|")
    return bool(loc) and bool(_LOCAL_SO_PAIS.match(loc) or _LOCAL_N_LOCAIS.match(loc) or _LOCAL_SO_PCD.match(loc))
def uf_hit(uf, loc, title):
    """O estado aparece na localidade (nome ou sigla) ou no titulo (nome, ou sigla depois de '-', '/', '(' ou ',').
    'Mato Grosso' nao casa com 'Mato Grosso do Sul'; 'Pará' no titulo e ignorado (confunde com a preposicao 'para')."""
    name, code = UF_NAMES.get(uf, [norm(uf), norm(uf)])
    pat = rf"(?<![a-z]){re.escape(name)}(?![a-z])" + (r"(?!\s+do\s+sul)" if uf == "MT" else "")
    if re.search(pat, loc) or (uf != "PA" and re.search(pat, title)): return True
    return bool(re.search(rf"(?<![a-z]){code}(?![a-z])", loc) or re.search(rf"[-/(,|]\s*{code}(?![a-z])", title))

# ---------------------------------------------------------------- plano: termos, pais, cache, banco de talentos
def tem_sinal_br(loc):
    """A localidade traz algum sinal de Brasil: nome do pais, estado (nome ou sigla no fim) ou cidade grande/polo."""
    n = norm(loc)
    if not n: return False
    if re.search(r"brasil|brazil", n): return True
    if any(re.search(rf"(?<![a-z]){re.escape(norm(v))}(?![a-z])", n) for v in UF_STATE.values()): return True
    if re.search(r"[-,/]\s*(" + "|".join(k.lower() for k in UF_STATE) + r")\s*$", n): return True
    return any(re.search(rf"(?<![a-z]){c}(?![a-z])", n) for c in BR_CIDADES)

def pre_filtro(prof, j):
    """Motivo para NAO gastar o Jev com a vaga (ou None). So descarta o que certamente nao serve: fonte sem faceta de pais
    (Workday global) cuja localidade nao tem nenhum sinal de Brasil, para perfil brasileiro."""
    if is_br(prof) and j.get("pais_incerto") and not tem_sinal_br(j.get("location") or ""):
        return "fora do Brasil (fonte global sem faceta de pais e localidade sem sinal de Brasil)"
    return None

def abaixo_do_patamar(prof, j):
    """Titulo de patamar tecnico/auxiliar para um perfil que nao e tecnico (ex.: 'Tecnico de Enfermagem' para enfermeiro)."""
    if not prof.get("nivel") or norm(prof.get("area")) in TIER_OK_AREAS: return False
    words = lambda s: set(re.findall(r"[a-z0-9]+", norm(s)))
    return bool(words(j["title"]) & TIER_LOW) and not (words(prof["area"]) & TIER_LOW)

# palavras de nome de empresa que sozinhas nao identificam a empresa (rede, casa de saude, estadual...) ou sao ruido de fonte
# ("Trabalhe Conosco Unimed"): ficam fora da chave de dedupe
COMPANY_DEDUPE_STOP = SLUG_NAME_STOP | {"rede", "casa", "saude", "estadual", "federal", "municipal", "hospitalar", "trabalhe", "conosco",
                                        "carreira", "carreiras", "pagina", "vagas", "brasil", "ltda", "oficial", "portal"}

def company_key(c):
    """Tokens significativos do nome da empresa, na ordem original."""
    return [w for w in re.findall(r"[a-z0-9]+", norm(c)) if len(w) >= 4 and w not in COMPANY_DEDUPE_STOP]

def same_company(a, b):
    """Mesma empresa: nomes iguais depois de tirar palavras genericas (incluindo slug colado, 'unimedgoiania'),
    ou todos os tokens de um nome contidos no outro. Uma palavra em comum, sozinha, nao basta quando sobram outras."""
    if not a or not b: return False
    if "".join(a) == "".join(b): return True
    sa, sb = set(a), set(b)
    return sa <= sb or sb <= sa

# ---------------------------------------------------------------- plano: termos, pais, cache, banco de talentos
def profile_country(prof):
    """(nome, codigo) do pais do perfil; sem o campo, Brasil/BR."""
    name = clean(str(prof.get("pais") or prof.get("country") or "")) or DEFAULT_COUNTRY[0]
    code = str(prof.get("pais_codigo") or prof.get("country_code") or "").upper() or COUNTRY_CODES.get(norm(name), "")
    if norm(name) in ("brasil", "brazil"): code = code or "BR"
    return name, code

def is_br(prof):
    name, code = profile_country(prof)
    return code == "BR" or norm(name) in ("brasil", "brazil")

def tkey(t):
    """Chave de comparacao de termo: sem caixa, acento, underscore ou pontuacao ('estagio dinâmica_voo' == 'estagio dinamica voo')."""
    return " ".join(re.findall(r"[a-z0-9]+", norm(t)))

def validate_terms(raw, limit=MAX_TERMS):
    """Termos de busca validos: texto nao vazio, 1 a 3 palavras, sem duplicados (ignora caixa/acento/underscore), no maximo `limit`."""
    out, seen = [], set()
    for t in raw or []:
        if not isinstance(t, str): continue
        t = re.sub(r"\s+", " ", t.replace("_", " ")).strip().strip(".,;:\"'")
        if not t or len(t.split()) > TERM_MAX_WORDS or tkey(t) in seen: continue
        seen.add(tkey(t)); out.append(t)
        if len(out) >= limit: break
    return out

def normalize_plan(plan, cached=(), curated=()):
    """Valida os termos do plano. Ordem final: termos curados (termos_curados.json), termos do cache da area, prioritarios do modelo,
    demais termos (ate MAX_TERMS); os 4 primeiros viram terms_pt_prioritarios (rodam ja) e o resto terms_pt_reserva (so se faltarem vagas).
    Aceita plano sem terms_pt_prioritarios (plans.json antigo): os prioritarios sao os 4 primeiros."""
    plan = dict(plan)
    terms = validate_terms(plan.get("terms_pt"))
    prio = validate_terms(plan.get("terms_pt_prioritarios"), PRIORITY_TERMS) or terms[:PRIORITY_TERMS]
    cached, curated = validate_terms(cached, 2), validate_terms(curated)
    allt = validate_terms(curated + cached + prio + terms)
    plan["terms_pt"] = allt
    plan["terms_pt_prioritarios"] = allt[:PRIORITY_TERMS]
    plan["terms_pt_reserva"] = allt[PRIORITY_TERMS:]
    plan["terms_cache"] = [t for t in cached if t in allt]
    plan["terms_curados"] = [t for t in curated if t in allt]
    return plan

_curados = {}

def curated_terms(prof, path=None):
    """Termos curados da area do perfil (os do nivel e depois os de '*'), validados. So Brasil (vocabulario tirado da Gupy e dos
    agregadores brasileiros). Arquivo ausente = nenhum; arquivo invalido = aviso e nenhum."""
    if not USE_CURADOS or not is_br(prof): return []
    p = path or CURADOS_FILE
    if p not in _curados:
        try: _curados[p] = {norm(a): v for a, v in (json.load(open(p, encoding="utf-8")).get("areas") or {}).items()}
        except FileNotFoundError: _curados[p] = {}
        except Exception as e:
            print(f"   aviso: {os.path.basename(p)} ignorado ({type(e).__name__}: {str(e)[:80]})", flush=True)
            _curados[p] = {}
    ent = _curados[p].get(norm(prof.get("area", ""))) or {}
    return validate_terms(list(ent.get(prof.get("nivel") or "", [])) + list(ent.get("*", [])))

_listas = {}
# formato da lista de cada agregador (o termo vem de listas_agregadores.json): BNE, Trabalha Brasil e portal Solides por cidade; Melhores
# Empregos por UF. Perfil so remoto (decisao 2A do dono, HANDOFF 6.6-9): so o portal Solides, que tem lista de remotas (AGG_URL_REMOTO)
AGG_URL = {"bne.com.br": "https://www.bne.com.br/vagas-de-emprego-para-{t}-em-{cid}-{uf}",
           "trabalhabrasil.com.br": "https://www.trabalhabrasil.com.br/vagas-de-emprego-em-{cid}-{uf}/{t}",
           "melhoresempregos.com": "https://www.melhoresempregos.com/vagas-de-{t}-em-{uf}/",
           "vagas.solides.com.br": "https://vagas.solides.com.br/vagas/{t}/{cid}-{uf}"}
AGG_URL_REMOTO = {"vagas.solides.com.br": "https://vagas.solides.com.br/vagas/{t}/remoto"}
# agregadores de leitura autorizada (por sufixo de host, com subdominios): nunca entram na lista "evitar" do ranking (motor e
# ranquear_fontes.py usam esta tupla)
PROTEGIDOS_HOSTS = ("bne.com.br", "trabalhabrasil.com.br", "melhoresempregos.com", "empregos.com.br", "solides.com.br")

def _modos(modo):
    """Modos do perfil como conjunto: aceita texto ("PRESENCIAL_OU_HIBRIDO", "REMOTO") ou lista."""
    partes = [modo] if isinstance(modo, str) else list(modo or [])
    return {m for p in partes for m in re.split(r"_OU_|[^A-Z]+", str(p).upper()) if m}

def agg_entries(prof, path=None):
    """{host: URL de lista do lugar do perfil} nos agregadores de leitura autorizada, com o termo da area (estagio usa o termo de
    'ESTAGIO'; sem ele o host fica de fora). So Brasil, com cidade e UF; perfil so remoto: so os hosts de AGG_URL_REMOTO (Solides).
    Arquivo ausente/invalido = nenhum."""
    if not USE_LISTAS or not is_br(prof): return {}
    cid, uf = (prof.get("cidade") or "").strip(), (prof.get("uf") or "").strip().lower()
    remoto = _modos(prof.get("modo")) == {"REMOTO"}
    if not remoto and (not cid or not uf): return {}
    p = path or LISTAS_FILE
    if p not in _listas:
        try: _listas[p] = {norm(a): v for a, v in (json.load(open(p, encoding="utf-8")).get("areas") or {}).items()}
        except FileNotFoundError: _listas[p] = {}
        except Exception as e:
            print(f"   aviso: {os.path.basename(p)} ignorado ({type(e).__name__}: {str(e)[:80]})", flush=True)
            _listas[p] = {}
    # apostrofo some sem hifen (Santa Barbara d'Oeste -> santa-barbara-doeste: o BNE redireciona "d-oeste" para a home)
    cid_s = slug_cidade(cid)
    out = {}
    for h, termos in (_listas[p].get(norm(prof.get("area", ""))) or {}).items():
        t = termos.get("ESTAGIO") if prof.get("nivel") == "ESTAGIO" else termos.get("*")
        if h in AGG_URL and t and re.fullmatch(r"[a-z0-9-]+", t):
            if remoto:
                if h in AGG_URL_REMOTO: out[h] = AGG_URL_REMOTO[h].format(t=t)
            else:
                out[h] = AGG_URL[h].format(t=t, cid=cid_s, uf=uf)
    return out

_ranking = {}

def ranking_carregar(path=None):
    """ranking_fontes.json (ranquear_fontes.py), lido uma vez por processo. Arquivo ausente ou invalido = {} (motor como sem ranking)."""
    p = path or RANKING_FILE
    if p not in _ranking:
        try:
            _ranking[p] = json.load(open(p, encoding="utf-8"))
            if not isinstance(_ranking[p], dict): raise ValueError("raiz nao e objeto")
            # JSON valido com formato errado: o arquivo inteiro e ignorado (motor como --sem-ranking), sem abortar o run
            if not isinstance(_ranking[p].get("evitar", {}), dict): raise ValueError("'evitar' nao e objeto")
            if not isinstance(_ranking[p].get("prioridade", {}), dict): raise ValueError("'prioridade' nao e objeto")
            if any(not isinstance(v, dict) for v in _ranking[p].get("prioridade", {}).values()):
                raise ValueError("area de 'prioridade' nao e objeto")
        except FileNotFoundError: _ranking[p] = {}
        except Exception as e:
            print(f"   aviso: {os.path.basename(p)} ignorado ({type(e).__name__}: {str(e)[:80]})", flush=True)
            _ranking[p] = {}
    return _ranking[p]

def _ranking_vale(e, agora):
    """Entrada vale enquanto agora < vence (hora local sem fuso, como esperas_detalhe); sem 'vence' legivel = vencida."""
    try: return agora < datetime.datetime.fromisoformat(e["vence"])
    except Exception: return False

def _ranking_protegido(key):
    """Agregador protegido (PROTEGIDOS_HOSTS, AGG_URL) ou host de leitor ATS (inclui *.gupy.io, *.pandape.infojobs.com.br e
    *.pandape.com.br): nunca e ignorado pelo ranking, mesmo com arquivo antigo. Compara por sufixo de host."""
    h = key.split("/")[0]
    return any(h == x or h.endswith("." + x) for x in PROTEGIDOS_HOSTS + tuple(AGG_URL) + ATS_HOSTS_LEITOR)

def ranking_evitar(agora=None, path=None):
    """{chave: entrada} da lista "evitar" com entrada valida (as vencidas sao descartadas)."""
    agora = agora or datetime.datetime.now()
    return {k: e for k, e in (ranking_carregar(path).get("evitar") or {}).items()
            if isinstance(e, dict) and _ranking_vale(e, agora) and not _ranking_protegido(k)}

def _ranking_area(prof, path=None):
    return next((ks for a, ks in (ranking_carregar(path).get("prioridade") or {}).items() if norm(a) == norm(prof.get("area", ""))), None) or {}

def ranking_sementes(prof, agora=None, path=None):
    """{chave: URL de entrada do ATS} das fontes de prioridade validas da area do perfil, por compativeis/aparicao decrescente, no maximo
    RANKING_SEMENTES_MAX."""
    agora = agora or datetime.datetime.now()
    ok = [(k, e) for k, e in _ranking_area(prof, path).items() if isinstance(e, dict) and e.get("entrada") and _ranking_vale(e, agora)]
    ok.sort(key=lambda kv: (-(kv[1].get("compat") or 0) / max(1, kv[1].get("aparicoes") or 1), -(kv[1].get("compat") or 0), kv[0]))
    return {k: e["entrada"] for k, e in ok[:RANKING_SEMENTES_MAX]}

def ranking_vencidas(prof, agora=None, path=None, prioridade=True):
    """Entradas descartadas por vencidas: da lista "evitar" e (prioridade=True) da area do perfil."""
    agora = agora or datetime.datetime.now()
    n = sum(1 for e in (ranking_carregar(path).get("evitar") or {}).values() if not _ranking_vale(e if isinstance(e, dict) else {}, agora))
    if prioridade: n += sum(1 for e in _ranking_area(prof, path).values() if not _ranking_vale(e if isinstance(e, dict) else {}, agora))
    return n

def ranking_flags(path=None):
    """Flags efetivas do ranking e sha1 do arquivo em uso, gravadas no JSON de cada run (rastreio de lote retomado com outra flag)."""
    import hashlib
    try:
        with open(path or RANKING_FILE, "rb") as fh: sha = hashlib.sha1(fh.read()).hexdigest()
    except OSError:
        sha = None
    flags = {"sem_ranking": not USE_RANKING, "com_prioridade_area": bool(USE_PRIORIDADE_AREA),
             "sem_prioridade_area": not USE_PRIORIDADE_AREA, "ranking_sha": sha}
    if SEMENTE_FILTRO_TITULO:
        flags["semente_filtro_titulo"] = SEMENTE_FILTRO_TITULO
    return flags

def is_talent_pool(title):
    """True se o TITULO da vaga e essencialmente um banco de talentos / cadastro de curriculo (nao e vaga aberta)."""
    raw = re.sub(r"\s+", " ", norm(title)).strip()
    t = re.sub(r"[^a-z0-9]+", " ", raw).strip()
    return bool(TP_START.search(t) or TP_WHOLE.search(t) or TP_SEP.search(raw))

def cache_key(prof):
    name, code = profile_country(prof)
    return "|".join((norm(prof.get("area", "")), norm(prof.get("nivel", "")), code or norm(name)))

def load_cache(path=None, strict=False):
    """Banco em disco. Arquivo ausente ou corrompido = {}; outro erro (trava de OneDrive/antivirus): {} na leitura,
    mas strict=True (quem vai regravar) propaga, para nao apagar o banco das outras areas."""
    try: return json.load(open(path or CACHE_FILE, encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError): return {}
    except Exception:
        if strict: raise
        return {}

def save_cache(cache, path=None):
    tmp = (path or CACHE_FILE) + ".tmp"
    json.dump(cache, open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    os.replace(tmp, path or CACHE_FILE)

def usable_term(t):
    """Termo que pode entrar no banco: valido e com ao menos uma palavra nao generica (nao so 'estagio engenharia')."""
    return t in validate_terms([t]) and any(w not in SHORTEN_STOP for w in re.findall(r"[a-z0-9]+", norm(t)))

def known_terms(prof, path=None):
    """Banco de sinonimos de (area, nivel, pais): [(termo, relevantes)], os que mais renderam vagas primeiro (estavel)."""
    ent = load_cache(path).get(cache_key(prof)) or {}
    return sorted(((t, n) for t, n in (ent.get("terms") or {}).items() if usable_term(t)), key=lambda kv: -kv[1])

def new_synonyms(plan, known):
    """Termos novos do E2: validos, ainda fora do banco, ate completar SYN_ENOUGH. Banco completo -> nenhum."""
    if len(known) >= SYN_ENOUGH: return []
    have = {tkey(t) for t, _ in known}
    out = [t for t in validate_terms(plan.get("terms_pt")) if usable_term(t) and tkey(t) not in have]
    return out[:SYN_ENOUGH - len(known)]

def add_synonyms(prof, terms, path=None, base=None):
    """Grava no banco os sinonimos novos (relevantes = 0); o banco nunca passa de SYN_ENOUGH. `base` = plano do E2 (empregadores,
    consultas, termos em ingles...), guardado para reaproveitar sem chamar o agente quando o banco completar. Devolve os gravados."""
    try: cache = load_cache(path, strict=True)
    except Exception as e:
        print(f"   aviso: banco de sinonimos nao gravado ({type(e).__name__})", flush=True); return []
    ent = cache.setdefault(cache_key(prof), {"area": prof.get("area"), "nivel": prof.get("nivel"), "pais": profile_country(prof)[0], "terms": {}})
    have = {tkey(t) for t in ent["terms"]}
    new = []
    for t in validate_terms(terms):
        if usable_term(t) and tkey(t) not in have and len(ent["terms"]) < SYN_ENOUGH:
            ent["terms"][t] = 0; have.add(tkey(t)); new.append(t)
    if base: ent["plano_base"] = {k: base[k] for k in BASE_KEYS if k in base}
    ent["geracoes"] = ent.get("geracoes", 0) + 1
    ent["atualizado"] = datetime.datetime.now().isoformat(timespec="seconds")
    save_cache(cache, path)
    return new

def cached_base(prof, path=None):
    """Plano do E2 salvo (sem os termos) para (area, nivel, pais), ou None se o banco ainda nao guardou um."""
    base = (load_cache(path).get(cache_key(prof)) or {}).get("plano_base")
    return base if base and all(k in base for k in BASE_KEYS) else None

def prune_employers(prof, names, path=None):
    """Tira do plano salvo os empregadores inventados (dominio inexistente e nenhum slug Gupy valido). Devolve os nomes removidos."""
    if not names: return []
    try: cache = load_cache(path, strict=True)
    except Exception as e:
        print(f"   aviso: banco de sinonimos nao limpo ({type(e).__name__})", flush=True); return []
    base = (cache.get(cache_key(prof)) or {}).get("plano_base")
    if not base or not base.get("employers"): return []
    out = [e.get("name") for e in base["employers"] if e.get("name") in names]
    if out:
        base["employers"] = [e for e in base["employers"] if e.get("name") not in names]
        save_cache(cache, path)
    return out

def merge_known(plan, known, new=()):
    """Termos do plano = os 2 do banco que mais renderam vagas, os novos do E2, o resto dos que renderam e os ainda sem vaga
    relevante registrada. Os 4 primeiros sao os prioritarios (normalize_plan). Devolve (plano, termos_do_banco_que_renderam)."""
    plan = dict(plan)
    prod = [t for t, n in known if n > 0]
    plan["terms_pt"] = validate_terms(prod[:2] + list(new) + prod[2:] + [t for t, n in known if n <= 0])
    plan.pop("terms_pt_prioritarios", None)
    return plan, prod[:2]

def update_cache(prof, per_term, path=None):
    """Grava o numero de vagas relevantes dos termos (forma da Gupy: sem acento/underscore/enchimento). Cada termo da Gupy e
    casado com o termo do banco que gera a mesma consulta; guarda o maior numero visto. So cria termo novo se o banco ainda tem vaga."""
    good = {t: n for t, n in per_term.items() if n > 0 and usable_term(t)}
    if not good: return
    try: cache = load_cache(path, strict=True)
    except Exception as e:
        print(f"   aviso: banco de sinonimos nao atualizado ({type(e).__name__})", flush=True); return
    ent = cache.setdefault(cache_key(prof), {"area": prof.get("area"), "nivel": prof.get("nivel"), "pais": profile_country(prof)[0], "terms": {}})
    def gkey(t):
        g = gupy_terms(prof, [t])
        return g[1] if len(g) > 1 else None
    keys = {gkey(t): t for t in ent["terms"]}
    for t, n in good.items():
        k = keys.get(" ".join(re.findall(r"[a-z0-9]+", norm(t))))
        if k is None:
            if len(ent["terms"]) >= SYN_ENOUGH: continue
            k = keys[tkey(t)] = t
        ent["terms"][k] = max(n, ent["terms"].get(k, 0))
    ent["atualizado"] = datetime.datetime.now().isoformat(timespec="seconds")
    save_cache(cache, path)

# ---------------------------------------------------------------- memoria de fontes
UF_BY_LEN = sorted(UF_STATE.items(), key=lambda kv: -len(kv[1]))

def job_uf(j):
    """UF da vaga (campo uf, nome do estado ou sigla no fim da localidade), ou None."""
    u = (j.get("uf") or "").strip()
    if len(u) == 2 and u.upper() in UF_STATE: return u.upper()
    loc = norm(j.get("location") or u)
    m = re.search(r"[,\-]\s*([A-Z]{2})(?:\s*,\s*(?:BR|Brasil))?\s*$", j.get("location") or "")
    if m and m.group(1) in UF_STATE: return m.group(1)
    for ab, nome in UF_BY_LEN:
        if re.search(r"(?<![a-z])" + re.escape(norm(nome)) + r"(?![a-z])", loc): return ab
    return None

def fontes_key(prof):
    """Fontes valem para a area e o pais em qualquer nivel (um portal bom de estagio aeroespacial tambem serve ao pleno)."""
    name, code = profile_country(prof)
    return "|".join((norm(prof.get("area", "")), code or norm(name)))

def known_sources(prof, path=None):
    """Chaves das fontes que ja entregaram vaga relevante para a area: primeiro as que renderam na UF do perfil, depois as que mais renderam."""
    ent = load_cache(path or FONTES_FILE).get(fontes_key(prof)) or {}
    uf = prof.get("uf")
    ok = [(k, v) for k, v in (ent.get("fontes") or {}).items() if v.get("sem_vaga_seguidas", 0) < FONTE_SEM_VAGA_MAX]
    ok.sort(key=lambda kv: (-(kv[1].get("por_uf") or {}).get(uf, 0), -kv[1].get("relevantes", 0)))
    return [k for k, _ in ok[:LEARNED_MAX]]

def known_entries(prof, path=None):
    """{chave: URL de entrada} das fontes aprendidas: a pagina de LISTA que deu vagas da ultima vez (sem ela a sondagem recomeca pela home,
    que muitas vezes nao tem vagas legiveis, e a fonte boa parece vazia). Lista de cidade/UF (bne .../enfermeiro-em-recife-pe) so vale
    para a mesma UF; lista sem marca de lugar ('*') vale para todas. O campo antigo 'entrada' (podia ser uma vaga avulsa de outra cidade:
    bne Londrina-PR usado em Anapolis-GO no lote v8.6) e ignorado. Fonte ATS_API gravada sem entrada (cache antigo) com ats/slug usa a URL
    do proprio ATS (ats_entrada): senao a chave de dominio proprio (riachuelo.com.br) recomeca pela home e estoura o prazo."""
    ent = load_cache(path or FONTES_FILE).get(fontes_key(prof)) or {}
    uf, out = prof.get("uf"), {}
    for k, v in (ent.get("fontes") or {}).items():
        e = v.get("entradas") or {}
        u = (e.get(uf) if uf else None) or e.get("*")
        if not u and not e and v.get("estrategia") in ("ATS_API", None):
            at = v.get("ats")
            if isinstance(at, str): at = [at, v.get("slug")]
            if isinstance(at, (list, tuple)) and len(at) >= 2: u = ats_entrada(at)
        if u: out[k] = u
    return out

def cadastro_carregar(path=None, agora=None):
    """empresas_ats.json valido e recente (CADASTRO_VALIDADE_DIAS) ou {}. Ausente, invalido ou velho = o motor segue sem ele."""
    try:
        with open(path or CADASTRO_FILE, encoding="utf-8") as fh: dados = json.load(fh)
        agora = agora or datetime.datetime.now()
        if (agora - datetime.datetime.fromisoformat(dados["atualizado"])).days > CADASTRO_VALIDADE_DIAS: return {}
        return dados["empresas"] if isinstance(dados.get("empresas"), dict) else {}
    except (OSError, ValueError, KeyError, TypeError):
        return {}

def cadastro_entries(prof, excluir=(), n=None, path=None, agora=None):
    """{chave: URL de entrada} das ate N empresas do cadastro com evidencia para o perfil: presencial/hibrido = vagas em area x UF;
    so remoto = vagas remotas na area. Mais vagas primeiro (empate: chave). Fora as de `excluir` (fontes aprendidas e listas montadas).
    A chave e a que canon() da a URL de entrada (a mesma do candidato)."""
    n = CADASTRO_N if n is None else n
    area, uf = norm(prof.get("area", "")), prof.get("uf")
    remoto = _modos(prof.get("modo")) == {"REMOTO"}
    if not area or (not remoto and not uf) or n <= 0: return {}
    ok = []
    for e in cadastro_carregar(path, agora).values():
        if not isinstance(e, dict): continue
        v = (e.get("remotas_por_area") or {}).get(area) if remoto else ((e.get("por_area_uf") or {}).get(f"{area}|{uf}") or {}).get("vagas")
        url = ats_entrada((e.get("ats"), e.get("slug")))
        if v and v >= 1 and url and canon(url)[0] not in excluir: ok.append((-v, canon(url)[0], url))
    return {k: u for _, k, u in sorted(ok)[:n]}

UF_SLUG = re.compile(r"-(" + "|".join(u.lower() for u in UF_STATE) + r")(?=/|$|\?|#)")

def url_geo(url):
    """A URL e de um lugar (UF no fim de um segmento: 'recife-pe', 'anapolis-go/')."""
    return bool(UF_SLUG.search(urlparse(url).path.lower()))

def slug_cidade(cid, apostrofo=""):
    """Cidade como slug de URL, sem acento; o apostrofo vira `apostrofo` (padrao: some, "d'Oeste" -> "doeste")."""
    return re.sub(r"[^a-z0-9]+", "-", norm(re.sub(r"['\u2019\u2018`\u00b4]", apostrofo, cid))).strip("-")

def url_cidade(url, prof):
    """A URL cita a cidade do perfil no caminho (com ou sem o apostrofo: "santa-barbara-doeste" e "santa-barbara-d-oeste")."""
    cid = (prof.get("cidade") or "").strip()
    path = norm(urlparse(url).path)
    return bool(cid) and any(s and s in path for s in {slug_cidade(cid), slug_cidade(cid, " ")})

def url_local(url, prof):
    """A URL cita a cidade ou a UF do perfil no caminho."""
    path = norm(urlparse(url).path)
    uf = (prof.get("uf") or "").lower()
    if url_cidade(url, prof): return True
    return bool(uf and re.search(rf"-{uf}(?=/|$|\?|#)", path))

def entrada_slot(url, prof):
    """Onde gravar a URL de entrada: UF do perfil (lista daquele lugar), '*' (lista sem lugar) ou None (lista de outro lugar)."""
    if not url: return None
    if url_local(url, prof): return prof.get("uf") or "*"
    return None if url_geo(url) else "*"

def record_sources(prof, delivered, visited, path=None):
    """Grava as fontes que entregaram. delivered = {chave: {host, estrategia, ats, relevantes, compativeis, por_uf}};
    visited = chaves das fontes aprendidas sondadas nesta execucao (as que nao entregaram contam uma execucao seca; apos
    FONTE_SEM_VAGA_MAX seguidas saem da memoria). Em erro de leitura nao sobrescreve o arquivo."""
    if not delivered and not visited: return
    try: mem = load_cache(path or FONTES_FILE, strict=True)
    except Exception as e:
        print(f"   aviso: memoria de fontes nao gravada ({type(e).__name__})", flush=True); return
    ent = mem.setdefault(fontes_key(prof), {"area": prof.get("area"), "pais": profile_country(prof)[0], "fontes": {}})
    fontes, now_s = ent["fontes"], datetime.datetime.now().isoformat(timespec="seconds")
    for k, d in delivered.items():
        old = fontes.get(k, {})
        por_uf = dict(old.get("por_uf") or {})
        for uf, n in (d.get("por_uf") or {}).items(): por_uf[uf] = max(n, por_uf.get(uf, 0))
        entradas = dict(old.get("entradas") or {})
        slot = entrada_slot(d.get("entrada"), prof)
        if slot: entradas[slot] = d["entrada"]
        fontes[k] = {**{f: d[f] for f in ("host", "estrategia", "ats") if f in d}, "relevantes": max(d["relevantes"], old.get("relevantes", 0)),
                     "entradas": entradas,
                     "compativeis": max(d["compativeis"], old.get("compativeis", 0)), "por_uf": por_uf,
                     "vezes_entregou": old.get("vezes_entregou", 0) + 1, "sem_vaga_seguidas": 0,
                     "primeira_vez": old.get("primeira_vez", now_s), "atualizado": now_s}
    for k in visited:
        if k in fontes and k not in delivered:
            fontes[k]["sem_vaga_seguidas"] = fontes[k].get("sem_vaga_seguidas", 0) + 1
    for k in [k for k, v in fontes.items() if v.get("sem_vaga_seguidas", 0) >= FONTE_SEM_VAGA_MAX]: del fontes[k]
    if len(fontes) > FONTES_MAX:
        # nunca remove o que foi gravado agora; entre as demais sai a que rendeu menos e foi vista ha mais tempo
        cand = sorted((k for k in fontes if k not in delivered), key=lambda k: (fontes[k].get("relevantes", 0), fontes[k].get("atualizado", "")))
        for k in cand[: len(fontes) - FONTES_MAX]: del fontes[k]
    save_cache(mem, path or FONTES_FILE)

def seca_key(prof, estrutural=False):
    """Conjunto de filtros da memoria negativa: area, nivel, modo, UF/cidade e pais ('*' = vale para qualquer filtro)."""
    if estrutural: return "seca|*"
    name, code = profile_country(prof)
    return "seca|" + "|".join((norm(prof.get("area", "")), norm(prof.get("nivel", "")), norm(prof.get("modo", "")),
                                norm(prof.get("uf") or prof.get("cidade") or prof.get("local") or ""), code or norm(name)))

def esperas_detalhe(prof, path=None, agora=None):
    """{chave da fonte: {ate, motivo, falhas, tipo}} das fontes em espera para este conjunto de filtros (mais as rejeitadas estruturalmente)."""
    mem, agora, out = load_cache(path or FONTES_FILE), agora or datetime.datetime.now(), {}
    produtivas = {k for kk, e in mem.items() if not kk.startswith("seca|") for k in (e.get("fontes") or {})}  # ja entregou vaga em alguma area
    for estrutural in (False, True):
        for k, v in ((mem.get(seca_key(prof, estrutural)) or {}).get("fontes") or {}).items():
            if estrutural and k in produtivas: continue
            try: ate = datetime.datetime.fromisoformat(v["ate"])
            except Exception: continue
            if not estrutural and v.get("ultima"):
                try: ate = min(ate, datetime.datetime.fromisoformat(v["ultima"]) + datetime.timedelta(hours=SECA_FILTRO_MAX_H))
                except Exception: pass
            if ate > agora and ate > out.get(k, {}).get("ate", datetime.datetime.min):
                out[k] = {"ate": ate, "motivo": v.get("motivo"), "falhas": v.get("falhas", 1), "tipo": "estrutural" if estrutural else "filtro",
                          "ultima": v.get("ultima")}
    return out

def fontes_em_espera(prof, path=None, agora=None):
    """{chave da fonte: ate quando} das fontes em espera para este conjunto de filtros (mais as rejeitadas estruturalmente)."""
    return {k: d["ate"] for k, d in esperas_detalhe(prof, path, agora).items()}

def record_secas(prof, secas, delivered, path=None, agora=None):
    """secas = {chave: ('filtro'|'estrutural', motivo)} das fontes sondadas que nao deram vaga relevante; delivered = as que deram (saem da espera
    neste filtro). A espera dobra a cada seca seguida: SECA_BASE_H, 2x, 4x... ate SECA_MAX_DIAS (estrutural) ou SECA_FILTRO_MAX_H (filtro).
    Em erro de leitura nao sobrescreve o arquivo."""
    if not secas and not delivered: return
    try: mem = load_cache(path or FONTES_FILE, strict=True)
    except Exception as e:
        print(f"   aviso: memoria negativa nao gravada ({type(e).__name__})", flush=True); return
    agora = agora or datetime.datetime.now()
    kf, kg = seca_key(prof), seca_key(prof, True)
    for k in delivered:
        for kk in (kf, kg):
            ((mem.get(kk) or {}).get("fontes") or {}).pop(k, None)
    for k, (tipo, motivo) in secas.items():
        kk = kg if tipo == "estrutural" else kf
        ent = mem.setdefault(kk, {"fontes": {}})["fontes"]
        n = ent.get(k, {}).get("falhas", 0) + 1
        horas = min(SECA_BASE_H * 2 ** (n - 1), SECA_MAX_DIAS * 24 if tipo == "estrutural" else SECA_FILTRO_MAX_H)
        ent[k] = {"falhas": n, "motivo": motivo, "ultima": agora.isoformat(timespec="seconds"),
                  "ate": (agora + datetime.timedelta(hours=horas)).isoformat(timespec="seconds")}
    save_cache(mem, path or FONTES_FILE)

# ---------------------------------------------------------------- E3a / E3b
def gupy_terms(prof, terms):
    """Termos curtos para a Gupy: sem palavras de enchimento, cidade ou nivel; a propria area do perfil vem primeiro."""
    loc = " ".join(str(x) for x in (prof.get("cidade"), prof.get("local"), prof.get("uf")) if x)
    drop = STOP_TERM | set(re.findall(r"[a-z0-9]+", norm(loc)))
    out = []
    for raw in [prof["area"]] + list(terms):
        ws = [w for w in re.findall(r"[a-z0-9]+", norm(raw)) if w not in drop and len(w) > 1][:3]
        if ws and " ".join(ws) not in out: out.append(" ".join(ws))
    return out

def gupy_search(ctx, prof, term, remote, seen, jobs, national=False, internship=False, pages=(0, 1)):
    """Consulta o portal da Gupy (ate 2 paginas; a fase 2 passa as seguintes em `pages`). Devolve o total da API, ou -1 em erro.
    internship=True filtra pelo tipo de vaga 'estagio' da propria Gupy (o termo, sem a palavra do nivel, cai de ~600 para ~200 vagas na busca 'engenharia')."""
    total, done = 0, None
    for page in pages:
        params = {"jobName": term, "limit": 12, "offset": page * 12}
        if internship: params["type"] = "vacancy_type_internship"
        if UF_STATE.get(prof.get("uf")) and not national: params["state"] = UF_STATE[prof["uf"]]
        if remote: params["workplaceType"] = "remote"
        label = f"{term}{' [estagio]' if internship else ''}{' [remoto]' if remote else ''}{' [BR]' if national else ''} p{page + 1}"
        s = now()
        try:
            r = http(ctx, "https://portal.gupy.io/api/job-search/jobs?" + urlencode(params), stage="E3a", robots=False, timeout=20)
            if r.status != 200: raise ConnError(f"HTTP {r.status}")
            j = json.loads(r.text)
            total = j.get("pagination", {}).get("total", 0)
            tnote(r, "consulta ao portal Gupy: " + label, len(j.get("data", [])), [d.get("name") for d in j.get("data", [])])
            n_new, new_ids = 0, set()
            for k, d in enumerate(j.get("data", [])):
                if d["id"] in seen: continue
                seen.add(d["id"]); n_new += 1; new_ids.add(d["id"])
                wt = d.get("workplaceType")
                jb = mkjob(d.get("name"), d.get("careerPageName"), ", ".join(x for x in (d.get("city"), d.get("state")) if x),
                           (d.get("jobUrl") or "").split("?")[0], "gupy-portal", d.get("description") or "",
                           remote=(wt == "remote") if wt else None, uf=d.get("state"), city=d.get("city"))
                jb["rank"], jb["term"] = k + page * 12, term
                jobs.append(jb)
            ctx.ev("E3a", label, s, now(), True, f"{len(j.get('data', []))} vagas ({n_new} novas), total na API {total}",
                   filtros={k: v for k, v in params.items() if k != "limit"}, total_api=total,
                   vagas=[{"t": short(clean(d.get("name")), 80), "e": short(clean(d.get("careerPageName")), 40),
                           "l": ", ".join(x for x in (d.get("city"), d.get("state")) if x), "nova": d["id"] in new_ids}
                          for d in j.get("data", [])])
            done = page + 1
            if (page + 1) * 12 >= total: break
        except Exception as e:
            ctx.ev("E3a", label, s, now(), False, f"{type(e).__name__}: {str(e)[:100]}")
            if done is not None:  # a pagina anterior deu certo: a fase 2 pode continuar daqui
                ctx.gupy_queries[(term, remote, national, internship)] = {"term": term, "remote": remote, "national": national,
                                                                          "intern": internship, "total": total, "next": done}
            return -1
    if done is not None:
        ctx.gupy_queries[(term, remote, national, internship)] = {"term": term, "remote": remote, "national": national,
                                                                  "intern": internship, "total": total, "next": done}
    return total

def e3a(ctx, prof, terms, seen, tried, reserve=(), info=None, on_jobs=None, budget=None):
    """Escada de relaxamento por termo: termo completo, depois sem o nivel (estagio/trainee) e removendo palavras do fim, ate a 1a rodada
    com resultado. O termo completo sempre e consultado; os degraus encurtados que so tem palavras genericas sao pulados.
    `terms` (a area do perfil + termos prioritarios) rodam sempre; `reserve` so roda se ainda faltarem vagas (< GUPY_MIN_LOCAL).
    Se o filtro remoto zerar, repete sem ele (a vaga traz o proprio tipo de local).
    Se a busca no estado do perfil achar menos de GUPY_MIN_LOCAL vagas, repete em todo o Brasil (as vagas vem marcadas como fora do local).
    `on_jobs` recebe as vagas novas a cada consulta (o E7 comeca sem esperar a escada acabar). Teto da E3a inteira: E3A_WALL_S desde o
    inicio do run (ctx.rel) e E3A_MAX_REQ consultas em `budget` (compartilhado entre chamadas); ao estourar, para e `info["teto"]` diz qual.
    A Gupy portal e brasileira: para outro pais nao ha busca."""
    jobs, n, flushed = [], 0, 0
    if not is_br(prof): return jobs
    remote = "REMOTO" in prof["modo"] and "PRESENCIAL" not in prof["modo"]
    budget = budget if budget is not None else {"calls": 0}
    info = info if info is not None else {}
    def flush():
        nonlocal flushed
        if on_jobs and len(jobs) > flushed:
            on_jobs(jobs[flushed:]); flushed = len(jobs)
    def over():
        if info.get("teto"): return True
        if ctx.rel() >= E3A_WALL_S: info["teto"] = "tempo"
        elif budget["calls"] >= E3A_MAX_REQ: info["teto"] = "requisicoes"
        return bool(info.get("teto"))
    def search(cur, national, intern=False):
        if over(): return None
        budget["calls"] += 1
        total = gupy_search(ctx, prof, cur, remote, seen, jobs, national, intern)
        if remote and total == 0 and not over():
            budget["calls"] += 1
            total = gupy_search(ctx, prof, cur, False, seen, jobs, national, intern)
        q = ctx.gupy_queries.get((cur, remote, national, intern))
        if not remote and total >= 0 and q and q["next"] * 12 >= q["total"]:
            lidas.append((national, intern, frozenset(cur.split())))
        flush()
        return total
    # a Gupy exige todas as palavras do termo: se 'enfermeiro' ja foi lida inteira (8 vagas), 'enfermeiro uti' so pode trazer um subconjunto delas
    lidas = ctx.gupy_lidas
    def coberta(cur, national, intern):
        ws = set(cur.split())
        return any(n_ == national and i_ == intern and s_ <= ws for n_, i_, s_ in lidas)
    def ladder(national, tlist, limit):
        nonlocal n
        pre = "BR|" if national else ""
        for term in tlist:
            toks = term.split()
            # a Gupy exige todas as palavras: 'estagio avionica' zera; depois do termo completo tenta so a especialidade
            # (o Jev filtra o nivel) e so entao encurta pelo fim
            cands = [toks]
            if len(toks) > 1 and toks[0] in LEVEL_WORDS: cands.append(toks[1:])
            cands += [toks[:k] for k in range(len(toks) - 1, 0, -1)]
            for i, ws in enumerate(cands):
                cur = " ".join(ws)
                if i > 0 and all(w in SHORTEN_STOP for w in ws): continue
                # perfil de estagio: o termo sem a palavra do nivel usa o filtro de tipo da Gupy (so estagios), em vez de trazer vagas de qualquer nivel
                intern = prof.get("nivel") == "ESTAGIO" and not any(w in LEVEL_WORDS for w in ws)
                key = pre + cur + ("|estagio" if intern else "")
                if key in tried:
                    if tried[key] > 0: break
                    continue
                if coberta(cur, national, intern):
                    info["podadas"] = info.get("podadas", 0) + 1
                    break
                if n >= limit: return
                total = search(cur, national, intern)
                if total is None: return
                n += 1
                tried[key] = total
                if total < 0: return
                if total > 0: break
    def heads(tlist):
        """Palavra inicial compartilhada por >= 2 termos ('enfermeiro' em 'enfermeiro uti', 'enfermeiro auditor'), se nao for generica: consultada
        antes dos termos; se a Gupy a devolver inteira, os termos que a contem sao podados."""
        cnt = {}
        for t in tlist:
            ws = [w for w in t.split() if w not in LEVEL_WORDS]
            if len(ws) > 1 and len(ws[0]) >= 4 and ws[0] not in SHORTEN_STOP and ws[0] not in STOP_TERM: cnt[ws[0]] = cnt.get(ws[0], 0) + 1
        return [w for w, k in cnt.items() if k >= 2 and w not in tlist]
    main_t, res_t = gupy_terms(prof, terms), [t for t in gupy_terms(prof, reserve) if t not in gupy_terms(prof, terms)]
    hd = heads(main_t + res_t)
    if hd:
        info["cabecas"] = hd
        main_t = main_t[:1] + hd + main_t[1:]
    def use_reserve(national):
        if res_t and len(seen) < GUPY_MIN_LOCAL and not over():
            info["reserva_usada"] = True
            ladder(national, res_t, n + E3A_MAX_RESERVE)
    ladder(False, main_t, E3A_MAX_QUERIES)
    use_reserve(False)
    if UF_STATE.get(prof.get("uf")) and len(seen) < GUPY_MIN_LOCAL and not over():
        ladder(True, main_t, max(E3A_MAX_QUERIES, n + 4))
        use_reserve(True)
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
SEARCH_KEY = None  # chave da API de busca (Brave/Tavily), definida em main()
SEARCH_PROVIDER = "ddg"

def api_search(ctx, q, provider):
    """E3b via API paga/gratuita com chave: brave (BRAVE_API_KEY) ou tavily (TAVILY_API_KEY)."""
    s = now()
    try:
        if provider == "searxng":
            r = http(ctx, SEARCH_KEY.rstrip("/") + "/search?" + urlencode(
                {"q": q, "format": "json", "language": "pt-BR", "categories": "general"}), stage="E3b", robots=False, timeout=25)
        elif provider == "brave":
            r = http(ctx, "https://api.search.brave.com/res/v1/web/search?" + urlencode(
                {"q": q, "country": "BR", "search_lang": "pt", "count": 10}), stage="E3b", robots=False, timeout=15,
                headers={"X-Subscription-Token": SEARCH_KEY, "Accept": "application/json"})
        else:
            r = http(ctx, "https://api.tavily.com/search", method="POST", stage="E3b", robots=False, timeout=20,
                     data=json.dumps({"query": q, "max_results": 10, "country": "brazil"}),
                     headers={"Authorization": "Bearer " + SEARCH_KEY, "Content-Type": "application/json", "Accept": "application/json"})
        if r.status != 200: raise ConnError(f"HTTP {r.status}: {r.text[:80]}")
        j = json.loads(r.text)
        raw = j.get("web", {}).get("results", []) if provider == "brave" else j.get("results", [])
        if provider == "searxng" and not raw:
            eng = "; ".join(f"{a}: {b}" for a, b in (j.get("unresponsive_engines") or [])[:6])
            raise ConnError("0 resultados (motores do SearXNG sem resposta?)" + (f" motores com problema: {eng}" if eng else ""))
        res = [{"url": x["url"], "title": clean(x.get("title", ""))[:120], **({"engines": x["engines"]} if isinstance(x.get("engines"), list) else {})}
               for x in raw if str(x.get("url", "")).startswith("http")]
    except Exception as e:
        msg = f"{type(e).__name__}: {str(e)[:240]}"
        ctx.ev("E3b", q, s, now(), False, f"{provider} falhou: {msg}")
        return {"query": q, "ok": False, "status": "ERRO", "results": [], "detail": msg}
    ctx.ev("E3b", q, s, now(), True, f"{len(res)} resultados ({provider})")
    return {"query": q, "ok": True, "status": "OK", "results": res, "detail": f"{len(res)} resultados"}

def web_search(ctx, q, provider):
    if provider == "ddg": return ddg_query(ctx, q)
    r = api_search(ctx, q, provider)
    n = 1
    for wait_s in SEARX_RETRY_S if provider == "searxng" else ():
        if not (r["status"] == "ERRO" and "0 resultados" in r["detail"]): break
        time.sleep(wait_s)  # o SearXNG suspende por alguns segundos o motor que falhou (timeout a frio); as consultas da rajada voltam vazias
        r = api_search(ctx, q, provider)
        n += 1
    if n > 1: r["tentativas"] = n
    return r

def searx_warmup(url):
    """Aquece o SearXNG antes do run: a 1a consulta a frio da timeout num motor e a rajada seguinte volta vazia."""
    last = "sem resposta"
    for i in range(4):
        try:
            r = requests.get(url.rstrip("/") + "/search", params={"q": "vagas de emprego", "format": "json", "language": "pt-BR"}, timeout=30)
            j = r.json()
            engs = sorted({e for x in j.get("results", []) for e in x.get("engines", [])})
            bad = "; ".join(f"{a}: {b}" for a, b in (j.get("unresponsive_engines") or []))
            if j.get("results"):
                print(f"   searxng ok: {len(j['results'])} resultados | motores: {', '.join(engs)}" + (f" | com problema: {bad}" if bad else ""), flush=True)
                return True
            last = bad or "0 resultados"
        except Exception as e:
            last = f"{type(e).__name__}: {str(e)[:100]}"
        time.sleep(5)
    print(f"   AVISO: SearXNG nao respondeu ao aquecimento ({last}). A busca web pode vir vazia.", flush=True)
    return False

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
                return f"ignorado por politica: {reason}"
    return None

def gupy_slugs(name):
    """Palpites de slug da pagina de carreiras na Gupy (slug.gupy.io) a partir do nome do empregador."""
    base = re.sub(r"\(.*?\)", " ", name or "")
    ws = [w for w in re.findall(r"[a-z0-9]+", norm(base)) if w not in STOP_TERM]
    out = []
    first = ws[0] if ws and ws[0] not in SLUG_NAME_STOP else ""
    for s in ("".join(ws), first):
        if len(s) >= 4 and s not in out: out.append(s)
    return out

def search_score(c):
    """Prioridade de um resultado da busca web: ATS e paginas de carreira primeiro; universidades/blogs por ultimo."""
    h, sc = c["host"], 0
    if any(a in h for a in ATS_HOSTS): sc += 4
    if h.startswith(CAREER_HOST) or (c.get("result_url") and CAREER_HINT.search(urlparse(c["result_url"]).path)): sc += 3
    sc += len(set(c["queries"])) - 1
    if LOW_VALUE.search(h): sc -= 4
    return sc

IRRELEVANTE = "resultado da busca sem a cidade/UF nem palavra da area no titulo/URL (busca degradada)"
# vocabulario de qualquer pagina de recrutamento: nao conta como palavra da area ('trabalhista' casava com 'Trabalhe conosco',
# 'carreta' com 'carreira': hapvida e grupogr passavam em 14 perfis do v8.6)
RECRUT_WORDS = re.compile(r"\b(trabalhe|trabalhar|trabalho|conosco|carreiras?|careers?|vagas?|empregos?|oportunidades?|jobs?|"
                          r"recrutamento|selecao|curriculos?|talentos?|candidat\w*)\b")

def result_relevant(rr, prof, stems):
    """O resultado da busca cita a cidade, a UF ou uma palavra da area (radical) no titulo ou na URL. No lote v8.6 49% dos resultados
    nao citavam nada disso (o Bing do SearXNG responde as vezes so as primeiras palavras: 'vagas enfermeiro Recife' -> paginas de SP);
    os 801 sondados renderam 4 compativeis (ambev.gupy.io), contra 17 dos relevantes."""
    if not prof: return True
    title, u = norm(rr.get("title") or ""), urlparse(rr["url"])
    txt = title + " " + norm((u.netloc + " " + u.path).replace("-", " ").replace("/", " ").replace(".", " ").replace("_", " "))
    cid, uf = norm(prof.get("cidade") or ""), prof.get("uf")
    if cid and cid in txt: return True
    if uf and (uf_hit(uf, "", title) or url_local(rr["url"], prof)): return True
    return area_hit(RECRUT_WORDS.sub(" ", txt), stems)

def e4(ctx, niche, searches, cands=None, taken=0, with_plan=None, limit=None, learned=(), montadas=None, sementes=None, cadastro=None):
    """1a chamada (cands=None): candidatos do plano (dominio + palpites de slug Gupy). Chamadas seguintes: resultados da busca web.
    with_plan=True/False forca (ou impede) a inclusao dos empregadores do plano; padrao: so na 1a chamada.
    limit (chamada antecipada, antes de o E2 terminar): sonda so os `limit` melhores candidatos e devolve o resto ao pool (nao os marca
    ADIADO), para que a chamada seguinte os considere junto com o plano.
    learned (1a chamada): fontes que ja entregaram vaga relevante para a area (memoria de fontes); sondadas primeiro e fora do teto.
    montadas (1a chamada): {host: URL de lista do agregador montada para a area e o lugar do perfil} (agg_entries); fora do teto,
    sem a espera de filtro (a estrutural vale), e vencem a entrada aprendida e a URL da busca.
    sementes (1a chamada): {chave: URL do ATS} do ranking por area (ranking_sementes), origem "ranking area", como a fonte aprendida:
    fora do teto, prioridade 0; a espera vale. cadastro (1a chamada): {chave: URL do ATS} de cadastro_entries, origem "cadastro", igual
    a semente. Toda chamada: chave em ctx.evitar (ranking) fica IGNORADO ranking_evitar, salvo as origens
    fonte aprendida, lista montada, ranking area e cadastro."""
    s = now()
    first = cands is None
    cands = {} if first else cands
    use_plan = first if with_plan is None else with_plan
    cap = MAX_CANDIDATES if limit is None else min(MAX_CANDIDATES, taken + limit)
    order_plan, order_search, order_slug, order_learned = [], [], [], []
    ignored, dups, ign_rank = 0, 0, 0
    pl_ = niche.get("plan") or {}
    stems = area_stems(tokens(" ".join([(ctx.prof or {}).get("area", "")] + list(pl_.get("terms_pt") or []) + list(pl_.get("terms_en") or []))))
    def add(url, origem, nome=None, search_url=None, query=None, guess=False, relevante=True):
        nonlocal dups, ignored, ign_rank
        key, host = canon(url)
        if not host or "." not in host: return
        if key in cands:
            c = cands[key]
            if origem not in c["origem"]: c["origem"].append(origem)
            if c.get("motivo") == IRRELEVANTE and relevante:
                c["status"], c["motivo"] = "PENDENTE", None  # outro resultado (ou o plano) cita a cidade/area: volta a disputar a sondagem
                (order_plan if origem == "plano IA" else order_search).append(key)
                if search_url: c["result_url"] = search_url
            if search_url and not c.get("result_url"): c["result_url"] = search_url
            elif (search_url and c.get("entrada_aprendida") and ctx.prof and search_url != c.get("result_url") and "reprobada2" not in c
                  and url_local(search_url, ctx.prof) and not url_local(c["result_url"], ctx.prof)):
                # a busca deste perfil trouxe a pagina do lugar certo: vence a entrada aprendida (lista sem lugar ou de outro perfil).
                # Se a sondagem pela aprendida ja falhou, reprobar() sonda de novo pela URL nova.
                c["entrada_trocada"], c["result_url"], c["entrada_aprendida"] = c["result_url"], search_url, False
            elif (search_url and origem == "busca web" and c.get("entrada_montada") and ctx.prof and search_url != c.get("result_url")
                  and url_local(search_url, ctx.prof)
                  and (not c.get("url_busca") or (url_cidade(search_url, ctx.prof) and not url_cidade(c["url_busca"], ctx.prof)))):
                # lista montada: guarda a 1a URL local da busca (a da cidade vence a so da UF); se a montada for rejeitada, reprobar() sonda por ela
                c["url_busca"] = search_url
            if search_url: c["queries"].append(query)
            if (c.get("motivo") == RANKING_EVITAR and relevante and origem in ("plano IA", "busca web")
                    and not c["ranking"].get("na_fila") and c["status"] == "IGNORADO"):
                # 1o resultado relevante de fonte da lista evitar: entra na fila so para ocupar a vaga do teto (4A), sem ser sondada.
                # A URL passa a ser a do resultado relevante (como no ramo IRRELEVANTE), para o search_score coloque o evitado na posicao dele
                c["ranking"]["na_fila"] = True
                if search_url: c["result_url"] = search_url
                (order_plan if origem == "plano IA" else order_search).append(key)
            dups += 1
            return
        reason = policy(key, host)
        if not reason and key in ctx.evitar and origem not in ("fonte aprendida", "lista montada", "ranking area", "cadastro"): reason = RANKING_EVITAR
        if not reason and not relevante: reason = IRRELEVANTE
        if not reason and key in ctx.espera and origem not in ("fonte aprendida", "lista montada"): reason = "em_espera"
        c = {"key": key, "host": host, "origem": [origem], "nome": nome, "result_url": search_url, "queries": [query] if query else [],
             "status": "IGNORADO" if reason else "PENDENTE", "motivo": reason, "estrategia": None, "ats": None, "slug": None,
             "e6": None, "guess_gupy": guess}
        if reason == "em_espera":
            d = ctx.espera[key]
            c["espera"] = {"tipo": d["tipo"], "motivo": d["motivo"], "falhas": d["falhas"], "ultima": d["ultima"], "ate": d["ate"].isoformat(timespec="minutes")}
        elif reason == RANKING_EVITAR:
            c["ranking"] = {"sondagens": ctx.evitar[key].get("sondagens"), "vence": ctx.evitar[key].get("vence")}
            ign_rank += 1
            if relevante and origem in ("plano IA", "busca web"):
                # decisao 4A: a fonte evitada ocupa a vaga dela no teto (nao e sondada), para o tempo poupado virar velocidade e nao
                # sondar um ADIADO no lugar
                c["ranking"]["na_fila"] = True
                (order_plan if origem == "plano IA" else order_search).append(key)
        cands[key] = c
        if reason: ignored += 1
        else: (order_slug if origem == "slug Gupy" else order_learned if origem in ("fonte aprendida", "lista montada", "ranking area", "cadastro")
               else order_plan if origem == "plano IA" else order_search).append(key)
    raw_domains = set()
    if first:
        for url in (montadas or {}).values():
            # espera estrutural (robots, captcha/403...) vale tambem para a lista montada; a de filtro nao
            if (ctx.espera.get(canon(url)[0]) or {}).get("tipo") == "estrutural": continue
            add(url, "lista montada", search_url=url)
            if canon(url)[0] in cands: cands[canon(url)[0]]["entrada_montada"] = True
        for key in learned:
            add(key, "fonte aprendida", search_url=ctx.entradas.get(key))
            if ctx.entradas.get(key) and key in cands:
                if not cands[key].get("entrada_montada"): cands[key]["entrada_aprendida"] = True
                # com lista montada, a entrada aprendida fica como ultimo fallback (depois da url_busca), sem exigir que cite o lugar
                elif ctx.entradas[key] != cands[key]["result_url"]: cands[key]["url_aprendida"] = ctx.entradas[key]
        for key, url in (sementes or {}).items():
            # semente do ranking por area: entra como a fonte aprendida (URL do leitor ATS); a memoria e a lista montada ja vieram antes
            add(key, "ranking area", search_url=url)
            if key in cands and cands[key]["origem"][0] == "ranking area": cands[key]["entrada_aprendida"] = True
        for key, url in (cadastro or {}).items():
            # cadastro de empresas (6.6-11 Fase B): como a semente; a memoria, a lista montada e a semente ja vieram antes
            add(key, "cadastro", search_url=url)
            if key in cands and cands[key]["origem"][0] == "cadastro": cands[key]["entrada_aprendida"] = True
    if use_plan and USE_EMPRESAS_PLANO:
        for e in niche["plan"]["employers"]:
            for slug in (gupy_slugs(e["name"]) if GUPY_SLUG_GUESS else []):
                add(f"{slug}.gupy.io", "slug Gupy", nome=e["name"], guess=True)
            add(e["domain_hint"], "plano IA", nome=e["name"])
        raw_domains |= set(canon(e["domain_hint"])[0] for e in niche["plan"]["employers"])
    for sr in searches:
        for rr in sr["results"]:
            raw_domains.add(canon(rr["url"])[0])
            add(rr["url"], "busca web", search_url=rr["url"], query=sr["query"], relevante=result_relevant(rr, ctx.prof, stems))
    # palpites de slug custam 1 GET cada e nao entram no teto; plano IA e busca web (por prioridade) se intercalam ate o teto
    keep = list(order_slug) + list(order_learned)
    pl, se = list(order_plan), sorted(order_search, key=lambda k: -search_score(cands[k]))
    n = 0
    n_rk = sum(1 for k in order_plan + order_search if cands[k]["motivo"] == RANKING_EVITAR)  # fora de "apos politica"
    while taken + n < cap and (pl or se):
        for lst in (pl, se):
            if lst and taken + n < cap:
                k = lst.pop(0); n += 1
                if cands[k]["motivo"] == RANKING_EVITAR: cands[k]["ranking"]["ocupou_teto"] = True  # vaga do teto sem sondagem (4A)
                else: keep.append(k)
    for k in pl + se:
        if limit is None:
            if cands[k]["motivo"] != RANKING_EVITAR:
                cands[k]["status"], cands[k]["motivo"] = "ADIADO", f"limite de {MAX_CANDIDATES} candidatos sondados por nicho"
        else:
            del cands[k]
    for pos, k in enumerate(keep): cands[k]["posicao"] = len([x for x in cands.values() if x.get("posicao")]) + 1
    ctx.ev("E4", ("filtro e dedup (busca web basica, antes do plano)" if limit is not None else "filtro e dedup (plano)") if first
           else "filtro e dedup (plano + busca basica)" if use_plan else "filtro e dedup (busca web)", s, now(), True,
           f"{len(raw_domains)} dominios brutos, {len(order_plan) + len(order_search) + len(order_slug) + len(order_learned) - n_rk} apos politica, {len(keep)} a sondar, {dups} duplicados"
           + (f", {n_rk} da lista evitar do ranking na fila (ocupam o teto sem sondar)" if n_rk else ""))
    return cands, keep, {"dominios_brutos": len(raw_domains), "pos_filtro": len(order_plan) + len(order_search) + len(order_slug) + len(order_learned) - n_rk,
                         "duplicados": dups, "ignorados_politica": ignored, "ignorados_ranking": ign_rank}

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

SPA_MARK = re.compile(r"__NEXT_DATA__|__NUXT__|id=[\"'](?:root|app|__next|__nuxt)[\"']|ng-version|data-reactroot|<app-root|__INITIAL_STATE__", re.I)
EMBED_IGNORE = re.compile(r"youtube|youtu\.be|vimeo|google\.com/maps|maps\.google|facebook|instagram|googletagmanager|recaptcha", re.I)

GENERIC_LAST = re.compile(r"^(trabalhe-conosco|trabalhe-na-[a-z0-9-]+|vagas?-abertas?|nossas?-vagas|banco-de-talentos|politica[a-z0-9-]*|termos[a-z0-9-]*)$", re.I)

def detail_links(a, url):
    """Links para vagas individuais no mesmo host: caminho de vaga, profundidade >= a da pagina e ultimo segmento com
    digito ou hifen (slug), exceto nomes genericos de menu (trabalhe-conosco, vagas-abertas...)."""
    p = urlparse(url)
    host, depth = p.netloc.lower().removeprefix("www."), len([x for x in p.path.split("/") if x])
    out = []
    for _, h in a["links"]:
        q = urlparse(h)
        if q.netloc.lower().removeprefix("www.") != host or h.split("#")[0] == url.split("#")[0]: continue
        parts = [x for x in q.path.split("/") if x]
        if not parts or not JOB_PATH.search(q.path) or len(parts) < depth or GENERIC_LAST.match(parts[-1]): continue
        if (re.search(r"\d", parts[-1]) or "-" in parts[-1]) and h not in out:
            out.append(h)
    return out

def has_job_list_signal(a, url, text):
    """True se a pagina lista vagas individuais ou provavelmente monta a lista no navegador (JS/iframe): vale explorar mais.
    False = pagina estatica sem sinal de lista (tipico 'trabalhe conosco' com formulario/e-mail), onde explorar mais so gasta prazo."""
    if detail_links(a, url) or SPA_MARK.search(text): return True
    soup = a["soup"]
    if any(not EMBED_IGNORE.search(i["src"]) for i in soup.find_all("iframe", src=True)): return True
    for t in soup(["script", "style", "noscript"]): t.decompose()
    visible = soup.get_text(" ", strip=True)
    return len(visible) < 400 or bool(VAGAS_N.search(visible))

VAGAS_N = re.compile(r"\b[1-9]\d*\s+vagas?\b", re.I)
FEED_JOB = re.compile(r"vaga|job|carreir|estagi|oportunidade|seletiv")

def feed_jobby(items):
    """Itens do feed que parecem vaga. O feed so vira fonte se >= 2 itens e >= 30% deles parecerem vaga (feed de noticias da prefeitura nao)."""
    j = [i for i in items if JOB_PATH.search(urlparse(i["url"]).path) or FEED_JOB.search(norm(i["title"]))]
    return j if len(j) >= 2 and len(j) >= 0.3 * len(items) else []

ATS_HOST_GENERICO = {"www", "careers", "carreiras", "carreira", "vagas", "jobs", "trabalheconosco", "trabalhe-conosco", "oportunidades",
                     "rh", "talentos", "com", "br", "org", "net", "edu", "gov", "io", "app"}

def slug_parece_host(slug, host):
    """O slug do ATS lembra o nome do site (riachuelo.com.br -> riachuelo; direcional -> direcionalengenharia): o link e da propria
    empresa. Link de ATS de outra empresa numa pagina de lista (empregos.com.br -> riachuelo.inhire.app) nao parece (HANDOFF 6.6-9).
    Slug curto (2-3 letras: Workday 'cat' em caterpillar.com ou cat.com) so vale igual a um rotulo do host ou, com 3 letras, como
    inicio dele (rodada 2)."""
    s = re.sub(r"[^a-z0-9]", "", norm(str(slug).split("/")[0]))
    for l in host.lower().split(":")[0].split("."):
        n = re.sub(r"[^a-z0-9]", "", l)
        if l in ATS_HOST_GENERICO or not n: continue
        if len(s) < 4:
            if len(s) >= 2 and (n == s or (len(s) == 3 and n.startswith(s))): return True
            continue
        if len(n) < 4: continue
        if n in s or s in n or len(os.path.commonprefix([n, s])) >= 5: return True
    return False

def solides_uf(u):
    """Lista do portal Solides na cidade (/vagas/{termo}/{cidade}-{uf}) -> [a mesma lista na UF] (fallback quando a da cidade vem vazia)."""
    m = re.match(rf"^https://{re.escape(SOLIDES_PORTAL)}/vagas/([^/?#]+)/[a-z0-9-]+-([a-z]{{2}})/?$", u or "")
    return [f"https://{SOLIDES_PORTAL}/vagas/{m.group(1)}/{m.group(2).upper()}"] if m else []

def probe_deadline(ctx):
    """Prazo da sondagem: PROBE_LAT_K requisicoes na mediana de latencia medida (rede lenta = mais tempo), entre PROBE_DEADLINE e PROBE_DEADLINE_MAX."""
    ms = ctx.lat_med()
    return PROBE_DEADLINE if ms is None else round(min(PROBE_DEADLINE_MAX, max(PROBE_DEADLINE, PROBE_LAT_K * ms / 1000)), 1)

def probe(ctx, c):
    prazo = round(probe_deadline(ctx) * c.get("prazo_fator", 1.0), 1)
    s, dl, cnt = now(), ctx.at(prazo), Counter(PROBE_PAGE_BUDGET)
    x = {"prazo": prazo}
    c["prazo_e5"] = prazo
    c["url_inicial"] = c.get("result_url")  # a busca web pode trazer uma URL melhor depois que a sondagem comecou
    try:
        res = _probe(ctx, c, dl, cnt, x)
    except RobotsDisallow: res = ("REJEITADO", "robots", None, "Disallow para o nosso User-Agent")
    except Blocked as e: res = ("REJEITADO", "captcha/403", None, f"BLOQUEADO ({e}); nao contornado")
    except DnsError as e: res = ("REJEITADO", "dominio_inexistente", None, "dns: dominio nao resolve")
    except Gone as e: res = ("REJEITADO", "dominio_inexistente", None, str(e))
    except RobotsUnavailable as e: res = ("ADIADO", "robots inacessivel", None, str(e))
    except ForaDoAr as e: res = ("REJEITADO", "fora_do_ar", None, str(e)[:150])
    except FormatoMudou as e:
        res = (("REJEITADO", "ats_formato_mudou", None, str(e)[:150]) if ctx.alerta_formato(e, c["key"])
               else ("REJEITADO", "timeout", None, f"prazo de {prazo:.1f} s (pagina cortada pelo prazo)"))
    except DeadlineExceeded: res = ("REJEITADO", "timeout", None, f"prazo de {prazo:.1f} s")
    except ConnError as e: res = ("REJEITADO", "erro_conexao", None, str(e)[:100])
    except Exception as e: res = ("REJEITADO", "erro_interno", None, f"{type(e).__name__}: {str(e)[:100]}")
    c["status"], c["motivo"], c["estrategia"], c["detalhe"] = res
    c["_x"] = x
    if x.get("ats"): c["ats"], c["slug"] = x["ats"]
    for k_ in ("ats_sem_leitor", "ats_ignorado"):
        if x.get(k_) and c["status"] != "ACEITO": c[k_] = list(x[k_])
    if x.get("sinal"): c["promissora"] = True
    c["paginas_lidas"], c["requisicoes_e5"] = x.get("pages", 0), cnt.n
    if x.get("early") and c["status"] == "REJEITADO": c["desistencia_antecipada"] = True
    c["e5_start_s"], c["e5_end_s"] = ctx.rel(s), ctx.rel()
    ctx.ev("E5", c["key"], s, now(), c["status"] == "ACEITO",
           f"{c['status']} {c['estrategia'] or c['motivo'] or ''} ({cnt.n} pag.)".strip())
    return c

def _probe(ctx, c, dl, cnt, x):
    host, keyhost = c["host"], c["key"].split("/")[0]
    hosts = {keyhost, keyhost.removeprefix("www.")}
    if c.get("guess_gupy"):
        # palpite de slug: so aceita se a pagina de carreiras existir (um slug inexistente tambem resolve DNS e responde 404)
        r = http(ctx, f"https://{keyhost}/", stage="E5", deadline=dl, counter=cnt)
        x["pages"] = 1
        if r.status != 200: return ("REJEITADO", "slug_gupy_inexistente", None, f"HTTP {r.status} em {keyhost}")
    def aceita_ats(at, como):
        # InHire: a URL/link so diz o slug; o tenant e conferido no JSON publico (inexistente ou sem vagas = rejeitado; as vagas lidas
        # ficam para a coleta). API parada, lenta ou fora: aceita sem conferir, como antes (a coleta da o status)
        x["ats"] = at
        suf = f"{como}; " if como else ""
        if at[0] == "inhire":
            try: js = inhire_collect(ctx, at[1], c["key"], dl, stage="E5")
            except (Blocked, Skipped, DeadlineExceeded, ConnError, DnsError):
                return ("ACEITO", None, "ATS_API", f"ATS inhire slug {at[1]} ({suf}empresa nao conferida: API parada ou lenta)")
            if js is None: return ("REJEITADO", "slug_ats_inexistente", None, f"InHire: empresa '{at[1]}' inexistente (Tenant not found)")
            if not js: return ("REJEITADO", "ats_sem_vagas_abertas", None, f"InHire: empresa '{at[1]}' sem vagas publicadas agora")
            x["ats_jobs"] = js
            return ("ACEITO", None, "ATS_API", f"ATS inhire slug {at[1]} ({suf}{len(js)} vagas publicadas)")
        return ("ACEITO", None, "ATS_API", f"ATS {at[0]} slug {at[1]}" + (f" ({como})" if como else ""))
    # candidato que ja e um ATS (vindo da busca ou do plano) ou fonte aprendida cuja entrada e o ATS: detecta pela URL
    aprendida = "fonte aprendida" in c["origem"]
    url_ats = c.get("result_url") or ("https://" + c["key"] if aprendida else None)
    ats_entr = detect_ats(c["result_url"]) if c.get("entrada_aprendida") and c.get("result_url") else []
    if (url_ats and any(keyhost.endswith(d) for d in ATS_HOSTS_LEITOR)) or keyhost.endswith(".gupy.io") or (
            ats_entr and ats_entr[0][0] in ATS_SUPPORTED and any(urlparse(c["result_url"]).netloc.lower().endswith(d) for d in ATS_HOSTS_LEITOR)):
        ats = detect_ats(url_ats or "https://" + c["key"])
        if ats and ats[0][0] in ATS_SUPPORTED:
            if ats[0][0] == "gupy":
                x["ats"] = ats[0]
                ctx.robots_ok(f"https://{keyhost}/", dl, "E5")
            return aceita_ats(ats[0], "pela URL de entrada aprendida" if ats_entr else "pela URL")
    # o proprio host e de um ATS sem leitor (contego.vagas.solides.com.br, x.kenoby.com, x.workable.com): nada a ler (HANDOFF 6.6-9)
    own = detect_ats(f"https://{keyhost}/")
    if own and own[0][0] not in ATS_SUPPORTED:
        x["ats_sem_leitor"] = own[0]
        return ("REJEITADO", "ats_sem_leitor", None, f"o proprio host e do ATS {own[0][0]} (slug {own[0][1]}), sem leitor no prototipo")
    base = None
    st = {"robots": 0, "blocked": None, "timeout": False, "ld": [], "ats": [], "feeds": [], "links": [], "pages": 0,
          "sem_leitor": [], "ats_ignorado": []}
    st_lock = threading.Lock()
    first = c.get("result_url")
    tried_hosts = [host] if host.startswith("www.") else [host, "www." + host]
    if first:
        # com a URL da busca, o site base e o host dela (evita apex -> www: cada redirect custa uma requisicao inteira)
        fh = urlparse(first).netloc.lower().split(":")[0]
        if fh.removeprefix("www.") == host.removeprefix("www."): tried_hosts = [fh]
    home = None
    for h in tried_hosts:
        try:
            http_probe = http(ctx, f"https://{h}/", stage="E5", deadline=dl, counter=cnt) if not first else None
            if http_probe is not None and http_probe.status == 503 and pagina_fora_do_ar(503, http_probe.text):
                raise marcar_fora(ctx, http_probe.url, "HTTP 503 na home")
            home, base = http_probe, f"https://{h}"
            if home is not None and home.tr is not None: home.tr["como"] = "home do site"
            break
        except DnsError:
            if h == tried_hosts[-1]: raise
    seen, queue = set(), []
    base_home = f"{base}/"
    ex = ThreadPoolExecutor(max_workers=PROBE_BATCH + 1)
    why = {}  # URL -> por que a sondagem foi a ela (aparece no rastro)
    def sitemap_task():
        try:
            info = ctx.robots_info(base, dl, "E5")
            urls = sitemap_urls(ctx, base, dl, cnt, info)
            if urls:
                r = http(ctx, urls[0], stage="E5", deadline=dl, counter=cnt)
                if r.status == 200:
                    ld = page_jobs(BeautifulSoup(r.text, "lxml"), r.url)
                    if r.tr is not None: r.tr.update(como="vaga de amostra do sitemap", achou={"jsonld_vagas": len(ld), "urls_de_vaga_no_sitemap": len(urls)})
                    if ld: return urls, [ld_job(o, r.url, "", urlparse(r.url).netloc) for o in ld]
        except Exception:
            pass
        return None
    sm_fut = None
    def start_sitemap():
        nonlocal sm_fut
        if sm_fut is None: sm_fut = ex.submit(sitemap_task)
    def grab(u, first_page=False):
        try:
            r = http(ctx, u, stage="E5", deadline=dl, counter=cnt)
            if r.tr is not None and u in why: r.tr["como"] = why[u]
            if r.status == 503 and (first_page or u == base_home) and pagina_fora_do_ar(503, r.text):
                raise marcar_fora(ctx, r.url, f"HTTP 503 em {u}")
            return r
        except RobotsDisallow:
            with st_lock: st["robots"] += 1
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
    def follow(a, url):
        # ate 2 vagas individuais de amostra (onde costuma estar o JSON-LD) e ate 2 paginas de carreira
        dls = detail_links(a, url)[:2]
        rls = rank_links(a["links"], hosts)[:2]
        for l in dls: why.setdefault(l, "link de vaga individual (amostra)")
        for l in rls: why.setdefault(l, "link de carreiras/vagas")
        return [l for l in dls + rls if l not in seen]
    def take(resp, u, entrada=False):
        a = analyze(resp.url, resp.text)
        st["pages"] += 1
        x["pages"] = x.get("pages", 0) + 1
        dls = detail_links(a, resp.url)
        ti = a["soup"].title
        titulo = clean(ti.get_text(" "))[:80] if ti else ""
        if len(dls) >= 3 or VAGAS_N.search(titulo): x["sinal"] = True  # pagina com lista de vagas: fonte promissora se o prazo cortar
        if resp.tr is not None:
            resp.tr["achou"] = {"titulo": titulo, "jsonld_vagas": len(a["ld"]), "ats": a["ats"][0][0] if a["ats"] else None,
                                "feeds": len(a["feeds"]), "links_de_vaga": len(dls), "links": len(a["links"]),
                                "amostra": [short(clean(o.get("title") or o.get("name") or ""), 70) for o in a["ld"][:4]] or [h.rsplit("/", 1)[-1][:60] for h in dls[:3]]}
        # aviso de manutencao so vale na home / pagina de entrada ou no que foi redirecionado para a home (subpagina de carreiras
        # "em manutencao" de uma empresa e permanente: segue o fluxo antigo); quem decide e fora_check(), depois do lote inteiro
        if (entrada or urlparse(resp.url).path in ("", "/")) and not (a["ld"] or a["ats"] or dls) and "fora" not in st:
            h1 = a["soup"].find("h1") if not titulo else None
            aviso = titulo or (clean(h1.get_text(" "))[:80] if h1 else "")
            if titulo_fora_do_ar(aviso): st["fora"] = (resp.url, f"pagina '{aviso}' em {resp.url}")
        st["ld"] += [ld_job(o, resp.url, "", urlparse(resp.url).netloc) for o in a["ld"]]
        if a["ld"]:
            if len(a["ld"]) >= x.get("listing_n", 0):
                x["listing_url"], x["listing_n"] = resp.url, len(a["ld"])
                # portal Solides: os links /vagas/... sao o menu (todas, por UF, por area); as vagas ja vieram do initialData
                x["job_links"] = [h for t, h in a["links"] if JOB_PATH.search(urlparse(h).path) and h != resp.url
                                  and urlparse(h).netloc.lower().removeprefix("www.") in hosts
                                  and urlparse(h).netloc.lower().removeprefix("www.") != SOLIDES_PORTAL] + solides_paginas(a["soup"], resp.url)
        # HANDOFF 6.6-9: so ATS com leitor vira fonte; numa pagina com lista legivel (>= 2 vagas) a lista vence o link de ATS, e numa
        # pagina com sinal de lista (>= 3 links de vaga ou "N vagas" no titulo) o link so vale se o slug lembrar o site (senao e o
        # anuncio de outra empresa num agregador: empregos.com.br -> riachuelo.inhire.app). ATS sem leitor nao encerra a sondagem.
        lista_pg = len(a["ld"]) >= 2 or len(dls) >= 3 or bool(VAGAS_N.search(titulo))
        for at in a["ats"]:
            if at[0] not in ATS_SUPPORTED: st["sem_leitor"].append(at)
            elif len(a["ld"]) >= 2 or (lista_pg and not slug_parece_host(at[1], urlparse(resp.url).netloc)): st["ats_ignorado"].append(at)
            else: st["ats"].append(at)
        st["feeds"] += a["feeds"]
        return a
    def fora_check():
        if "fora" in st and not hit(): raise marcar_fora(ctx, *st["fora"])
    try:
        pages_done = 0
        if first and c.get("entrada_montada"):
            # lista montada: so a propria pagina, sem seguir redirect nem ir a home/sitemap. Redirect ou pagina sem vagas legiveis =
            # rejeicao da URL montada (reprobar() cai para a url_busca, se houver). Portal Solides: a lista da cidade vazia cai para a da UF
            why[first] = "URL de lista montada (termo da area + lugar do perfil)"
            falha = None
            for i, u in enumerate([first] + solides_uf(first)):
                if i: why[u] = f"lista do portal Solides na UF ({falha})"
                seen.add(u)
                r = http(ctx, u, stage="E5", deadline=dl, counter=cnt, follow=False)
                if r.tr is not None: r.tr["como"] = why[u]
                pages_done += 1
                if 300 <= r.status < 400:
                    falha = f"lista montada redirecionou (HTTP {r.status}) para {r.tr.get('para') if r.tr else '?'}"; continue
                if r.status == 503 and pagina_fora_do_ar(503, r.text): raise marcar_fora(ctx, r.url, f"HTTP 503 em {u}")
                if not (200 <= r.status < 300):
                    falha = f"lista montada deu HTTP {r.status}"; continue
                take(r, r.url, entrada=True)
                fora_check()
                falha = None if hit() else "lista montada sem vagas legiveis"
                if not falha: break
            if falha: return ("REJEITADO", "lista_montada_vazia", None, falha)
        elif first:
            # URL do resultado ja parece pagina de vagas: vai direto nela; senao busca ela e a home em paralelo
            direct = bool(JOB_PATH.search(urlparse(first).path))
            urls0 = [first] if direct else [first, base_home]
            seen.update(urls0)
            why[first] = "URL de entrada aprendida (deu vagas antes)" if c.get("entrada_aprendida") else "URL do resultado da busca"
            why[base_home] = "home do site"
            futs = [ex.submit(grab, u, u == first) for u in urls0]
            for f in futs:
                resp = f.result()
                pages_done += 1
                if resp is None or not (200 <= resp.status < 300): continue
                a = take(resp, resp.url, entrada=True)
                hosts.add(urlparse(resp.url).netloc.lower().removeprefix("www."))
                if direct and not hit() and not has_job_list_signal(a, resp.url, resp.text):
                    x["early"] = True  # pagina de vagas estatica e sem lista: so o sitemap ainda pode render
                    start_sitemap()
                elif st["pages"] <= 2:
                    queue += follow(a, resp.url)
            fora_check()
            if direct and not st["pages"] and not x.get("early"):
                queue.append(base_home); seen.add(base_home)  # a URL direta falhou: tenta so a home
        elif home is not None:
            seen.add(base_home)
            if home.status in (404, 410):
                raise Gone(f"http {home.status} na home")
            pages_done = 1
            if 200 <= home.status < 300:
                a = take(home, base, entrada=True)
                hosts.add(urlparse(home.url).netloc.lower().removeprefix("www."))
                queue = follow(a, home.url)
                fora_check()
        if not hit(): start_sitemap()
        guess_added = False
        while pages_done < PROBE_MAX_PAGES and not hit() and not x.get("early"):
            if not queue:
                if guess_added or st["pages"] > 1: break
                queue += [base + g for g in GUESS_PATHS]; guess_added = True
                for g in GUESS_PATHS: why[base + g] = "caminho comum (chute)"
            batch = []
            while queue and len(batch) < PROBE_BATCH:
                u = queue.pop(0)
                if u not in seen:
                    seen.add(u); batch.append(u)
            if not batch: continue
            sig = static_listing = False
            for u, resp in zip(batch, [f.result() for f in [ex.submit(grab, u) for u in batch]]):
                pages_done += 1
                if resp is None or not (200 <= resp.status < 300): continue
                a = take(resp, resp.url, entrada=u == base_home)
                hosts.add(urlparse(resp.url).netloc.lower().removeprefix("www."))
                if has_job_list_signal(a, resp.url, resp.text): sig = True
                elif JOB_PATH.search(urlparse(resp.url).path): static_listing = True
                if st["pages"] <= 2:
                    queue += follow(a, resp.url)
            fora_check()
            if static_listing and not sig and not hit():
                x["early"] = True
        if (x.get("listing_n") or 0) >= 2 and st["ld"]:
            # lista legivel (>= 2 vagas numa pagina) vence o link de ATS (HANDOFF 6.6-9)
            x["ld_jobs"] = st["ld"]
            return ("ACEITO", None, "JSON_LD", f"{len(st['ld'])} JobPosting em {x.get('listing_url')}")
        if st["ats"]:
            return aceita_ats(st["ats"][0], "")
        if st["ld"]:
            x["ld_jobs"] = st["ld"]
            return ("ACEITO", None, "JSON_LD", f"{len(st['ld'])} JobPosting em {x.get('listing_url')}")
        if st["pages"]:
            # o feed (1 requisicao) e lido antes de esperar o sitemap: a espera pelo sitemap lento consumia o prazo e o feed nem era tentado
            feed_ok = None
            feeds = [f for f in dict.fromkeys(st["feeds"]) if "comments" not in f.lower()]
            for fu in feeds[:1]:
                why[fu] = "feed RSS anunciado na pagina"
                r = grab(fu)
                if r and r.status == 200:
                    items = feed_items(r.text, fu)
                    jobby = feed_jobby(items)
                    if r.tr is not None: r.tr["achou"] = {"itens_no_feed": len(items), "itens_de_vaga": len(jobby), "amostra": [short(i["title"], 70) for i in items[:4]]}
                    if jobby: feed_ok = (items, jobby)
            if sm_fut is not None:
                try:
                    left = dl - now()
                    sm = sm_fut.result(timeout=max(0.1, min(EARLY_SITEMAP_WAIT, left) if (x.get("early") or feed_ok) else left))
                except Exception:
                    sm = None
                if sm:
                    urls, ld_jobs = sm
                    x["sitemap_urls"], x["ld_jobs"] = urls, ld_jobs
                    return ("ACEITO", None, "SITEMAP_JSON_LD", f"{len(urls)} URLs de vaga no sitemap; JobPosting verificado")
            if feed_ok:
                x["feed_items"] = feed_ok[1]
                return ("ACEITO", None, "FEED", f"feed com {len(feed_ok[0])} itens, {len(feed_ok[1])} com cara de vaga")
    except DeadlineExceeded:
        st["timeout"] = True
    finally:
        ex.shutdown(wait=False)
    if st["blocked"] and not st["pages"]:
        return ("REJEITADO", "captcha/403", None, f"BLOQUEADO ({st['blocked']}); nao contornado")
    if st["robots"] and not st["pages"]:
        return ("REJEITADO", "robots", None, "Disallow para o nosso User-Agent")
    if st["timeout"]:
        return ("REJEITADO", "timeout", None, f"prazo de {x['prazo']:.1f} s apos {st['pages']} pag.")
    ign = ""
    if st["ats_ignorado"]:
        x["ats_ignorado"] = st["ats_ignorado"][0]
        ign = f"; link de ATS {st['ats_ignorado'][0][0]} slug {st['ats_ignorado'][0][1]} ignorado (pagina de lista; slug nao lembra o site)"
    if st["sem_leitor"]:
        x["ats_sem_leitor"] = st["sem_leitor"][0]
        return ("REJEITADO", "ats_sem_leitor", None,
                f"{st['pages']} pag. lidas, sem JSON-LD/sitemap/feed; so aponta para o ATS {st['sem_leitor'][0][0]} (slug {st['sem_leitor'][0][1]}), sem leitor no prototipo{ign}")
    if x.get("early"):
        return ("REJEITADO", "sem_vagas_legiveis_por_maquina", None,
                f"desistencia antecipada: pagina de vagas estatica ({st['pages']} pag.) sem ATS/JSON-LD/feed, sem lista de vagas e sem sitemap de vagas; nao explorou outros caminhos{ign}")
    extra = f" ({st['robots']} pag. bloqueadas por robots)" if st["robots"] else ""
    return ("REJEITADO", "sem_vagas_legiveis_por_maquina", None, f"{st['pages']} pag. lidas, sem ATS/JSON-LD/sitemap/feed{extra}{ign}")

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

WORKDAY_QUERIES, WORKDAY_BUDGET = 3, 12.0  # buscas por termo (alem da busca/filtro por Brasil) e prazo proprio do E6 do Workday

def workday_queries(terms, term_tokens):
    """Ate 3 buscas curtas (2 palavras) para o searchText do Workday: a area do perfil primeiro, termos da IA depois."""
    out = []
    for raw in list(terms) or sorted(term_tokens, key=lambda t: -len(t)):
        ws = [w for w in re.findall(r"[a-z0-9]+", norm(raw)) if w not in STOP_TERM and len(w) > 1][:2]
        q = " ".join(ws)
        if q and q not in out and q not in GENERIC_TERM: out.append(q)
    return out[:WORKDAY_QUERIES]

def workday_brazil_id(j):
    """Id da faceta locationCountry = Brasil na resposta do Workday (a faceta pode estar aninhada em locationMainGroup)."""
    stack = list(j.get("facets") or [])
    while stack:
        f = stack.pop()
        if f.get("facetParameter") == "locationCountry":
            for v in f.get("values") or []:
                if norm(v.get("descriptor") or "") in ("brazil", "brasil") and v.get("id"): return v["id"]
        stack += [v for v in (f.get("values") or []) if isinstance(v, dict) and "values" in v]
    return None

def workday_collect(ctx, slug, src, dl, terms, term_tokens):
    """API publica cxs do Workday (a mesma que a propria pagina de carreiras usa): POST /wday/cxs/{tenant}/{site}/jobs.
    Filtra por Brasil (faceta locationCountry) quando existe; senao prioriza a busca 'brazil'. Buscas em paralelo respeitando
    1 req/s por host; erro em uma busca nao descarta as demais. Devolve (vagas, total, nota)."""
    tenant, wd, site = (slug.split("/") + ["", ""])[:3]
    base = f"https://{tenant}.{wd}.myworkdayjobs.com"
    if not wd: raise ConnError("workday sem host wdN na URL detectada")
    qs = workday_queries(terms, term_tokens) or [""]
    errors, excs, site_excs = [], [], []
    def search(q, site_, facets=None, offset=0, limit=20):
        body = json.dumps({"appliedFacets": facets or {}, "limit": limit, "offset": offset, "searchText": q})
        r = http(ctx, f"{base}/wday/cxs/{tenant}/{site_}/jobs", stage="E6", deadline=dl, method="POST", data=body,
                 headers={"Content-Type": "application/json", "Accept": "application/json"})
        if r.status != 200: raise ConnError(f"workday HTTP {r.status} em {tenant}/{site_} (site invalido?)")
        return json.loads(r.text)
    if site:
        first = search("", site, limit=1)
    else:
        # URL so com o tenant: os sites de carreiras aparecem como Sitemap no robots.txt; vale o que tiver mais vagas
        sms = ctx.robots_info(base, dl, "E6")["sitemaps"]
        cands = list(dict.fromkeys(m.group(1) for u in sms if (m := re.match(re.escape(base) + r"/([A-Za-z0-9_-]+)/", u, re.I))))[:3]
        def try_site(s_):
            try: return s_, search("", s_, limit=1)
            except Exception as e:
                errors.append(f"site {s_}: {type(e).__name__}"); site_excs.append(e); return s_, None
        if not cands: raise ConnError("site de carreiras do Workday nao identificado (sem Sitemap no robots.txt)")
        with ThreadPoolExecutor(len(cands)) as pool: probed = [t for t in pool.map(try_site, cands) if t[1] and (t[1].get("total") or 0)]
        if not probed:
            if site_excs and all(isinstance(e, DeadlineExceeded) for e in site_excs): raise site_excs[0]
            raise ConnError("site de carreiras do Workday nao identificado" + (f" ({'; '.join(errors)})" if errors else ""))
        site, first = max(probed, key=lambda t: t[1].get("total") or 0)
    br = workday_brazil_id(first)
    fac = {"locationCountry": [br]} if br else None
    def run(q, pages):
        out, total = [], 0
        for off in range(0, 20 * pages, 20):
            try: j = search(q, site, fac, off)
            except Exception as e:
                if off == 0: raise
                errors.append(f"pagina {off // 20 + 1}: {type(e).__name__}"); break
            out += j.get("jobPostings", []); total = max(total, j.get("total") or 0)
            if total <= off + 20: break
        return out, total
    # com a faceta: todas as vagas do Brasil (ate 2 paginas) + buscas por termo dentro do Brasil; sem ela: busca 'brazil' primeiro
    tasks = [("", 2)] if br else [("brazil", 1)]
    tasks += [(q, 1) for q in qs if q]
    with ThreadPoolExecutor(len(tasks)) as pool:
        futs = [pool.submit(run, q, p) for q, p in tasks]
    jobs, seen, total = [], set(), 0
    for i, f in enumerate(futs):
        try: got, tot = f.result()
        except Exception as e:
            errors.append(f"busca '{tasks[i][0]}': {type(e).__name__}"); excs.append(e); continue
        total = max(total, tot)
        for d in got:
            path = d.get("externalPath")
            if not d.get("title") or not path or path in seen: continue
            seen.add(path)
            loc = d.get("locationsText") or ""
            j = mkjob(d["title"], tenant, loc, f"{base}/{site}{path}", src,
                      " ".join(x for x in (d.get("timeType"), d.get("postedOn")) if x), remote_from_text(loc), new=True)
            if br or i == 0: j["br"] = True
            else: j["pais_incerto"] = True
            jobs.append(j)
    if not jobs and excs: raise excs[0]
    note = ("filtro Brasil por faceta" if br else "sem faceta de pais: vagas da busca 'brazil' priorizadas")
    if errors: note += f"; erros parciais: {'; '.join(errors[:3])}"
    return jobs, total, note

def pandape_collect(ctx, slug, src, dl):
    """Pagina de carreiras publica da Pandape ({slug}.pandape.infojobs.com.br): HTML renderizado no servidor, robots.txt libera /.
    O host {slug}.pandape.com.br redireciona (301) para este, com os mesmos cards (conferido ao vivo no item 6.6-11)."""
    base = f"https://{slug}.pandape.infojobs.com.br"
    r = http(ctx, base + "/", stage="E6", deadline=dl)
    if r.status != 200: raise ConnError(f"pandape HTTP {r.status} (slug invalido?)")
    jobs = []
    for a in BeautifulSoup(r.text, "lxml").select("a.card-vacancy[href]"):
        h = a.find(["h3", "h2"])
        title = (h.get("title") or h.get_text()) if h else ""
        det = [x for x in (clean(d.get_text(" ")) for d in a.select(".vacancy-detail .align-middle")) if x]
        # o local e o 1o detalhe "Cidade - UF"; vaga PCD traz "Pessoa com deficiência" antes dele
        loc = next((x for x in det if re.match(r"^(.*?)\s*[-/,]\s*([A-Z]{2})$", x)), det[0] if det else "")
        nd = norm(" ".join(det))
        remote = True if "remot" in nd or "home office" in nd else (False if re.search(r"presencial|hibrid", nd) else None)
        m = re.match(r"^(.*?)\s*[-/,]\s*([A-Z]{2})$", loc)
        jobs.append(mkjob(title, slug, loc, urljoin(r.url, a["href"]), src, " | ".join(x for x in det if x != loc), remote,
                          m.group(2) if m else None, m.group(1) if m else None, new=True))
    return jobs

INHIRE_API = "https://api.inhire.app/job-posts/public/pages"

def inhire_collect(ctx, slug, src, dl, stage="E6"):
    """InHire ({slug}.inhire.app, a pagina monta no navegador): 1 requisicao ao JSON publico que a propria pagina usa, com o
    cabecalho X-Tenant (decisao 1A do dono, HANDOFF 6.6-9). Empresa inexistente (404 'Tenant not found') = None (a sondagem
    rejeita como slug_ats_inexistente). No 1o 403/429 a API fica parada no run: a parada e checada no gancho pre_send do http(),
    depois da espera do rate_wait, entao nenhuma thread envia depois do 1o bloqueio (Skipped). Status fora de 200/404, JSON invalido,
    sem jobsPage ou itens sem displayName = FormatoMudou."""
    host = urlparse(INHIRE_API).netloc
    try:
        r = http(ctx, INHIRE_API, stage=stage, deadline=dl, headers={"X-Tenant": slug, "Accept": "application/json"},
                 pre_send=lambda: host not in ctx.parados)
    except Blocked as e:
        ctx.parados.setdefault(host, str(e))
        raise
    try: o = json.loads(r.text)
    except Exception: o = None
    if r.cortada: raise DeadlineExceeded("JSON do InHire cortado pelo prazo")
    if r.status == 404 and isinstance(o, dict) and re.search(r"tenant not found", str(o.get("message")), re.I):
        tnote(r, "JSON publico do InHire (empresa inexistente)", 0)
        return None
    if r.status != 200:
        raise FormatoMudou("inhire", INHIRE_API, f"HTTP {r.status} no JSON publico (X-Tenant {slug})", r.status, list(o) if isinstance(o, dict) else [])
    if not isinstance(o, dict) or not isinstance(o.get("jobsPage"), list):
        raise FormatoMudou("inhire", INHIRE_API, "resposta sem jobsPage (lista)" if isinstance(o, dict) else "JSON invalido", r.status,
                           list(o) if isinstance(o, dict) else [])
    jobs = []
    for v in o["jobsPage"]:
        if not isinstance(v, dict) or not v.get("displayName") or not v.get("jobId"): continue
        if v.get("status") and str(v["status"]).lower() != "published": continue
        partes = [p.strip() for p in str(v.get("location") or "").split(",") if p.strip()]
        pais = partes[-1].upper() if partes and len(partes[-1]) == 2 else None
        uf = partes[-2].upper() if len(partes) >= 2 and len(partes[-2]) == 2 else None
        city = partes[-3] if len(partes) >= 3 else None
        wt = str(v.get("workplaceType") or "").lower()
        rem = True if wt == "remote" else (False if wt in ("hybrid", "on-site", "onsite") else remote_from_text(v.get("location") or ""))
        j = mkjob(v["displayName"], o.get("tenantName") or slug, ", ".join(partes), f"https://{slug}.inhire.app/vagas/{v['jobId']}", src,
                  v.get("workplaceType") or "", rem, uf, city, new=True)
        if pais: j["br"] = pais == "BR"
        jobs.append(j)
    if o["jobsPage"] and not jobs and not any(isinstance(v, dict) and v.get("status") and str(v["status"]).lower() != "published" for v in o["jobsPage"]):
        raise FormatoMudou("inhire", INHIRE_API, f"{len(o['jobsPage'])} itens em jobsPage sem displayName/jobId", r.status,
                           list(o["jobsPage"][0]) if isinstance(o["jobsPage"][0], dict) else [])
    tnote(r, "coleta: JSON publico do InHire", len(jobs), [j["title"] for j in jobs])
    return jobs

LEVER_PAGE = 100  # vagas por requisicao na API do Lever (ciandt: 79 vagas = 1,5 MB, acima do teto de 1,5 MB do http())

def lever_collect(ctx, slug, src, dl, paginas=5):
    """API publica do Lever paginada (limit/skip), sem truncar a resposta. Remoto pelo workplaceType; Brasil pelo country.
    404 = slug invalido; outro status, JSON que nao e lista ou itens sem 'text' = FormatoMudou. No 1o 403/429 a API fica parada no
    run (gancho pre_send, como no InHire). Se uma pagina posterior estourar o prazo ou mudar de formato, a excecao leva as vagas
    das paginas ja lidas em `parciais` (a coleta as mantem)."""
    jobs, host = [], "api.lever.co"
    try:
        for pg in range(paginas):
            u = f"https://{host}/v0/postings/{slug}?mode=json&limit={LEVER_PAGE}&skip={pg * LEVER_PAGE}"
            try:
                r = http(ctx, u, stage="E6", deadline=dl, robots=False, max_bytes=8_000_000, pre_send=lambda: host not in ctx.parados)
            except Blocked as e:
                ctx.parados.setdefault(host, str(e))
                raise
            if r.status == 404 and pg == 0: raise ConnError("lever HTTP 404 (slug invalido?)")
            if r.status != 200: raise FormatoMudou("lever", u, f"HTTP {r.status} na API", r.status)
            if r.cortada: raise DeadlineExceeded("JSON do Lever cortado pelo prazo")
            try: data = json.loads(r.text)
            except Exception: raise FormatoMudou("lever", u, f"JSON invalido ({len(r.text)} bytes)", r.status)
            if not isinstance(data, list):
                raise FormatoMudou("lever", u, "resposta nao e lista", r.status, list(data) if isinstance(data, dict) else [])
            n0 = len(jobs)
            for d in data:
                if not isinstance(d, dict) or not d.get("text"): continue
                loc = (d.get("categories") or {}).get("location", "") or ""
                wt = str(d.get("workplaceType") or "").lower()
                rem = True if wt == "remote" else (False if wt in ("onsite", "on-site", "hybrid") else remote_from_text(loc))
                j = mkjob(d.get("text"), slug, loc, d.get("hostedUrl"), src, d.get("descriptionPlain") or "", rem, new=True)
                if d.get("country"): j["br"] = str(d["country"]).upper() == "BR"
                jobs.append(j)
            if data and len(jobs) == n0:
                raise FormatoMudou("lever", u, f"{len(data)} itens sem 'text'", r.status, list(data[0]) if isinstance(data[0], dict) else [])
            tnote(r, "coleta: API Lever", len(jobs) - n0, [j["title"] for j in jobs[n0:]])
            if len(data) < LEVER_PAGE: break
    except (DeadlineExceeded, FormatoMudou) as e:
        if jobs: e.parciais = jobs
        raise
    return jobs

LIST_PAGES = 3  # fonte de lista (bne, trabalhabrasil...): paginas seguintes lidas na fase 1 (~2 s cada a 1 req/s); o resto fica para a fase 2

def next_page(u, listing):
    """Numero da pagina se `u` e uma pagina seguinte da lista `listing` ('?Page=2', '?pagina=3', '/2/'); senao 0."""
    pu, pl = urlparse(u), urlparse(listing)
    if pu.netloc.lower().removeprefix("www.") != pl.netloc.lower().removeprefix("www."): return 0
    a, b = pu.path.rstrip("/"), pl.path.rstrip("/")
    if a == b:
        m = re.search(r"(?:^|&)(?:page|pagina|pag|p)=(\d+)", pu.query, re.I)
        return int(m.group(1)) if m else 0
    rest = a[len(b) + 1:] if a.startswith(b + "/") else ""
    return int(rest) if rest.isdigit() else 0

def collect(ctx, c, term_tokens, terms=()):
    s, dl = now(), ctx.at(COLLECT_BUDGET)
    x, jobs, status, detail, total = c.get("_x", {}), [], "OK", "", None
    est, host = c["estrategia"], c["host"]
    if est == "ATS_API" and (x.get("ats") or ("",))[0] == "workday": dl = ctx.at(WORKDAY_BUDGET)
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
                tnote(r, "coleta: API Greenhouse", len(jobs), [j["title"] for j in jobs])
            elif name == "lever":
                jobs = lever_collect(ctx, slug, src, dl)
                br = sum(1 for j in jobs if j.get("br"))
                detail = f"{len(jobs)} vagas ({br} no Brasil pelo country; {sum(1 for j in jobs if j['remote'])} remotas pelo workplaceType)"
            elif name == "ashby":
                r = http(ctx, f"https://api.ashbyhq.com/posting-api/job-board/{slug}", stage="E6", deadline=dl, robots=False)
                if r.status != 200: raise ConnError(f"ashby HTTP {r.status} (slug invalido?)")
                for d in json.loads(r.text).get("jobs", []):
                    loc = d.get("location") or ""
                    rem = True if d.get("isRemote") else remote_from_text(loc)
                    jobs.append(mkjob(d.get("title"), slug, loc, d.get("jobUrl"), src, d.get("descriptionPlain") or "", rem, new=True))
                tnote(r, "coleta: API Ashby", len(jobs), [j["title"] for j in jobs])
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
                tnote(r, "coleta: pagina de vagas da empresa na Gupy", len(jobs), [j["title"] for j in jobs])
                if not jobs:
                    status, detail = "LIMITACAO", "pagina Gupy da empresa sem __NEXT_DATA__ com vagas nem JSON-LD (lista carregada via JS); coletor nao cobre"
            elif name == "workday":
                jobs, total, note = workday_collect(ctx, slug, src, dl, terms, term_tokens)
                detail = f"{len(jobs)} vagas ({note}); {total} no maior resultado"
            elif name == "pandape":
                jobs = pandape_collect(ctx, slug, src, dl)
                if not jobs: status, detail = "VAZIO", "pagina Pandape sem cards de vaga"
            elif name == "inhire":
                pre = x.pop("ats_jobs", None)
                jobs = (pre if pre is not None else inhire_collect(ctx, slug, src, dl)) or []
                if not jobs: status, detail = "VAZIO", "InHire: empresa sem vagas publicadas ou inexistente (Tenant not found)"
            else:
                status, detail = "LIMITACAO", f"coletor para o ATS '{name}' nao implementado no prototipo ({'/'.join(ATS_SUPPORTED)})"
        elif est in ("JSON_LD", "SITEMAP_JSON_LD"):
            base_jobs = list(x.get("ld_jobs", []))
            for j in base_jobs: j["source"] = src
            jobs += base_jobs  # as vagas ja lidas na sondagem ficam mesmo se a leitura das paginas seguintes falhar
            seen_urls = {j["url"] for j in base_jobs}
            pool = x.get("job_links", []) if est == "JSON_LD" else x.get("sitemap_urls", [])
            pool = [u for u in dict.fromkeys(pool) if u not in seen_urls and u != x.get("listing_url")]
            if ctx.prof and ctx.prof.get("uf") and not ("REMOTO" in ctx.prof["modo"] and "PRESENCIAL" not in ctx.prof["modo"]):
                pool = [u for u in pool if not url_geo(u) or url_local(u, ctx.prof)]  # pagina/vaga de outra cidade nao vira compativel
            lista = est == "JSON_LD" and (x.get("listing_n") or 0) >= 2 and x.get("listing_url")
            if lista:
                # fonte de lista: primeiro as paginas seguintes da mesma lista; depois so paginas com palavra do termo (lista generica
                # 'vagas-em-go' ou de outra profissao fica fora)
                nxt = sorted((u for u in pool if next_page(u, lista)), key=lambda u: next_page(u, lista))
                pool = nxt + [u for u in pool if u not in nxt and tokens(urlparse(u).path) & term_tokens]
            else:
                pool.sort(key=lambda u: (not (ctx.prof and url_local(u, ctx.prof)), -len(tokens(urlparse(u).path) & term_tokens)))
            fetched = 0
            batch = pool[: max(0, LIST_PAGES if lista else COLLECT_PAGES - (1 if est == "SITEMAP_JSON_LD" else 0))]
            x["rest"] = pool[len(batch):]  # paginas de vaga nao lidas: a fase 2 continua daqui
            for i, u in enumerate(batch):
                try:
                    r = http(ctx, u, stage="E6", deadline=dl)
                except (RobotsDisallow, Blocked) as e:
                    detail += f"[{type(e).__name__}] "; continue
                except DeadlineExceeded:
                    x["rest"] = batch[i:] + x["rest"]; raise
                fetched += 1
                if r.status == 200:
                    lds = [ld_job(o, r.url, src, host) for o in page_jobs(BeautifulSoup(r.text, "lxml"), r.url)]
                    jobs += lds
                    tnote(r, "coleta: pagina seguinte da lista" if lista and next_page(u, lista) else "coleta: pagina de vaga", len(lds), [j["title"] for j in lds])
            detail += f"{fetched} paginas de vaga lidas"
            if not jobs: status = "VAZIO"
        elif est == "FEED":
            for i in x.get("feed_items", []):
                jobs.append(mkjob(i["title"], host, "", i["url"], src, i["snippet"], new=True))
    except DeadlineExceeded as e:
        jobs = jobs or list(getattr(e, "parciais", None) or [])
        status, detail = "TIMEOUT", f"orcamento de {COLLECT_BUDGET:.0f} s estourou ({len(jobs)} vagas parciais mantidas)"
    except FormatoMudou as e:
        jobs = jobs or list(getattr(e, "parciais", None) or [])
        if ctx.alerta_formato(e, c["key"]):
            status, detail = "FORMATO_MUDOU", f"ats_formato_mudou: {e} (HTTP {e.info['status']}; chaves {e.info['chaves'][:6]}); {len(jobs)} vagas parciais mantidas"
        else:
            status, detail = "TIMEOUT", f"pagina cortada pelo prazo ({len(jobs)} vagas parciais mantidas)"
    except Skipped:
        status, detail = "BLOQUEADO", "API do ATS parada neste run (1o 403/429 em outra fonte); nao contornado"
    except Blocked as e:
        status, detail = "BLOQUEADO", f"{e}; nao contornado"
    except RobotsDisallow:
        status, detail = "BLOQUEADO", "robots.txt proibe a pagina de coleta"
    except Exception as e:
        status, detail = "FALHA", f"{type(e).__name__}: {str(e)[:120]}"
    if status == "OK" and not jobs: status = "VAZIO"
    total = len(jobs)
    jobs = [j for j in jobs if j["title"]]
    fora_local = 0
    if est == "ATS_API" and (x.get("ats") or ("",))[0] in FILTRO_LOCAL_ATS and ctx.prof and ctx.prof.get("uf") \
            and not ("REMOTO" in ctx.prof["modo"] and "PRESENCIAL" not in ctx.prof["modo"]):
        # ATS de empresa grande (riachuelo.inhire.app: 737 vagas no Brasil todo; ambev.gupy.io: 49) com perfil presencial: vaga de
        # outro lugar nao vira compativel e so gastaria o teto do Jev (HANDOFF 6.6-9, rodada 2; Gupy por empresa no 6.6-10; Pandape,
        # Greenhouse, Workday e Ashby no 6.6-11). Vaga sem local fica (local_check None), e tambem a de local desconhecido (so pais,
        # "2 Locais", so "Pessoa com deficiência": local_desconhecido). O corte nao tira compativel (o local_ok vem do mesmo
        # local_check), mas a flexibilizacao (passo 3, outra localizacao) deixa de receber as vagas de outro local desses ATS.
        n0 = len(jobs)
        jobs = [j for j in jobs if local_desconhecido(j) or local_check(ctx.prof, j)[0] is not False]
        fora_local = n0 - len(jobs)
        if fora_local:
            detail = f"{detail + '; ' if detail else ''}{fora_local} vagas de outro local descartadas"
    # pagina grande (empresa inteira, portal): ficam primeiro as vagas do local do perfil e com palavras do termo no titulo
    loc_ok = (lambda j: local_check(ctx.prof, j)[0] is True) if ctx.prof else (lambda j: False)
    jobs.sort(key=lambda j: (not j.get("br"), not loc_ok(j), -len(tokens(j["title"]) & term_tokens)))
    jobs = jobs[:CADASTRO_VAGAS_MAX if "cadastro" in c["origem"] else JOBS_PER_SOURCE]
    c["e6"] = {"status": status, "detalhe": detail or f"{total} vagas", "total_na_fonte": total, "vagas": len(jobs),
               "start_s": ctx.rel(s), "end_s": ctx.rel()}
    if fora_local: c["e6"]["descartadas_local"] = fora_local
    ctx.ev("E6", c["key"], s, now(), status == "OK", f"{status}: {len(jobs)} vagas. {detail}".strip())
    return jobs

def collect_more(ctx, c, budget=None):
    """Fase 2: proximo lote de paginas de vaga de uma fonte JSON-LD/sitemap que ainda tinha paginas nao lidas (so as de vaga; nada de nova sondagem)."""
    s, dl = now(), ctx.at(min(FASE2_COLLECT_BUDGET, budget) if budget else FASE2_COLLECT_BUDGET)
    x = c.get("_x") or {}
    rest = x.get("rest") or []
    batch = rest[:COLLECT_PAGES]
    x["rest"] = rest[len(batch):]
    jobs, status, detail = [], "OK", ""
    for i, u in enumerate(batch):
        try:
            r = http(ctx, u, stage="E6", deadline=dl)
        except (RobotsDisallow, Blocked):
            continue
        except DeadlineExceeded:
            x["rest"] = batch[i:] + x["rest"]; status, detail = "TIMEOUT", "orcamento do lote estourou"; break
        except Exception as e:
            x["rest"] = batch[i + 1:] + x["rest"]; status, detail = "FALHA", f"{type(e).__name__}: {str(e)[:80]}"; break
        if r.status == 200:
            try: lds = [ld_job(o, r.url, c["key"], c["host"]) for o in page_jobs(BeautifulSoup(r.text, "lxml"), r.url)]
            except FormatoMudou as e:
                if ctx.alerta_formato(e, c["key"]): status, detail = "FORMATO_MUDOU", str(e)[:120]
                else: x["rest"] = batch[i:] + x["rest"]; status, detail = "TIMEOUT", "pagina cortada pelo prazo"
                break
            jobs += lds
            tnote(r, "fase 2: pagina de vaga", len(lds), [j["title"] for j in lds])
    jobs = [j for j in jobs if j["title"]]
    if c.get("e6"): c["e6"]["vagas"] += len(jobs)
    ctx.ev("E6", f"{c['key']} [fase 2]", s, now(), status == "OK", f"{status}: {len(jobs)} vagas de {len(batch)} paginas; {len(x['rest'])} paginas restantes. {detail}".strip())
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
OPENAI_PRICES = {"gpt-4o-mini": (0.15, 0.60), "gpt-4.1-mini": (0.40, 1.60), "gpt-4.1-nano": (0.10, 0.40),
                 "gpt-5-mini": (0.25, 2.00), "gpt-5-nano": (0.05, 0.40)}  # US$/1M tokens (entrada, saida); outros: --planner-preco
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
# O pais e variavel do perfil: os prompts abaixo recebem {pais} e nao citam nenhum pais fixo. Exemplos de areas nao testadas (TI, Direito).
PLAN_SYSTEM_PT = (
    "Voce e o planejador de fontes de um agregador de vagas de {pais}. Dado o perfil de um candidato, devolva um plano compacto "
    "para encontrar vagas dele. Regras: (1) terms_pt: de {n} a {m} termos (quantos termos bons e distintos voce conseguir; nao complete "
    "com termos fracos) de busca de vaga em portugues, com 1 a 3 palavras cada, que sejam "
    "sinonimos do cargo ou especialidades da profissao do perfil, em ordem decrescente de chance de existir vaga (os 4 primeiros: o "
    "titulo mais comum do cargo e as especialidades mais contratadas). O buscador exige TODAS as palavras "
    "do termo no titulo da vaga, entao use as palavras que "
    "aparecem de fato em titulos de vagas publicadas em {pais}. Cada termo deve trazer uma ESPECIALIDADE, subarea ou setor DIFERENTE da "
    "profissao (a segunda palavra nao pode se repetir entre termos), SEM a variacao de genero (-o/-a) e sem repetir em todos os termos "
    "a palavra do nome da area. Todo termo deve conter "
    "uma palavra que identifique a profissao ou uma especialidade tecnica dela: NUNCA use palavra de setor, local ou cargo que serviria "
    "para outras profissoes (ex.: 'empresa', 'industria', 'escritorio', 'consultor tecnico', 'gerente'); palavra de setor so vale se for "
    "exclusiva dessa profissao. Aplique o nivel do perfil: se for ESTAGIO, todo termo "
    "comeca com 'estagio'; se for TRAINEE, com 'trainee'; para os demais niveis NAO escreva o nivel (junior, pleno, senior). NUNCA "
    "use as palavras vagas, emprego, carreira, oportunidade, nem cidade ou modalidade (remoto, presencial), nem termo so com o nivel "
    "e uma palavra generica como 'engenharia' ou 'analista'. "
    "Pelo menos 2 dos termos devem ser so o nivel (se houver) mais UMA unica palavra de especialidade, a raiz mais curta e comum nos "
    "titulos reais (singular, sem composicao), pois o buscador exige todas as palavras e raizes curtas encontram mais vagas. "
    "Exemplo (abreviado, so 2 termos; area Tecnologia da Informacao, desenvolvimento de software; nivel ESTAGIO): terms_pt = ['estagio desenvolvedor', "
    "'estagio backend']. Exemplo (area Direito; nivel PLENO): terms_pt = ['advogado trabalhista', 'advogado tributario']. "
    "(2) terms_en: 2 termos em ingles. (3) web_queries: 3 consultas de busca na web para achar portais de vagas e paginas de carreira "
    "desse nicho e da regiao. (4) employers: 5 a 6 empregadores que realmente contratam essa profissao nessa regiao ou remoto; "
    "name = nome oficial e domain_hint = dominio principal, SOMENTE se tiver certeza de que existe; nao invente nem inclua empresas de "
    "outra area. (5) familias_adjacentes e source_types: listas curtas. Nao inclua Indeed, LinkedIn, Glassdoor nem outros agregadores generalistas. "
    "Responda apenas com o JSON do esquema.")
PLAN_SYSTEM_EN = (
    "You are the source planner of a job aggregator for {pais}. Given a candidate profile, return a compact plan to find jobs for them. "
    "    Rules: (1) terms_pt (the field name is kept for compatibility; it holds the local-language search terms): from {n} to {m} short "
        "job-search terms (as many good, distinct terms as you can; do not pad with weak ones) of 1 to 3 words each, in the language used in job postings in {pais} (English if unsure), that are synonyms of the job title "
    "or specialties of the profile's profession, in decreasing order of how likely a vacancy exists (the first 4: the most common job "
    "title and the most hired specialties). "
    "The search engine requires ALL words of a term in the job title, so use words that really appear in published "
    "job titles in {pais}. Each term must carry a DIFFERENT specialty, subfield or sector of the profession (the second word must not "
    "repeat across terms), WITHOUT gender variants and without repeating the area-name word in every term. "
    "Every term must contain a word that identifies the profession or a technical specialty of it: NEVER use a "
    "sector, place or job-rank word that would fit other professions (e.g. 'company', 'industry', 'office', 'technical consultant', "
    "'manager'); a sector word is only valid if it is exclusive to this profession. Apply the profile level: "
    "if it is ESTAGIO (internship), every term includes the local word for internship ('intern' or 'internship' in English); if it is "
    "TRAINEE, 'trainee' or 'graduate'; for other levels do NOT write the level (junior, mid, senior). NEVER use the words jobs, "
    "vacancies, careers, openings, nor city or work-mode words (remote, onsite), nor a term made only of the level and a generic word "
    "such as 'engineering' or 'analyst'. "
    "At least 2 of the terms must be only the level word (if any) plus ONE single specialty word, the shortest and most common root in real "
    "job titles (singular, not compound), because the search engine requires all words and short roots find more jobs. "
    "Example (shortened, only 2 terms; area Information Technology, software development; level ESTAGIO): terms_pt = ['software developer intern', "
    "'backend intern']. Example (area Law; level PLENO): terms_pt = ['litigation attorney', 'tax lawyer']. "
    "(2) terms_en: 2 English terms. (3) web_queries: 3 web search queries (in the local language) to find job boards and career pages "
    "for this niche and region. (4) employers: 5 to 6 employers that really hire this profession in this region or remotely; "
    "name = official name and domain_hint = main domain, ONLY if you are sure it exists; do not invent companies or include other fields. "
    "(5) familias_adjacentes and source_types: short lists. Do not include Indeed, LinkedIn, Glassdoor or similar aggregators. "
    "Reply only with the JSON of the schema.")

def plan_system(prof, enough=False, slots=SYN_ENOUGH):
    """Prompt do E2 montado por template: portugues quando o pais do perfil e o Brasil, ingles nos demais.
    enough=True (banco de sinonimos completo): remove a regra (1) e o modelo nao gera termos."""
    br = is_br(prof)
    s = PLAN_SYSTEM_PT if br else PLAN_SYSTEM_EN
    if enough:
        a, b = s.index("(1) terms_pt"), s.index("(2) terms_en")
        skip = ("(1) NAO gere terms_pt: os termos ja estao completos e nao fazem parte da resposta. " if br else
                "(1) Do NOT generate terms_pt: the terms are already complete and are not part of the answer. ")
        s = s[:a] + skip + s[b:]
    lo = min(SYN_MIN, slots)
    return s.replace("{pais}", profile_country(prof)[0]).replace("{n}", str(lo)).replace("{m}", str(max(slots, lo)))

def plan_user(prof, known=()):
    pais, code = profile_country(prof)
    known = [t for t in known if t]
    if is_br(prof):
        s = (f"Perfil: area {prof['area']}; nivel {prof.get('nivel') or 'nao se aplica (sem senioridade; nao escreva nivel nos termos)'}; modo de trabalho {prof['modo']}; "
             f"local {prof['local']}; UF {prof.get('uf') or 'n/a'}; pais {pais}.")
        if known:
            s += (f" Termos JA CONHECIDOS (NAO repita nem use variacoes deles; gere termos NOVOS, de outras especialidades; no maximo {max(SYN_ENOUGH - len(known), 1)}): "
                  + "; ".join(known) + ".")
        return s
    s = (f"Profile: area {prof['area']}; level {prof.get('nivel') or 'not applicable (no seniority level; do not write a level in the terms)'}; work mode {prof['modo']}; location {prof['local']}; "
         f"country {pais}{' (' + code + ')' if code else ''}.")
    if known:
        s += (f" ALREADY KNOWN terms (do NOT repeat them or use variations of them; generate NEW terms from other specialties; at most {max(SYN_ENOUGH - len(known), 1)}): "
              + "; ".join(known) + ".")
    return s

def plan_schema(enough=False):
    if not enough: return PLAN_SCHEMA
    sch = json.loads(json.dumps(PLAN_SCHEMA))
    sch["properties"].pop("terms_pt"); sch["required"].remove("terms_pt")
    return sch

def plan_request(prof, known=()):
    """(system, user, schema, enough) do E2 para o perfil e o banco de sinonimos atual (known = [(termo, relevantes)])."""
    enough = len(known) >= SYN_ENOUGH
    return plan_system(prof, enough, SYN_ENOUGH - len(known)), plan_user(prof, [] if enough else [t for t, _ in known]), plan_schema(enough), enough

class Planner:
    """E2 real: pede a um LLM da OpenAI o plano de fontes para o perfil. Registra tokens, custo e tempo."""
    def __init__(self, model, price=None):
        self.model, self.key = model, read_key("OPENAI_API_KEY")
        self.http = requests.Session()
        self.price = price or OPENAI_PRICES.get(model)
        # modelos de raciocinio (gpt-5*, o*): sem raciocinio longo (reasoning_effort baixo) e mais tokens, pois o raciocinio conta na saida
        self.reasoning = model.startswith(("gpt-5", "o1", "o3", "o4"))
        if not self.price: print(f"aviso: preco de {model} desconhecido; custo E2 sera 0 (use --planner-preco ENTRADA,SAIDA)", flush=True)
    def plan(self, prof, known=()):
        system, user, schema, _ = plan_request(prof, known)
        body = {"model": self.model, "max_completion_tokens": 4000 if self.reasoning else 900,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "response_format": {"type": "json_schema", "json_schema": {"name": "plano", "strict": True, "schema": schema}}}
        if self.reasoning: body["reasoning_effort"] = "minimal" if self.model.startswith("gpt-5") else "low"
        for attempt in range(3):
            r = self.http.post(OPENAI_URL, json=body, timeout=90 if self.reasoning else 45, headers={"Authorization": "Bearer " + self.key})
            if r.status_code == 200:
                j = r.json()
                plan = json.loads(j["choices"][0]["message"]["content"])
                u = j.get("usage", {})
                pin, pout = self.price or (0, 0)
                usd = u.get("prompt_tokens", 0) * pin / 1e6 + u.get("completion_tokens", 0) * pout / 1e6
                return plan, {"tokens_in": u.get("prompt_tokens", 0), "tokens_out": u.get("completion_tokens", 0), "usd": round(usd, 6),
                              "servidor_ms": r.headers.get("openai-processing-ms"), "tentativas": attempt + 1}
            if r.status_code in (429, 500, 502, 503):
                time.sleep(min(10.0, float(r.headers.get("retry-after", 2 ** attempt)))); continue
            raise ConnError(f"OpenAI HTTP {r.status_code}: {r.text[:150].replace(self.key, '***')}")
        raise ConnError("OpenAI falhou apos tentativas")

FIT_Q = {"fit": {"type": "noul", "instructions":
         "Does this job posting suit the candidate profile (professional area and seniority level)? "
         "If the job belongs to a different professional area than the profile, it does not fit."}}

class E7Stream:
    """E7 em fluxo: cada lote de vagas (Gupy, cada fonte do E6) e deduplicado e classificado assim que chega,
    sem esperar as demais fontes."""
    def __init__(self, ctx, prof, jev):
        self.ctx, self.prof, self.jev = ctx, prof, jev
        self.syn, self.syn_ready = [], threading.Event()
        self.seen, self.seen2, self.seen3, self.uniq, self.futs, self.sel = set(), set(), {}, [], [], 0
        self.duplicadas = 0
        self.dup_src = {}  # vagas repetidas por fonte (a 1a que chega fica com a vaga): fonte com repetidas nao e "seca"
        self.cap, self.area_tokens = MAX_JOBS_E7, None  # fase 2: area_tokens = radicais da area; titulo sem nenhum nao gasta Jev
        self.area_st = area_stems(tokens(prof["area"]))  # ate o plano chegar, so a area do perfil; depois set_area acrescenta os termos do plano
        self.backlog = []  # teto global; excedentes de semente tambem ficam aqui, mas nao voltam na fase 2
        self.semente_sources, self.semente_jev_count = set(), {}
        # o limite por fonte e o filtro de titulo valem para as sementes (prioridade por area) e para o cadastro (6.6-11 Fase B); o cadastro
        # usa o V2 estrito quando nenhum filtro foi pedido (so as fontes de origem cadastro; as sementes seguem --semente-filtro-titulo)
        self.semente_jev_max = SEMENTE_JEV_MAX if (USE_PRIORIDADE_AREA or USE_CADASTRO) else None
        self.semente_filtro_titulo = SEMENTE_FILTRO_TITULO if (USE_PRIORIDADE_AREA or USE_CADASTRO) else None
        self.cadastro_sources = set()
        self.semente_admitidas = set()
        self.semente_teto = 0
        self.on_fit = None  # chamado com a vaga ao fim de cada classificacao (fecha a fase 1 quando a meta e batida)
        # C (HANDOFF 6.6-12): fila global por prioridade (_chave) e troca no teto: vaga melhor que chega com o teto cheio tira a pior que
        # ainda nao comecou. --sem-fila-jev volta ao FIFO por lote e ao teto por ordem de chegada
        self.fila = JEV_FILA
        self.pend, self.trocas = {}, 0  # pend: id(vaga) -> (chave, future, vaga), so as que ainda nao comecaram a classificacao
        self.lock, self.pool = threading.Lock(), (PrioPool(JEV_PAR) if self.fila else ThreadPoolExecutor(JEV_PAR))

    def set_area(self, term_tokens):
        with self.lock: self.area_st = self.area_st | area_stems(term_tokens)

    def set_sementes(self, sources, cadastro=()):
        with self.lock:
            self.cadastro_sources = set(cadastro)
            self.semente_sources = set(sources) | self.cadastro_sources

    def _filtro_fonte(self, source):
        """Filtro de titulo da fonte: o do experimento; a fonte do cadastro usa o V2 estrito quando nenhum foi pedido."""
        if source in self.cadastro_sources: return self.semente_filtro_titulo or "estrito"
        return self.semente_filtro_titulo

    def set_synonyms(self, terms):
        """Sinonimos do plano (sem a palavra do nivel) que o Jev aceita como a MESMA area; libera a classificacao."""
        area, out = norm(self.prof["area"]), []
        for t in terms:
            c = " ".join(w for w in t.split() if norm(w) not in LEVEL_WORDS | {"intern", "internship", "graduate"})
            if c and norm(c) != area and c not in out: out.append(c)
        self.syn = out[:SYN_ENOUGH]
        self.syn_ready.set()

    def pdesc_for(self, syn, nivel=None, areas=None):
        p = self.prof
        area = p["area"] if not areas else f"{p['area']} or a closely related area ({'; '.join(areas)})"
        # perfil sem nivel (nao qualificados, professor): o Jev nao deve penalizar titulo junior/senior
        lvl = nivel or p.get("nivel") or "not applicable (no seniority requirement; any seniority is acceptable)"
        s = f"Candidate profile: area {area}; level {lvl}; work mode {p['modo']}; location {p['local']}."
        if syn:
            s += f" Equivalent job titles and specialties of the same professional area (they also fit): {'; '.join(syn)}."
        return s

    @property
    def pdesc(self):
        return self.pdesc_for(self.syn)

    def add(self, jobs):
        with self.lock:
            fresh = []
            for j in jobs:
                j["local_ok"], j["city_match"] = local_check(self.prof, j)
                if is_talent_pool(j["title"]): j["tipo"] = "banco_de_talentos"
                k = (j["url"] or "").split("?")[0] or (norm(j["title"]) + "|" + norm(j["company"]))
                k2 = norm(j["title"]) + "|" + norm(j["company"]) + "|" + norm(j["location"])
                if k in self.seen or k2 in self.seen2:
                    self.dup_src[j.get("source")] = self.dup_src.get(j.get("source"), 0) + 1; continue
                # mesma vaga publicada em duas fontes (portal e pagina da empresa): mesmo titulo, mesma cidade e empresa com palavra em comum
                city = norm(j.get("city") or (j["location"] or "").split(",")[0].split(" - ")[0])
                k3, ck = norm(j["title"]) + "|" + city, company_key(j["company"])
                if city and ck and any(same_company(ck, o) for o in self.seen3.get(k3, [])):
                    j["duplicada_de"] = k3; self.duplicadas += 1
                    self.dup_src[j.get("source")] = self.dup_src.get(j.get("source"), 0) + 1; continue
                self.seen.add(k); self.seen2.add(k2)
                if city and ck: self.seen3.setdefault(k3, []).append(ck)
                fresh.append(j)
            self.uniq += fresh
            for j in fresh: j["titulo_area"] = area_hit(j["title"], self.area_st)
            # na fila do Jev, primeiro o que pode virar compativel (local ok e titulo da area), depois fonte nova
            fresh.sort(key=lambda j: (j.get("tipo") == "banco_de_talentos", j.get("local_ok") is not True, not j["titulo_area"],
                                      not j["new_source"], j.get("rank", 0)))
            for j in fresh:
                why = pre_filtro(self.prof, j)
                if not why and self.area_tokens is not None and not area_hit(j["title"], self.area_tokens):
                    why = "fase 2: titulo sem palavra da area"
                # fase 1: vaga sem a palavra da area e fora do local (ou local desconhecido) nao vira compativel e enchia o teto
                # (pagina inteira de empresa grande: ambev.gupy.io, grupogr...); no lote v8.6 nenhuma compativel caia aqui
                if not why and self.area_tokens is None and not j["titulo_area"] and j.get("local_ok") is not True:
                    why = "fase 1: titulo sem palavra da area e local incompativel ou desconhecido"
                if why:
                    j["pre_filtrada"] = why; continue
                source = j.get("source")
                if self.semente_jev_max and source in self.semente_sources:
                    usados = self.semente_jev_count.get(source, 0)
                    if usados >= self.semente_jev_max:
                        j["nao_classificada"] = "teto_semente"
                        j["bloqueada_fase2"] = True
                        self.backlog.append(j)
                        self.semente_teto += 1
                        continue
                    filtro = self._filtro_fonte(source)
                    if (filtro and self.area_tokens is None and not j["titulo_area"]
                            and not (filtro == "genericos"
                                     and tokens(j["title"]) & SEMENTE_TITULOS_GENERICOS)):
                        j["nao_classificada"] = "filtro_titulo_semente"
                        self.backlog.append(j)
                        continue
                if self.sel >= self.cap:
                    if not (self.fila and self._trocar(j)):
                        j["nao_classificada"] = "teto"; self.backlog.append(j)
                        continue
                else:
                    self.sel += 1
                    self._submeter(j)
                if self.semente_jev_max and source in self.semente_sources:
                    self.semente_jev_count[source] = self.semente_jev_count.get(source, 0) + 1
                    if self._filtro_fonte(source):
                        self.semente_admitidas.add(id(j))

    @staticmethod
    def _chave(j):
        """Prioridade no Jev (menor primeiro), a mesma do sort por lote: o que pode virar compativel antes; global, o rank intercala as fontes."""
        return (j.get("tipo") == "banco_de_talentos", j.get("local_ok") is not True, not j.get("titulo_area"),
                not j.get("new_source"), j.get("rank", 0))

    def _submeter(self, j):
        """Chamar com self.lock."""
        if self.fila:
            k = self._chave(j)
            f = self.pool.submit(k, self._one_pend, j)
            self.pend[id(j)] = (k, f, j)
        else:
            f = self.pool.submit(self._one, j)
        self.futs.append(f)

    def _trocar(self, j):
        """Teto cheio: troca a pior vaga pendente (que ainda nao comecou) por j, se j tiver prioridade melhor. Chamar com self.lock.
        Future.cancel() devolve False se a vaga ja comecou: essa nao e trocada (tenta a proxima pior).
        Pior = maior (chave, ordem de chegada): no empate de chave sai a que chegou por ultimo, a mesma que o heap do PrioPool rodaria
        por ultimo (o pend e um dict, entao a ordem de insercao e a ordem de submissao)."""
        k = self._chave(j)
        for _, (kp, f, jp) in sorted(enumerate(self.pend.values()), key=lambda x: (x[1][0], x[0]), reverse=True):
            if not k < kp: return False
            if f.cancel():
                del self.pend[id(jp)]
                jp["nao_classificada"], jp["trocada_por_prioridade"] = "teto", True
                self.backlog.append(jp)
                self.trocas += 1
                self._submeter(j)
                return True
        return False

    def _one_pend(self, j):
        with self.lock: self.pend.pop(id(j), None)  # comecou: nao pode mais ser trocada
        self._one(j)

    def requeue(self):
        """Fase 2: classifica primeiro as vagas que o teto da fase 1 deixou sem nota (local ok e titulo da area primeiro).
        Devolve quantas entraram na fila do Jev."""
        with self.lock:
            bl = sorted(self.backlog, key=lambda j: (j.get("local_ok") is not True, not j.get("titulo_area"), j.get("rank", 0)))
            self.backlog, n = [], 0
            for j in bl:
                if j.get("bloqueada_fase2"):
                    self.backlog.append(j); continue
                filtrada_semente = j.get("nao_classificada") == "filtro_titulo_semente"
                if self.sel >= self.cap or (not filtrada_semente and self.area_tokens is not None
                                            and not area_hit(j["title"], self.area_tokens)):
                    self.backlog.append(j); continue
                source = j.get("source")
                nova_semente = (self._filtro_fonte(source) and source in self.semente_sources
                                and id(j) not in self.semente_admitidas)
                if nova_semente and self.semente_jev_count.get(source, 0) >= self.semente_jev_max:
                    j["nao_classificada"] = "teto_semente"
                    j["bloqueada_fase2"] = True
                    self.semente_teto += 1
                    self.backlog.append(j); continue
                j.pop("nao_classificada", None); j["fila_fase1"] = True
                self.sel += 1; n += 1
                self._submeter(j)
                if nova_semente:
                    self.semente_jev_count[source] = self.semente_jev_count.get(source, 0) + 1
                    self.semente_admitidas.add(id(j))
            return n

    def _fit(self, desc, j):
        state = (f"{desc} Job posting: title: {j['title']}; company: {j['company']}; location: {j['location'] or 'n/a'}; "
                 f"excerpt: {j['snippet'] or 'n/a'}")
        return round(float(self.jev.ask(state, FIT_Q)["fit"]["noul"]), 4)

    def _one(self, j):
        ctx, s = self.ctx, now()
        try:
            # o perfil original sempre classifica; os sinonimos so ACRESCENTAM: 2a chamada se nao deu relevante, fit final = maximo
            j["fit"] = self._fit(self.pdesc_for(()), j)
            # a 2a chamada so vale para vagas que ficaram no meio (< 0,2 e claramente de outra area): evita dobrar as chamadas e o tempo
            if SYN_FIT_2A and SYN_FIT_MIN <= j["fit"] < 0.7:
                self.syn_ready.wait(SYN_WAIT_S)
                try:
                    if not self.syn: raise LookupError
                    f2 = self._fit(self.pdesc_for(self.syn), j)
                    j["fit_sinonimo"] = f2
                    if f2 > j["fit"]: j["fit"], j["via_sinonimo"] = f2, True
                except JevBudget as e: j["erro_2a"] = str(e)
                except Exception: pass  # falha na 2a chamada mantem o fit do perfil original
            if j["fit"] > TIER_CAP and abaixo_do_patamar(self.prof, j):
                j["fit_antes_patamar"], j["fit"] = j["fit"], TIER_CAP  # cargo tecnico/auxiliar para perfil de nivel superior: no maximo borderline
            ctx.ev("E7", short(j["title"], 50), s, now(), True, f"fit {j['fit']:.2f}" + (" (via sinonimos)" if j.get("via_sinonimo") else "")
                   + (f" (limitado: patamar tecnico, era {j['fit_antes_patamar']:.2f})" if "fit_antes_patamar" in j else ""))
        except JevBudget as e:
            j["fit"] = None; j["erro"] = str(e)
            ctx.ev("E7", short(j["title"], 50), s, now(), False, str(e))
        except Exception as e:
            j["fit"] = None; j["erro"] = str(e)[:100]
            ctx.ev("E7", short(j["title"], 50), s, now(), False, f"{type(e).__name__}: {str(e)[:80]}")
        j["e7_start_s"], j["e7_end_s"] = ctx.rel(s), ctx.rel()
        if self.on_fit:
            try: self.on_fit(j)
            except Exception: pass

    def drain(self):
        """Espera todas as classificacoes pendentes (inclusive as que chegarem enquanto espera), sem encerrar o pool."""
        while True:
            with self.lock:
                # trocadas no teto (C): o future cancelado nao roda; sai da lista aqui e no fim (troca durante o wait abaixo)
                self.futs = [f for f in self.futs if not f.cancelled()]
                futs = list(self.futs)
            wait(futs)
            with self.lock:
                if all(f.done() for f in self.futs):
                    self.futs = [f for f in self.futs if not f.cancelled()]
                    return

    def finish(self):
        self.drain()
        self.pool.shutdown()
        return self.uniq, self.sel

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

def baseline_queries(prof):
    """Buscas web que nao dependem do planejador (E2); saem em t=0, junto com a Gupy."""
    area, cid = prof["area"], prof.get("cidade") or ""
    nivel = NIVEL_PT.get(prof.get("nivel"), "")
    pais = profile_country(prof)[0]
    if not is_br(prof):
        return [" ".join(x for x in ("jobs", area, cid or pais) if x), f"careers {area} {cid or pais}".strip()]
    return [" ".join(x for x in ("vagas", nivel, area, cid) if x), f"trabalhe conosco {area} {cid or pais}".strip()]

def meta_count(uniq):
    """Vagas relevantes (fit >= 0,7) com local/modo compativel; banco de talentos nao conta."""
    return sum(1 for j in list(uniq) if (j.get("fit") or 0) >= 0.7 and j.get("tipo") != "banco_de_talentos" and j.get("local_ok") is True)

def top_up(ctx, prof, stream, jev, cands, seen, term_tokens, meta=None):
    """Fase 2 (depois da 1a entrega): se faltam relevantes compativeis para a meta, pagina as fontes que JA entregaram vaga relevante
    (proximas paginas da Gupy e proximo lote de paginas das fontes que ficaram com paginas por ler) e classifica so o que tem palavra da
    area no titulo. Para por meta, tempo (FASE2_S), custo do Jev (FASE2_USD), limite de vagas (FASE2_JOBS) ou falta de paginas
    (ate FASE2_LOTES lotes por fonte). Devolve (resumo, vagas novas)."""
    meta = META_COMPATIVEIS if meta is None else meta
    s0, tok0, sel0, n0, c0, tr0 = now(), jev.tokens, stream.sel, len(stream.uniq), meta_count(stream.uniq), stream.trocas
    stream.area_tokens = area_stems(term_tokens)
    stream.cap = stream.sel + FASE2_JOBS
    st = {"executada": True, "meta": meta, "rodadas": 0, "paginas_gupy": 0, "lotes_fontes": 0, "parou_por": "sem_mais_paginas"}
    st["fila_fase1"] = stream.requeue()  # vagas ja coletadas que o teto da fase 1 deixou sem nota: nao custam requisicao
    if st["fila_fase1"]: stream.drain()
    batches, new_jobs = {}, []
    def rel(pred):
        return sum(1 for j in list(stream.uniq) if (j.get("fit") or 0) >= 0.7 and j.get("tipo") != "banco_de_talentos" and pred(j))
    def gupy_task(k, q):
        jobs = []
        n_pag = 2 if FASE2_S - (now() - s0) > 15 else 1  # perto do limite de tempo, 1 pagina por vez
        total = gupy_search(ctx, prof, q["term"], q["remote"], seen, jobs, q["national"], q["intern"], pages=range(q["next"], q["next"] + n_pag))
        if total < 0: batches[k] = FASE2_LOTES
        return jobs
    while True:
        if meta_count(stream.uniq) >= meta: st["parou_por"] = "meta"; break
        if now() - s0 >= FASE2_S - 3: st["parou_por"] = "tempo"; break
        if (jev.tokens - tok0) * JEV_PRICE / 1e6 >= FASE2_USD: st["parou_por"] = "custo"; break
        if stream.sel >= stream.cap: st["parou_por"] = "limite_vagas"; break
        tasks = []
        for k, q in list(ctx.gupy_queries.items()):
            f_ = lambda j, q=q: j.get("source") == "gupy-portal" and j.get("term") == q["term"]
            n = rel(f_)
            if n > 0 and q["total"] > q["next"] * 12 and batches.get(k, 0) < FASE2_LOTES:
                tasks.append(((rel(lambda j: f_(j) and j.get("local_ok") is True), n), k, lambda k=k, q=q: gupy_task(k, q), "g"))
        for key, c in cands.items():
            f_ = lambda j, key=key: j.get("source") == key
            n = rel(f_)
            if n > 0 and (c.get("_x") or {}).get("rest") and batches.get(key, 0) < FASE2_LOTES:
                tasks.append(((rel(lambda j: f_(j) and j.get("local_ok") is True), n), key, lambda c=c: collect_more(ctx, c, FASE2_S - (now() - s0)), "s"))
        tasks = sorted(tasks, key=lambda t: tuple(-x for x in t[0]))[:FASE2_PAR]  # primeiro quem ja deu relevante compativel
        if not tasks: break
        with ThreadPoolExecutor(len(tasks)) as ex:
            results = list(ex.map(lambda t: t[2](), tasks))
        for (_, k, _, kind), jobs in zip(tasks, results):
            batches[k] = batches.get(k, 0) + 1
            st["paginas_gupy" if kind == "g" else "lotes_fontes"] += 1
            new_jobs += jobs
            stream.add(jobs)
            # lote sem nenhuma vaga aproveitavel (vazio, so de outra area ou repetida): a fonte nao e paginada de novo
            if not any(not j.get("pre_filtrada") and not j.get("duplicada_de") for j in jobs):
                batches[k] = FASE2_LOTES; st["lotes_inuteis"] = st.get("lotes_inuteis", 0) + 1
        st["rodadas"] += 1
        stream.drain()
    stream.drain()
    st.update({"vagas_novas": len(stream.uniq) - n0, "classificadas": stream.sel - sel0, "compativeis_ganhas": meta_count(stream.uniq) - c0,
               "trocas_teto": stream.trocas - tr0,
               "usd": round((jev.tokens - tok0) * JEV_PRICE / 1e6, 6), "duracao_s": round(now() - s0, 2)})
    return st, new_jobs

def flex_step(prof, j, fit_up=None, fit_area=None):
    """Menor passo (0-4) em que a vaga entra na flexibilizacao, ou None. Cada passo relaxa UMA variavel e mantem as demais do filtro original:
    0 original; 1 modo (perfil remoto aceita presencial/hibrido, na cidade do perfil se informada; remoto nunca entra no lugar do presencial);
    2 senioridade um nivel acima; 3 outra localizacao (nao remoto); 4 area adjacente."""
    if j.get("tipo") == "banco_de_talentos" or j.get("fit") is None: return None
    fit, lok = j["fit"], j.get("local_ok")
    want_remote = "REMOTO" in prof["modo"] and "PRESENCIAL" not in prof["modo"]
    if lok is True and fit >= FLEX_CORTE[0]: return 0
    if want_remote and j.get("remote") is False and fit >= FLEX_CORTE[1]:
        ok, cm = local_check(dict(prof, modo="PRESENCIAL"), j)
        if (not prof.get("uf") or ok is True) and (not prof.get("cidade") or cm is True): return 1
    if lok is True and fit_up is not None and fit_up >= FLEX_CORTE[2]: return 2
    if not want_remote and lok is False and j.get("remote") is not True and fit >= FLEX_CORTE[3]: return 3
    if lok is True and fit_area is not None and fit_area >= FLEX_CORTE[4]: return 4
    return None

def flex_run(prof, stream, jev, uniq, familias):
    """Flexibilizacao: consulta extra ao Jev so para as vagas que podem entrar nos passos 2 (nivel acima) e 4 (area adjacente), depois grava
    `passo` em cada vaga. Para por tempo (FLEX_S) ou custo (FLEX_USD). Devolve o resumo."""
    s0, tok0 = now(), jev.tokens
    up = NIVEL_ACIMA.get(prof.get("nivel"))
    cand = sorted((j for j in uniq if j.get("fit") is not None and j.get("tipo") != "banco_de_talentos" and j.get("local_ok") is True
                   and j["fit"] < FLEX_CORTE[0] and "fit_antes_patamar" not in j), key=lambda j: -j["fit"])  # cargo tecnico/auxiliar rebaixado nao sobe de passo
    tasks = []
    if up: tasks += [(j, "fit_nivel_acima", stream.pdesc_for(stream.syn, nivel=up)) for j in cand if j["fit"] >= SYN_FIT_MIN][:FLEX_JOBS]
    if familias: tasks += [(j, "fit_area_adjacente", stream.pdesc_for((), areas=familias[:5])) for j in cand][:FLEX_JOBS]
    st = {"consultas": 0, "parou_por": "concluida"}
    def one(t):
        j, key, desc = t
        if now() - s0 >= FLEX_S: return "tempo"
        if (jev.tokens - tok0) * JEV_PRICE / 1e6 >= FLEX_USD: return "custo"
        try: return (j, key, stream._fit(desc, j))
        except Exception: return None  # sem o fit extra a vaga so pode entrar pelos passos que nao dependem dele
    if tasks:
        ex = ThreadPoolExecutor(JEV_PAR)
        futs = [ex.submit(one, t) for t in tasks]
        done, late = wait(futs, timeout=FLEX_S)
        ex.shutdown(wait=False, cancel_futures=True)  # consulta em voo alem do prazo e descartada (o prazo vale para a espera, nao so para o inicio)
        if late: st["parou_por"] = "tempo"
        for f in done:
            r = f.result()
            if isinstance(r, tuple): r[0][r[1]] = r[2]; st["consultas"] += 1
            elif r: st["parou_por"] = r
    por_passo = [0] * len(FLEX_PASSOS)
    for j in uniq:
        p = flex_step(prof, j, j.get("fit_nivel_acima"), j.get("fit_area_adjacente"))
        j["passo"], j["passo_rotulo"] = p, None if p is None else FLEX_PASSOS[p]
        if p is not None: por_passo[p] += 1
    st.update({"executada": True, "por_passo": por_passo, "total": sum(por_passo), "usd": round((jev.tokens - tok0) * JEV_PRICE / 1e6, 6),
               "duracao_s": round(now() - s0, 2), "passos": list(FLEX_PASSOS), "cortes": list(FLEX_CORTE)})
    return st

def run_niche(niche, label, jev, planner=None):
    ctx = Ctx()
    prof = niche["profile"]
    ctx.prof = prof
    tok0 = jev.tokens
    # E0: lookup trivial da "ficha" (dict), sempre miss para nicho desconhecido
    s = now(); FICHAS = {}; _ = FICHAS.get((prof["area"], prof.get("uf"))); ctx.ev("E0", "lookup ficha (miss)", s, now(), True, "nicho desconhecido: sem ficha")
    pinfo = {"modo": "arquivo (plans.json)", "modelo": None, "e2_medido": False, "usd": 0.0, "erro": None}
    seen, tried = set(), {}
    top = ThreadPoolExecutor(5)
    stream = E7Stream(ctx, prof, jev)
    corte, corte_lock = {}, threading.Lock()
    def fechar_fase1(motivo):
        """1a entrega: congela fim_s e a contagem da fase 1 (so a 1a chamada vale); o trabalho em voo continua."""
        with corte_lock:
            if corte: return
            uq = list(stream.uniq)
            corte.update({"fim_s": ctx.rel(), "fechou_por": motivo,
                          "relevantes": sum(1 for j in uq if (j.get("fit") or 0) >= 0.7 and j.get("tipo") != "banco_de_talentos"),
                          "relevantes_compativeis": meta_count(uq), "usd": round((jev.tokens - tok0) * JEV_PRICE / 1e6, 6)})
    def fit_pronto(j):
        if (j.get("fit") or 0) >= 0.7 and j.get("local_ok") is True and meta_count(stream.uniq) >= META_COMPATIVEIS:
            fechar_fase1("meta")
    stream.on_fit = fit_pronto
    prazo_fase1 = threading.Timer(max(0.0, FASE1_MAX_S - ctx.rel()), fechar_fase1, ("prazo",))
    prazo_fase1.daemon = True
    prazo_fase1.start()
    def run_searches(queries):
        with ThreadPoolExecutor(3) as sp:
            return list(sp.map(lambda q: web_search(ctx, q, SEARCH_PROVIDER), queries))
    plan_uso = {"reserva_usada": False, "teto": None}
    learned = known_sources(prof) if USE_FONTES else []
    if USE_FONTES:
        if USE_ESPERAS: ctx.espera = esperas_detalhe(prof)
        ctx.entradas = known_entries(prof)
    gupy_budget = {"calls": 0}
    curados = curated_terms(prof)
    listas = agg_entries(prof)
    # ranking por area (HANDOFF 6.6-10): a memoria de fontes e a lista montada vencem a semente (nao semeia o que ja vem delas)
    ctx.evitar = ranking_evitar() if USE_RANKING else {}
    sementes = ({k: u for k, u in ranking_sementes(prof).items() if k not in learned and k not in {canon(x)[0] for x in listas.values()}}
                if USE_RANKING and USE_PRIORIDADE_AREA else {})
    # cadastro (6.6-11 Fase B): a memoria de fontes, a lista montada e a semente vencem o cadastro; so Brasil (como a lista montada)
    cadastro = (cadastro_entries(prof, excluir=set(learned) | {canon(x)[0] for x in listas.values()} | set(sementes))
                if USE_CADASTRO and is_br(prof) else {})
    stream.set_sementes(set(sementes), set(cadastro))
    rk_vencidas = ranking_vencidas(prof, prioridade=USE_PRIORIDADE_AREA) if USE_RANKING else 0
    def teto_ranking():
        # fontes da lista evitar que ocuparam vaga do teto sem sondagem (decisao 4A)
        return sum(1 for c_ in cands.values() if (c_.get("ranking") or {}).get("ocupou_teto"))
    def gupy_first():
        # os curados nao dependem do E2: rodam na Gupy junto com a area enquanto o planejador espera a OpenAI
        return e3a(ctx, prof, curados[:PRIORITY_TERMS], seen, tried, info=plan_uso, on_jobs=stream.add, budget=gupy_budget)
    # com o planejador real, a Gupy (pela area do perfil) e a busca web basica ja rodam enquanto o E2 espera a OpenAI
    fa0 = top.submit(gupy_first) if planner else None
    fs0 = top.submit(run_searches, baseline_queries(prof)) if planner else None
    plan_syn = {"banco": 0, "gerou_termos": None, "novos": 0}
    def plan_step(niche):
        s = now()
        try:
            known = known_terms(prof) if USE_CACHE else []
            base = cached_base(prof) if USE_CACHE and len(known) >= SYN_ENOUGH else None
            if base:  # banco completo: nem chama o agente; empregadores/consultas vem do plano salvo
                plan, u, gerou, novos = dict(base), {"tokens_in": 0, "tokens_out": 0, "usd": 0.0, "servidor_ms": "-", "tentativas": 0}, False, []
            else:
                plan, u = planner.plan(prof, known)
                gerou = len(known) < SYN_ENOUGH
                novos = new_synonyms(plan, known) if USE_CACHE else validate_terms(plan.get("terms_pt"))[:SYN_ENOUGH]
                if USE_CACHE and (novos or gerou or not cached_base(prof)): add_synonyms(prof, novos, base=plan)
            nplan, cached = merge_known(plan, known, novos)
            plan_syn.update({"banco": len(known), "gerou_termos": gerou, "novos": len(novos), "agente_chamado": not base})
            niche = dict(niche, plan=normalize_plan(nplan, cached, curados))
            pinfo.update({"modo": "banco_sinonimos" if base else "openai", "modelo": planner.model, "e2_medido": True, "usd": u["usd"]})
            ctx.ev("E2", f"planejador {planner.model}" if not base else "banco de sinonimos (agente nao chamado)", s, now(), True,
                   (f"{u['tokens_in']} tok entrada, {u['tokens_out']} tok saida, US$ {u['usd']:.5f}; servidor {u['servidor_ms']} ms, "
                    f"{u['tentativas']} tentativa(s); " if not base else "sem chamada ao agente, US$ 0; ")
                   + f"{len(niche['plan']['terms_pt'])} termos ({len(niche['plan']['terms_pt_prioritarios'])} prioritarios, "
                   f"{len(niche['plan']['terms_curados'])} curados), "
                   f"{len(plan.get('employers', []))} empregadores, {len(plan.get('web_queries', []))} consultas; "
                   + (f"banco de sinonimos: {len(known)} conhecidos, {'gerou ' + str(len(novos)) + ' novos' if gerou else 'completo'}"
                      if USE_CACHE else "banco de sinonimos desligado"))
        except Exception as e:
            pinfo.update({"modo": "openai_falhou", "modelo": planner.model, "erro": f"{type(e).__name__}: {str(e)[:150]}"})
            ctx.ev("E2", f"planejador {planner.model}", s, now(), False, f"falhou: {pinfo['erro']}; usando o plano de plans.json")
            print(f"   E2 falhou ({pinfo['erro']}); usando plans.json", flush=True)
        return niche
    # o E2 roda em paralelo com a busca web basica: os candidatos dela sao sondados sem esperar o plano
    fp = top.submit(plan_step, niche) if planner else None
    plan_ready = threading.Event()
    wait_pl = {"term_tokens": set(), "wd_terms": []}
    cands = f4 = None
    e6_futs, e6_jobs = [], []
    e6_pool = ThreadPoolExecutor(5)
    def collect_stream(c):
        plan_ready.wait()
        jobs = collect(ctx, c, wait_pl["term_tokens"], wait_pl["wd_terms"])
        stream.add(jobs)
        return jobs
    def probe_then_collect(k):
        montada, rep = cands[k].get("entrada_montada"), cands[k].get("reprobada")
        c = probe(ctx, cands[k])
        if rep: rep["concluida"] = True  # enquanto a re-sondagem roda o status ainda e o REJEITADO anterior
        if c["status"] == "ACEITO":
            e6_futs.append(e6_pool.submit(collect_stream, c))
        elif c["status"] == "REJEITADO" and (montada or (rep and c.get("url_aprendida"))):
            # lista montada rejeitada: cai ja para a url_busca (ou a aprendida), sem esperar a proxima chamada do E4;
            # se a re-sondagem (url_busca ou promissora) tambem falhou, tenta a 2a e ultima
            reprobar([k])
        return c
    pp = PrioPool(PROBE_PAR)
    def sondar(keys): return [pp.submit(probe_prio(cands[k]), probe_then_collect, k) for k in keys]
    rfuts, rlock, busca_fim = [], threading.Lock(), threading.Event()
    def reprobar(keys=None):
        # fonte rejeitada (sem vaga legivel/timeout) que ganhou depois uma URL de resultado da busca: sondada de novo por ela.
        # Lista montada rejeitada: pela url_busca; sem ela, pela entrada aprendida (so depois de todas as buscas: a url_busca vem antes).
        # Fonte promissora (pagina com lista de vagas) que estourou o prazo: sondada de novo com prazo maior, se ainda couber na fase 1.
        with rlock:
            for k in (keys or list(cands)):
                c_ = cands[k]
                if c_["status"] != "REJEITADO" or "reprobada2" in c_: continue
                if "reprobada" in c_:
                    # 2a e ultima re-sondagem (so lista montada), se ainda couber na fase 1:
                    # - a url_busca tambem falhou -> a entrada aprendida, se for outra URL;
                    # - a montada promissora falhou de novo com prazo maior -> a url_busca ou, sem ela, a aprendida (depois das buscas)
                    r_, nova, por2 = c_["reprobada"], None, None
                    usadas = (c_.get("result_url"), c_.get("entrada_trocada"))
                    if r_.get("concluida") and c_["motivo"] in REPROBE_MOTIVOS:
                        if r_.get("por") == "url_da_busca" and c_.get("url_aprendida") not in (None,) + usadas:
                            por2, nova = "entrada_aprendida", c_["url_aprendida"]
                        elif r_.get("por") == "promissora" and c_.get("entrada_montada"):
                            if c_.get("url_busca") not in (None,) + usadas: por2, nova = "url_da_busca", c_["url_busca"]
                            elif c_.get("url_aprendida") not in (None,) + usadas and busca_fim.is_set():
                                por2, nova = "entrada_aprendida", c_["url_aprendida"]
                    if por2 and ctx.rel() + (c_.get("prazo_e5") or PROBE_DEADLINE) <= FASE1_ALVO_S:
                        c_["reprobada2"] = {"motivo": c_["motivo"], "paginas": c_.get("paginas_lidas"), "prazo": c_.get("prazo_e5"),
                                            "url": c_["result_url"], "antes": r_.get("por"), "por": por2}
                        if c_.get("entrada_montada"): c_["entrada_trocada"], c_["entrada_montada"] = c_["result_url"], False
                        c_["result_url"], c_["entrada_aprendida"] = nova, por2 == "entrada_aprendida"
                        c_.pop("prazo_fator", None)  # URL nova: prazo normal
                        rfuts.append(pp.submit(-1, probe_then_collect, k))
                    continue
                prazo2 = (c_.get("prazo_e5") or PROBE_DEADLINE) * REPROBE_FATOR
                cabe = ctx.rel() + prazo2 <= FASE1_ALVO_S
                por = None
                if c_.get("entrada_montada") and c_["motivo"] in REPROBE_MOTIVOS and not (c_["motivo"] == "timeout" and c_.get("promissora") and cabe):
                    # a montada fica em entrada_trocada. Montada promissora que estourou o prazo nao troca se a re-sondagem pela
                    # propria lista (prazo maior, abaixo) couber na fase 1
                    if c_.get("url_busca"): por, nova = "url_da_busca", c_["url_busca"]
                    elif c_.get("url_aprendida") and busca_fim.is_set(): por, nova = "entrada_aprendida", c_["url_aprendida"]
                    if por:
                        c_["entrada_trocada"], c_["result_url"], c_["entrada_montada"] = c_["result_url"], nova, False
                        c_["entrada_aprendida"] = por == "entrada_aprendida"
                nova_url = (c_["motivo"] in REPROBE_MOTIVOS and "url_inicial" in c_ and c_.get("result_url") and c_["url_inicial"] != c_["result_url"])
                promissora = c_["motivo"] == "timeout" and c_.get("promissora") and cabe
                if nova_url or promissora:
                    c_["reprobada"] = {"motivo": c_["motivo"], "paginas": c_.get("paginas_lidas"), "prazo": c_.get("prazo_e5"),
                                       "por": (por or "url_da_busca") if nova_url else "promissora"}
                    if not nova_url: c_["prazo_fator"] = REPROBE_FATOR
                    # fallback da lista montada passa a frente da fila (a montada ja ocupou a vez dela na prioridade 0)
                    rfuts.append(pp.submit(-1 if por else 0, probe_then_collect, k))
    pfuts, all_keep, searches = [], [], []
    try:
        if planner:
            res0 = fs0.result()
            searches += res0
            cands, k0, f4 = e4(ctx, {"plan": {"employers": []}}, res0, limit=EARLY_CANDS, learned=learned, montadas=listas, sementes=sementes, cadastro=cadastro)
            pfuts += sondar(k0)
            all_keep += k0
            niche = fp.result()
        pending = [("E1", "corpus atual + avisos: nao medido aqui")]
        if "terms_cache" not in niche["plan"]: niche = dict(niche, plan=normalize_plan(niche["plan"], curated=curados))  # plano de plans.json
        stream.set_synonyms(niche["plan"]["terms_pt"])
        if not pinfo["e2_medido"]:
            pending.append(("E2", "planejador por IA: nao medido; plano escrito em plans.json"))
        for st, txt in pending:
            ctx.events.append({"stage": st, "item": txt, "lane": 0, "start_s": None, "end_s": None, "ok": None,
                               "detail": f"nao medido, estimado {EST[st][0]}-{EST[st][2]} s", "medido": False, "est": EST[st]})
        plan = niche["plan"]
        term_tokens = tokens(" ".join(plan["terms_pt"] + plan["terms_en"] + [prof["area"]]))
        pl_t, en_t = plan["terms_pt_prioritarios"], plan["terms_en"]
        wd_terms = gupy_terms(prof, [t for pair in zip_longest(en_t, pl_t) for t in pair if t])
        wait_pl.update(term_tokens=term_tokens, wd_terms=wd_terms)
        stream.set_area(term_tokens)
    finally:
        plan_ready.set()
    def gupy_all():
        base = fa0.result() if fa0 else []
        more = e3a(ctx, prof, plan["terms_pt_prioritarios"], seen, tried, plan["terms_pt_reserva"], plan_uso,
                   on_jobs=stream.add, budget=gupy_budget)
        return base + more
    fa, fsearch = top.submit(gupy_all), top.submit(run_searches, niche["plan"]["web_queries"])
    # o plano dispara a sondagem dos empregadores de imediato; os resultados das buscas web entram como candidatos extras quando chegam
    if planner:
        taken = sum(1 for k in all_keep if not cands[k]["guess_gupy"] and cands[k]["origem"][0] not in FORA_DO_TETO) + teto_ranking()
        _, k1, f4b = e4(ctx, niche, res0, cands, taken=taken, with_plan=True)
        pfuts += sondar(k1)
        all_keep += k1
        f4 = {k: f4[k] + f4b[k] for k in f4}
    else:
        cands, keep, f4 = e4(ctx, niche, [], learned=learned, montadas=listas, sementes=sementes, cadastro=cadastro)
        pfuts += sondar(keep)
        all_keep += keep
    reprobar()
    t_e4 = ctx.rel()
    res = fsearch.result()
    searches += res
    taken = sum(1 for k in all_keep if not cands[k]["guess_gupy"] and cands[k]["origem"][0] not in FORA_DO_TETO) + teto_ranking()
    _, k2, f4b = e4(ctx, niche, res, cands, taken=taken)
    pfuts += sondar(k2)
    all_keep += k2
    busca_fim.set()
    reprobar()
    f4 = {k: f4[k] + f4b[k] for k in f4}
    # a chamada antecipada do E4 e a seguinte veem parte dos mesmos resultados: recalcula os totais sem contar duas vezes
    f4["dominios_brutos"] = len({canon(rr["url"])[0] for sr in searches for rr in sr["results"]}
                                | ({canon(e["domain_hint"])[0] for e in niche["plan"]["employers"]} if USE_EMPRESAS_PLANO else set()))
    f4["pos_filtro"] = sum(1 for c in cands.values() if c["status"] != "IGNORADO")
    f4["ignorados_politica"] = sum(1 for c in cands.values() if c["status"] == "IGNORADO" and c["motivo"] not in ("em_espera", IRRELEVANTE, RANKING_EVITAR))
    f4["ignorados_ranking"] = sum(1 for c in cands.values() if c["motivo"] == RANKING_EVITAR)
    f4["irrelevantes"] = sum(1 for c in cands.values() if c["motivo"] == IRRELEVANTE)
    f4["em_espera"] = sum(1 for c in cands.values() if c["motivo"] == "em_espera")
    if planner: f4["duplicados"] -= sum(1 for k in k0 if not cands[k]["guess_gupy"])
    wait(pfuts)
    for pf in pfuts: pf.result()
    reprobar()  # sondagens que so terminaram agora
    n = -1
    while n != len(rfuts):  # a 2a re-sondagem (aprendida) e enfileirada de dentro de uma re-sondagem
        n = len(rfuts)
        wait(rfuts[:n])
    for pf in rfuts: pf.result()
    wait(e6_futs)
    for f in e6_futs: e6_jobs += f.result()
    gupy_jobs = fa.result()
    pp.shutdown(); e6_pool.shutdown(); top.shutdown()
    keep = all_keep
    for c_ in cands.values():
        # fonte valida = aceita na sondagem E coletou >=1 vaga (E6); aceita sem vaga (limitacao/vazio/falha) nao conta
        c_["fonte_valida"] = bool(c_["status"] == "ACEITO" and c_["e6"] and c_["e6"]["vagas"] > 0)
    stream.drain()
    fechar_fase1("concluida")  # todo o trabalho da fase 1 acabou antes da meta e do prazo
    prazo_fase1.cancel()
    t_fase1 = corte["fim_s"]
    fase1 = dict(corte, compativeis_fim_trabalho=meta_count(stream.uniq), fim_trabalho_s=ctx.rel(),
                 trocas_teto=stream.trocas, jev_fila=stream.fila)
    f2_jobs = []
    # o trabalho em voo apos o fechamento da fase 1 tambem conta: a fase 2 so roda se, com ele, a meta ainda nao foi batida
    if FASE2 and fase1["compativeis_fim_trabalho"] < META_COMPATIVEIS:
        try:
            fase2, f2_jobs = top_up(ctx, prof, stream, jev, cands, seen, term_tokens)
        except Exception as e:  # a fase 1 ja esta pronta: um erro na fase 2 nao pode perder o resultado
            fase2 = {"executada": True, "meta": META_COMPATIVEIS, "rodadas": 0, "paginas_gupy": 0, "lotes_fontes": 0, "vagas_novas": 0, "classificadas": 0,
                     "compativeis_ganhas": 0, "usd": 0.0, "duracao_s": 0.0, "parou_por": f"erro: {type(e).__name__}: {str(e)[:100]}"}
            f2_jobs = []
    else:
        fase2 = {"executada": False, "meta": META_COMPATIVEIS, "parou_por": "meta_ja_atingida" if FASE2 else "desligada"}
    all_jobs = e6_jobs + gupy_jobs + f2_jobs
    uniq, n_sel = stream.finish()
    for j in uniq:
        j["classificada"] = j.get("fit") is not None
        j["modo_local"] = {True: "compativel", False: "incompativel"}.get(j.get("local_ok"), "desconhecido")
        j["fit_class"] = None if j.get("fit") is None else ("relevante" if j["fit"] >= 0.7 else ("borderline" if j["fit"] >= 0.5 else "descartada"))
        # banco de talentos nao e vaga aberta: fica separado (mantem o fit) e fora de relevantes/meta
        if j.get("tipo") == "banco_de_talentos" and j["fit_class"] is not None: j["fit_class"] = "banco_de_talentos"
    if FLEX:
        try: flex = flex_run(prof, stream, jev, uniq, plan.get("familias_adjacentes") or [])
        except Exception as e: flex = {"executada": False, "parou_por": f"erro: {type(e).__name__}: {str(e)[:100]}"}
    else:
        flex = {"executada": False, "parou_por": "desligada"}
    bt = [j for j in uniq if j.get("tipo") == "banco_de_talentos"]
    learned_c = [c_ for c_ in cands.values() if "fonte aprendida" in c_["origem"]]
    delivered = {}
    for k, c_ in cands.items():
        rel_k = [j for j in uniq if j.get("source") == k and j.get("fit_class") == "relevante"] if c_["fonte_valida"] else []
        if not rel_k: continue
        por_uf = {}
        for j in rel_k:
            u = job_uf(j)
            if u: por_uf[u] = por_uf.get(u, 0) + 1
        x_ = c_.get("_x") or {}
        # entrada = pagina de LISTA (>= 2 vagas legiveis); vaga avulsa nao serve de entrada (rende 1 vaga e costuma ser de outra cidade)
        entrada = (x_.get("listing_url") if (x_.get("listing_n") or 0) >= 2 else None) if c_["estrategia"] == "JSON_LD" else (
            c_.get("result_url") if c_["estrategia"] == "FEED" else ats_entrada(x_.get("ats")) if c_["estrategia"] == "ATS_API" else None)
        if c_.get("entrada_montada"): entrada = None  # a lista montada e refeita a cada run (listas_agregadores.json): nao vira entrada aprendida
        delivered[k] = {"host": c_["host"], "estrategia": c_["estrategia"], "ats": list((c_.get("_x") or {}).get("ats") or []) or None,
                        "entrada": entrada,
                        "relevantes": len(rel_k), "compativeis": sum(1 for j in rel_k if j.get("local_ok") is True), "por_uf": por_uf}
    # so conta "seca" quando a fonte foi sondada, coletada sem falha e, se trouxe vagas, alguma foi classificada pelo Jev (sem relevante).
    # Falha transitoria, Jev fora do ar, pre-filtro e dedupe contra outra fonte (ex.: slug.gupy.io x portal) nao sao seca da fonte.
    def seca(c_):
        if c_["status"] != "ACEITO" and not (c_["status"] == "REJEITADO" and c_["motivo"] not in MOTIVOS_TRANSITORIOS): return False
        if c_["status"] == "REJEITADO": return True
        e6 = c_.get("e6") or {}
        if e6.get("status") == "VAZIO": return True
        if e6.get("status") != "OK" or stream.dup_src.get(c_["key"]): return False
        return any(j.get("source") == c_["key"] and j.get("fit") is not None for j in uniq)
    if USE_FONTES:
        record_sources(prof, delivered, [c_["key"] for c_ in learned_c if seca(c_)])
        secas = {}
        for k, c_ in cands.items():
            if k in delivered: continue
            if c_["status"] == "REJEITADO" and (c_["motivo"] in SECA_ESTRUTURAL or (
                    c_["motivo"] in SECA_ESTRUTURAL_RAPIDA and c_.get("e5_end_s") is not None
                    and c_["e5_end_s"] - c_["e5_start_s"] < 0.8 * (c_.get("prazo_e5") or PROBE_DEADLINE))):
                secas[k] = ("estrutural", c_["motivo"])
            # empresa sem vaga aberta agora e temporario: so a espera do perfil (filtro), como a coleta VAZIO
            elif c_["status"] == "REJEITADO" and c_["motivo"] == "ats_sem_vagas_abertas": secas[k] = ("filtro", "ats_sem_vagas_abertas")
            elif c_["status"] == "ACEITO" and seca(c_): secas[k] = ("filtro", "coleta vazia" if (c_.get("e6") or {}).get("status") == "VAZIO" else "sem vaga relevante")
        if USE_ESPERAS: record_secas(prof, secas, delivered)
    por_termo = {}
    for j in gupy_jobs + [j for j in f2_jobs if j.get("source") == "gupy-portal"]:
        if j.get("term") is None: continue
        d = por_termo.setdefault(j["term"], {"vagas": 0, "relevantes": 0})
        d["vagas"] += 1
    for j in uniq:
        d = por_termo.get(j.get("term")) if j.get("source") == "gupy-portal" else None
        if d and j.get("fit_class") == "relevante": d["relevantes"] += 1
    total_s = ctx.rel()
    if planner and USE_CACHE:
        # so grava termos do proprio plano (a escada pode ter encurtado o termo para algo amplo demais, que nao deve virar prioridade)
        orig = {norm(t) for t in gupy_terms(prof, niche["plan"]["terms_pt"])} - {norm(prof["area"])}
        update_cache(prof, {t: d["relevantes"] for t, d in por_termo.items() if norm(t) in orig})
    assign_lanes(ctx.events)
    rel = [j for j in uniq if j.get("fit_class") == "relevante"]
    ev5 = [e for e in ctx.events if e["stage"] == "E5" and e["ok"]]
    ev7r = [j["e7_end_s"] for j in rel]
    plan_c = [c for c in cands.values() if "plano IA" in c["origem"] and c["status"] not in ("ADIADO", "IGNORADO", "PENDENTE")]
    invalid = [c["key"] for c in plan_c if c["motivo"] == "dominio_inexistente"]
    removidos = []
    if planner and USE_CACHE and USE_EMPRESAS_PLANO:
        # empregador do plano salvo cujo dominio nao existe e cujos slugs Gupy tambem nao: sai do banco (senao volta em toda execucao).
        # Com as empresas do plano desligadas nada foi sondado, entao nada e "inexistente": o banco fica como esta
        for e in niche["plan"]["employers"]:
            def mot(c_): return (c_.get("espera") or {}).get("motivo") if c_.get("motivo") == "em_espera" else c_.get("motivo")
            dom = cands.get(canon(e["domain_hint"])[0]) or {}
            slugs = [cands.get(f"{s}.gupy.io") or {} for s in gupy_slugs(e["name"])]
            if mot(dom) == "dominio_inexistente" and all(mot(s_) in (None, "slug_gupy_inexistente") and s_.get("status") != "ACEITO" for s_ in slugs):
                removidos.append(e["name"])
        removidos = prune_employers(prof, removidos)
    cost = (jev.tokens - tok0) * JEV_PRICE / 1e6
    st_rel = area_stems(term_tokens)
    for s_ in searches:
        for rr in s_["results"]: rr["relevante"] = result_relevant(rr, prof, st_rel)
        s_["irrelevantes"] = sum(1 for rr in s_["results"] if not rr["relevante"])
        # consulta degradada: metade ou mais dos resultados nao cita cidade/UF nem area (motor respondeu a outra pergunta)
        s_["degradada"] = len(s_["results"]) >= 4 and s_["irrelevantes"] >= len(s_["results"]) / 2
    run = {
        "id": f"{niche['id']}#{label}", "nicho": niche["id"], "run": label, "titulo": niche["titulo"], "profile": prof,
        "plan": niche["plan"], "plano_uso": {"reserva_usada": plan_uso["reserva_usada"], "teto_e3a": plan_uso["teto"], "gupy_consultas": gupy_budget["calls"],
                                             "gupy_por_termo": por_termo, "gupy_cabecas": plan_uso.get("cabecas", []), "gupy_podadas": plan_uso.get("podadas", 0),
                                             "cache": bool(planner and USE_CACHE), "sinonimos": plan_syn},
        "eventos": ctx.events, "rastro": ctx.trace, "fora_do_ar": dict(ctx.fora), "alertas_formato": list(ctx.alertas_formato),
        "listas_montadas": {h: u for h, u in listas.items() if "lista montada" in (cands.get(canon(u)[0]) or {}).get("origem", [])},
        "consultas": [{"query": s_["query"], "status": s_["status"], "n_resultados": len(s_["results"]), "detalhe": s_["detail"],
                       "tentativas": s_.get("tentativas", 1), "irrelevantes": s_["irrelevantes"], "degradada": s_["degradada"],
                       "resultados": s_["results"]} for s_ in searches],
        "candidatos": [{k: v for k, v in c.items() if k != "_x"} for c in cands.values()],
        "vagas": uniq,
        "funil": {"consultas": len(searches), "consultas_ok": sum(1 for s_ in searches if s_["ok"]),
                  "dominios_brutos": f4["dominios_brutos"], "pos_filtro": f4["pos_filtro"], "sondados": len(keep), "em_espera": f4["em_espera"],
                  "aceitos": sum(1 for c in cands.values() if c["status"] == "ACEITO"),
                  "aceitos_com_vagas": sum(1 for c in cands.values() if c["fonte_valida"]),
                  "vagas_e3a": len(gupy_jobs), "vagas_e6": len(e6_jobs), "vagas_coletadas": len(all_jobs),
                  "vagas_unicas": len(uniq), "classificadas": n_sel,
                  "relevantes": len(rel), "borderline": sum(1 for j in uniq if j.get("fit_class") == "borderline"),
                  "banco_talentos": len(bt), "banco_talentos_relevantes": sum(1 for j in bt if (j.get("fit") or 0) >= 0.7),
                  "relevantes_local_ok": sum(1 for j in rel if j["local_ok"] is True),
                  "relevantes_incompativeis": sum(1 for j in rel if j["local_ok"] is False),
                  "relevantes_local_desconhecido": sum(1 for j in rel if j["local_ok"] is None),
                  "pre_filtradas": sum(1 for j in uniq if j.get("pre_filtrada")),
                  "nao_classificadas_teto": sum(1 for j in uniq if j.get("nao_classificada") == "teto"),
                  "duplicadas_titulo_cidade": stream.duplicadas,
                  "rebaixadas_patamar": sum(1 for j in uniq if "fit_antes_patamar" in j),
                  "relevantes_fonte_nova": sum(1 for j in rel if j["new_source"]),
                  "duplicados": f4["duplicados"], "ignorados_politica": f4["ignorados_politica"],
                  "ignorados_ranking": f4["ignorados_ranking"], "sementes_ranking": len(sementes),
                  "sementes_ranking_entregaram": sum(1 for k in sementes if k in delivered), "ranking_vencidas": rk_vencidas,
                  "sementes_vagas_teto": stream.semente_teto,
                  **({"cadastro": {"injetadas": sorted(cadastro), "aceitas": sum(1 for k in cadastro if cands.get(k, {}).get("fonte_valida")),
                                   "vagas": sum(1 for j in uniq if j.get("source") in cadastro),
                                   "classificadas": sum(1 for j in uniq if j.get("source") in cadastro and j.get("fit") is not None),
                                   "classificadas_local_nao_ok": sum(1 for j in uniq if j.get("source") in cadastro and j.get("fit") is not None
                                                                     and j.get("local_ok") is False),
                                   "compativeis": sum(1 for j in rel if j.get("source") in cadastro and j["local_ok"] is True)}}
                     if USE_CADASTRO else {}),
                  "irrelevantes": f4["irrelevantes"], "consultas_degradadas": sum(1 for s_ in searches if s_["degradada"]),
                  "fontes_aprendidas": {"usadas": len(learned_c), "chaves": [c_["key"] for c_ in learned_c],
                                        "com_vagas": sum(1 for c_ in learned_c if c_["fonte_valida"]),
                                        "relevantes": sum(delivered.get(c_["key"], {}).get("relevantes", 0) for c_ in learned_c),
                                        "compativeis": sum(delivered.get(c_["key"], {}).get("compativeis", 0) for c_ in learned_c)},
                  "fontes_gravadas": sorted(delivered), "fase1": fase1, "fase2": fase2, "flex": flex},
        "custo": {"tokens_in": jev.tokens - tok0, "usd": round(cost, 6), "e2_estimado_usd": 0.0005, "e2_usd": pinfo["usd"]},
        "planner": pinfo, "busca": SEARCH_PROVIDER,
        "marcos": {"primeiro_candidato_s": t_e4, "primeira_fonte_aceita_s": min((e["end_s"] for e in ev5), default=None),
                   "primeira_vaga_relevante_s": min(ev7r, default=None), "fim_s": t_fase1, "fase2_fim_s": total_s},
        "requisicoes": {"por_etapa": ctx.reqs, "total": sum(ctx.reqs.values())},
        "alucinacao": {"employers_plano": len(niche["plan"]["employers"]), "sondados": len(plan_c), "invalidos": invalid, "removidos_do_banco": removidos},
        # A1 (HANDOFF 6.6-11): n_employers_plano = empregadores que o plano sugeriu (ignorados quando "desligadas")
        "empresas_plano": "ligadas" if USE_EMPRESAS_PLANO else "desligadas", "n_employers_plano": len(niche["plan"]["employers"]),
        "prazo_e5": {"base_s": PROBE_DEADLINE, "max_s": PROBE_DEADLINE_MAX, "k": PROBE_LAT_K, "latencia_mediana_ms": ctx.lat_med(),
                     "esperas": "ligadas" if USE_FONTES and USE_ESPERAS else "desligadas"},
    }
    return run


def main():
    global SEARCH_KEY, SEARCH_PROVIDER, USE_CACHE, USE_CURADOS, USE_LISTAS, USE_FONTES, USE_ESPERAS, FASE2, META_COMPATIVEIS, FLEX, USE_RANKING, USE_PRIORIDADE_AREA, SEMENTE_FILTRO_TITULO, \
        USE_EMPRESAS_PLANO, JEV_FILA, USE_CADASTRO, CADASTRO_N, MAX_JOBS_E7
    ap = argparse.ArgumentParser(description="Teste de descoberta de fontes de vagas por perfil")
    ap.add_argument("--planner", choices=["file", "openai"], default="file",
                    help="file = plano de plans.json (E2 nao medido); openai = chama a API e mede o E2")
    ap.add_argument("--planner-model", default="gpt-4.1-mini",
                    help="modelo OpenAI do planejador (padrao gpt-4.1-mini); ex.: gpt-4.1-nano, gpt-4o-mini, gpt-5-mini, gpt-5-nano ou qualquer outro")
    ap.add_argument("--planner-preco", default=None, metavar="ENTRADA,SAIDA",
                    help="US$ por 1M tokens (entrada,saida) para modelos sem preco mapeado, ex.: 0.40,1.60")
    ap.add_argument("--search", choices=["auto", "ddg", "brave", "tavily", "searxng"], default="auto",
                    help="provedor da busca web (E3b): searxng = instancia propria e gratuita (SEARXNG_URL, padrao http://localhost:8888; "
                         "veja docker-compose.searxng.yml); auto = brave se BRAVE_API_KEY, senao tavily se TAVILY_API_KEY, senao searxng se SEARXNG_URL, senao ddg")
    ap.add_argument("--only", default=None, help='lista separada por virgula, ex.: "aeroespacial#run 1,enfermagem#run 1"')
    ap.add_argument("--env-file", default=None, help="caminho de um .env com as chaves")
    ap.add_argument("--out", default="results.json", help="arquivo de saida (padrao results.json)")
    ap.add_argument("--pais", default=None, help="pais do perfil (padrao: o de plans.json, senao Brasil); fora do Brasil o prompt do E2 e em ingles")
    ap.add_argument("--pais-codigo", default=None, help="codigo ISO do pais (ex.: BR, US); padrao deduzido do nome")
    ap.add_argument("--sem-cache", action="store_true", help="nao le nem grava cache_areas.json (termos por area/nivel/pais) nem cache_fontes.json (fontes aprendidas)")
    ap.add_argument("--sem-curados", action="store_true", help="nao usa termos_curados.json (termos de busca curados por area/nivel)")
    ap.add_argument("--sem-listas", action="store_true", help="nao monta a URL de lista dos agregadores (listas_agregadores.json)")
    ap.add_argument("--sem-fontes", action="store_true", help="nao le nem grava cache_fontes.json (memoria de fontes que ja entregaram vaga)")
    ap.add_argument("--sem-esperas", action="store_true", help="nao le nem grava as esperas (memoria negativa); as fontes aprendidas continuam valendo (para testes repetidos)")
    ap.add_argument("--sem-fase2", action="store_true", help="nao pagina mais fontes depois da 1a entrega (fase 2)")
    ap.add_argument("--sem-fila-jev", action="store_true", help="Jev em FIFO por lote e teto por ordem de chegada (antes do C, HANDOFF 6.6-12); "
                                                              "padrao: fila global por prioridade com troca no teto")
    ap.add_argument("--sem-flex", action="store_true", help="nao flexibiliza (modo, senioridade acima, localizacao, area adjacente) as vagas que nao batem no filtro original")
    ap.add_argument("--sem-ranking", action="store_true", help="nao usa ranking_fontes.json (nem a lista evitar nem as sementes por area)")
    ap.add_argument("--sem-prioridade-area", action="store_true", help="forca desligar as sementes por area (padrao; vence se vier com --com-prioridade-area)")
    ap.add_argument("--com-prioridade-area", action="store_true", help="liga as sementes por area; limita cada semente a 10 vagas enviadas ao Jev")
    ap.add_argument("--semente-filtro-titulo", choices=["estrito", "genericos"], default=None,
                    help="experimento da fase 1 com sementes: titulo da area ou titulo da area e cargos genericos")
    ap.add_argument("--com-empresas-plano", action="store_true", help="volta a sondar os empregadores (employers) do plano de IA (desligados por padrao)")
    ap.add_argument("--com-cadastro", action="store_true", help="injeta ate N empresas do empresas_ats.json (rastreio_empresas.py) com evidencia na area x UF, "
                    "cada uma com no maximo 10 vagas do local no Jev (experimental, desligado por padrao)")
    ap.add_argument("--cadastro-n", type=int, default=CADASTRO_N, help="empresas do cadastro por busca (padrao 2)")
    ap.add_argument("--teto-vagas", type=int, default=None, help=f"teto global de vagas enviadas ao Jev por busca (padrao {MAX_JOBS_E7}; experimento H2 do HANDOFF 6.6-13)")
    ap.add_argument("--meta", type=int, default=META_COMPATIVEIS, help="relevantes compativeis que a fase 2 tenta alcancar (padrao 10)")
    args = ap.parse_args()
    if args.sem_cache: USE_CACHE = USE_FONTES = False
    if args.sem_curados: USE_CURADOS = False
    if args.sem_listas: USE_LISTAS = False
    if args.sem_fontes: USE_FONTES = False
    if args.sem_esperas: USE_ESPERAS = False
    if args.sem_fase2: FASE2 = False
    if args.sem_fila_jev: JEV_FILA = False
    if args.sem_flex: FLEX = False
    if args.sem_ranking: USE_RANKING = False
    if args.com_prioridade_area: USE_PRIORIDADE_AREA = True
    if args.sem_prioridade_area: USE_PRIORIDADE_AREA = False
    SEMENTE_FILTRO_TITULO = args.semente_filtro_titulo
    if args.com_empresas_plano: USE_EMPRESAS_PLANO = True
    if args.com_cadastro: USE_CADASTRO = True
    CADASTRO_N = args.cadastro_n
    if args.teto_vagas: MAX_JOBS_E7 = args.teto_vagas
    META_COMPATIVEIS = args.meta
    if args.env_file: ENV_FILES.insert(0, args.env_file)
    provider = args.search
    if provider == "auto":
        provider = "ddg"
        for p, var in (("brave", "BRAVE_API_KEY"), ("tavily", "TAVILY_API_KEY"), ("searxng", "SEARXNG_URL")):
            try: read_key(var); provider = p; break
            except SystemExit: pass
    if provider == "searxng":
        try: SEARCH_KEY = read_key("SEARXNG_URL")
        except SystemExit: SEARCH_KEY = "http://localhost:8888"
    elif provider != "ddg": SEARCH_KEY = read_key("BRAVE_API_KEY" if provider == "brave" else "TAVILY_API_KEY")
    SEARCH_PROVIDER = provider
    print(f"busca web: {provider} | planejador: {args.planner}", flush=True)
    if provider == "searxng": searx_warmup(SEARCH_KEY)
    niches = {n["id"]: n for n in json.load(open(os.path.join(HERE, "plans.json"), encoding="utf-8"))["niches"]}
    if args.pais:
        for n in niches.values():
            n["profile"] = dict(n["profile"], pais=args.pais, pais_codigo=(args.pais_codigo or "").upper() or None)
    seq = [("aeroespacial", "run 1"), ("agronomia", "run 1"), ("enfermagem", "run 1"), ("aeroespacial", "run 2")]
    only = [x.strip() for x in args.only.split(",")] if args.only else None
    price = None
    if args.planner_preco:
        try: price = tuple(float(x) for x in args.planner_preco.replace(";", ",").split(","))[:2]; assert len(price) == 2
        except Exception: sys.exit("--planner-preco invalido: use ENTRADA,SAIDA em US$ por 1M tokens, ex.: 0.40,1.60")
    planner = Planner(args.planner_model, price) if args.planner == "openai" else None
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
        print(f"   total {run['marcos']['fim_s']} s | fontes validas {f['aceitos_com_vagas']} (aceitas {f['aceitos']}) | vagas {f['vagas_coletadas']} | relevantes {f['relevantes']} "
              f"| US$ {run['custo']['usd']:.5f} | req {run['requisicoes']['total']} | jev acumulado US$ {jev.cost():.5f}", flush=True)
        f2 = f.get("fase2") or {}
        if f2.get("executada"):
            print(f"   fase 2: parou por {f2['parou_por']} | {f2['rodadas']} rodadas | +{f2['vagas_novas']} vagas | compativeis {f['fase1']['relevantes_compativeis']} -> {f['relevantes_local_ok']} "
                  f"| {f2['duracao_s']} s | US$ {f2['usd']:.5f}", flush=True)
        fx_ = f.get("flex") or {}
        if fx_.get("executada"): print(f"   flexibilizacao: {fx_['total']} vagas por passo {dict(zip(range(len(fx_['por_passo'])), fx_['por_passo']))} | {fx_['consultas']} consultas | {fx_['duracao_s']} s | US$ {fx_['usd']:.5f}", flush=True)
        fa_ = f.get("fontes_aprendidas") or {}
        if fa_.get("usadas"): print(f"   fontes aprendidas: {fa_['usadas']} usadas, {fa_['com_vagas']} com vagas, {fa_['relevantes']} relevantes", flush=True)
        out = {"gerado_em": datetime.datetime.now().isoformat(timespec="seconds"), "user_agent": UA, "estimativas": EST,
               "busca": provider, "ranking": ranking_flags(),
               "jev": {"modelo": JEV_MODEL, "tokens_in": jev.tokens, "usd": round(jev.cost(), 6), "teto_usd": JEV_BUDGET_USD},
               "runs": runs}
        json.dump(out, open(os.path.join(HERE, args.out), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        if jev.cost() > JEV_BUDGET_USD:
            print("ABORTADO: teto de gasto do Jev atingido"); break
        time.sleep(3)

if __name__ == "__main__":
    main()
