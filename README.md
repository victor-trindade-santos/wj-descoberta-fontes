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
