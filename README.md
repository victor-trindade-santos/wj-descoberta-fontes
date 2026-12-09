# WatchJobs: teste de descoberta de fontes por perfil

Protótipo que mede **o tempo real de cada etapa** da arquitetura "descoberta de fontes por perfil" para nichos desconhecidos
(ex.: Engenharia Aeroespacial, Agronomia em Goiânia, Enfermagem em Goiânia). Não toca em nenhum banco de produção.

Etapas medidas: E0 ficha, **E2 planejador por IA (opcional)**, E3a Gupy portal, E3b busca web, E4 filtro de domínios,
E5 sondagem (robots, JSON-LD, ATS), E6 coleta imediata, E7 relevância (Jev). E1 (resposta imediata do corpus) não é medida.

## Requisitos

- Python 3.10+
- `pip install -r requirements.txt`
- Chaves (variável de ambiente **ou** arquivo `.env` ao lado do script, nunca commitado):
  - `TYPESAFE_API_KEY`: Jev, classificador de relevância (E7). Obrigatória.
  - `OPENAI_API_KEY`: só com `--planner openai`.
  - Busca web (E3b), opcional; escolha uma: **SearXNG local (gratuito, sem chave, sem cota)**, `TAVILY_API_KEY` (1.000 créditos grátis/mês, sem cartão) ou `BRAVE_API_KEY` (US$ 5 grátis/mês, exige cartão). Sem nenhuma, usa o HTML do DuckDuckGo, que bloqueia.

Exemplo de `.env`:

```
TYPESAFE_API_KEY=...
OPENAI_API_KEY=...
BRAVE_API_KEY=...
```

## Uso

```bash
# 1) plano de plans.json (E2 NÃO medido; é o modo usado no relatório de exemplo)
python descoberta.py

# 2) E2 medido de verdade: o plano é gerado pela OpenAI a partir do perfil
python descoberta.py --planner openai
python descoberta.py --planner openai --planner-model gpt-4.1-mini

# busca web 100% gratuita: SearXNG local (precisa do Docker)
docker compose -f docker-compose.searxng.yml up -d
python descoberta.py --planner openai --search searxng   # SEARXNG_URL opcional (padrão http://localhost:8888)

# busca web por API (o DuckDuckGo bloqueia)
python descoberta.py --planner openai --search brave
python descoberta.py --planner openai --search tavily

# só algumas execuções
python descoberta.py --planner openai --only "aeroespacial#run 1,enfermagem#run 1"

# gerar o relatório interativo (abre o HTML no navegador)
python gerar_relatorio.py
```

Opções de `descoberta.py`: `--planner {file,openai}`, `--planner-model`, `--search {auto,ddg,brave,tavily,searxng}` (auto = Brave se houver chave, senão Tavily, senão SearXNG se SEARXNG_URL, senão DuckDuckGo), `--only`, `--env-file`, `--out` (padrão `results.json`).
Opções de `gerar_relatorio.py`: `--in` (padrão `results.json`), `--out` (padrão `relatorio-descoberta.html`).

Com `--planner openai` o E2 entra no tempo total e no custo; se a chamada falhar, o script usa o plano de `plans.json`,
registra o erro no relatório e segue.

## Critério de sucesso do teste

≥ 3 fontes válidas e ≥ 10 vagas relevantes (fit ≥ 0,7) em ≤ 40 s, com custo < US$ 0,02 por busca.

## Cuidados

- Sem chave de busca, o E3b usa o HTML do DuckDuckGo, que costuma devolver desafio anti-bot (o script não contorna e
  registra "BLOQUEADO"). Use `--search brave` ou `tavily`.
- Rede corporativa pode bloquear OpenAI/APIs; o script usa `truststore` para aceitar o certificado do sistema.
- Educado com os sites: User-Agent identificado, respeito ao robots.txt, 1 requisição por segundo por host na coleta e no máximo 2,5 por segundo na sondagem (E5).
- Teto de gasto do Jev: US$ 0,05 por execução do script.
- A pasta `exemplo/` traz o resultado e o relatório da medição anterior (E2 não medido, DuckDuckGo bloqueado).
  `results.json` e `relatorio-descoberta.html` gerados por você ficam fora do git (`.gitignore`).

## Mudanças da v2 (após a 1ª medição em outra máquina)

- E3a (portal Gupy): a API exige TODAS as palavras do termo; agora os termos são curtos (sem "vagas"/"emprego", cidade e nível), com escada de relaxamento, filtro por UF e busca pela área já em paralelo ao E2.
- E4/E5: o plano dispara a sondagem de imediato (8 em paralelo, prazo de 10 s, até 20 candidatos); resultados da busca web entram por prioridade (ATS e páginas de carreira antes de universidades/blogs); os palpites de slug `slug.gupy.io` (verificados por GET, sem palavras genéricas como "grupo") não contam no teto.
- Busca web básica (a partir do perfil) e Gupy saem em t=0, junto com o E2; o E7 classifica as vagas de cada fonte assim que chegam (até 100 vagas, 8 em paralelo).
- Gupy: se a busca no estado do perfil achar menos de 10 vagas, repete em todo o Brasil (vagas marcadas como fora do local).
- Pulos por bloqueio não esperam mais 1 s; o E2 registra o tempo do servidor (`openai-processing-ms`) e as tentativas.

## Mudanças da v3 (após a 3ª medição)

- Sondagem (E5) paralela por candidato: páginas (3 por vez), home e sitemap são lidos ao mesmo tempo, e a URL do resultado da busca vai direto quando já parece página de vagas. A cortesia por host na sondagem passou de 1 para 2,5 req/s (a coleta continua em 1 req/s).
- Correção: o relatório mostrava 0 páginas lidas em quase todas as sondagens (contador não era preenchido).
- Desistência antecipada na sondagem: se a URL do resultado (já com cara de vagas) foi lida e não tem ATS, JSON-LD, feed nem lista de vagas legível (página estática, sem sinal de lista), a sondagem para ali — sem caminhos "chutados", sem sitemap e sem várias páginas — com o motivo `sem_vagas_legiveis_por_maquina` ("desistência antecipada"). Também caíram: orçamento por sondagem de 10 para 8 s, páginas de 6 para 5, caminhos chutados para 3 (`/carreiras`, `/trabalhe-conosco`, `/vagas`) e só se a home não tem links; sitemap só quando necessário. Medido em 10 páginas "trabalhe conosco" (hospitais, universidades, fábricas): antes 5–11 s e 7–10 requisições por site (1 estourou os 10 s); depois 1,2–5,9 s e 1–3 requisições. Nos 13 sites do teste: 87 s → 36 s, e os controles com ATS continuaram aceitos. Limite conhecido: a requisição de robots.txt não entra nessa contagem.
- Novos coletores E6: **Workday** (API pública `POST https://{tenant}.wdN.myworkdayjobs.com/wday/cxs/{tenant}/{site}/jobs`, até 4 buscas de 2 palavras em paralelo, robots e 1 req/s por host respeitados; o slug agora é `tenant/wdN/site`, e se o site não aparece na página ele é descoberto pelo sitemap do robots.txt) e **Pandapé** (HTML server-side `a.card-vacancy`, só a 1ª página de resultados). Medido contra sites reais: GE Aerospace 36 vagas, Airbus 46, Applus (Pandapé) 13. As vagas de Workday de empresas globais vêm de vários países; o filtro de local fica com o Jev.
- **Solides** continua como LIMITACAO: a lista de vagas é carregada por uma API interna não documentada (sem DNS/permissão conhecida para uso público) e a página não traz as vagas no HTML/sitemap; não há forma confiável e permitida de coletar, então não contornamos.
- Sites de concursos públicos (`*concurso*` no host — jcconcursos, pciconcursos, qconcursos, concursosnobrasil… — e folhadirigida) entram no BLOCK_POLICY e ficam IGNORADO ("ignorado por política: site de concursos públicos…"). A mensagem de política não diz mais "(bloqueio/ToS)".
- Fonte válida = fonte ACEITA na sondagem **e** com ≥1 vaga coletada no E6 (`fonte_valida` no candidato). O funil mantém `aceitos` (aceitos na sondagem) e `aceitos_com_vagas` (fontes válidas); o critério "≥3 fontes válidas" do relatório usa a segunda, e o relatório mostra válidas/aceitas/sondadas e a tag "sem vagas".
