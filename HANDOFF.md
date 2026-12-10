# HANDOFF — descoberta de fontes por perfil (WatchJobs)

Briefing para retomar em um chat novo. Estado: commit `59c37cd` (v8.3 + relatório 15), branch `main`.

## 1. Objetivo
Protótipo em Python que, dado um perfil (área, nível, modo, cidade/UF), descobre fontes de vagas e coleta vagas relevantes.
Critérios de sucesso **por perfil**:
- ≥ 3 fontes válidas
- ≥ 10 vagas relevantes (fit do Jev ≥ 0,7) compatíveis com local e modo do perfil
- ≤ 40 s (`fim_s` da fase 1)
- custo < US$ 0,02

Perfis em `plans.json`: aeroespacial, agro, **enfermagem** (PLENO, presencial, Goiânia/GO). Enfermagem é o perfil crítico.
Contexto maior: o produto é o WatchJobs (backend Kotlin em `C:\poc\watchjobs-backend`, frontend KMP em `C:\poc\watchjobs-frontend`). Este protótipo é um repo à parte e não toca nesses dois.

## 2. Como rodar
```powershell
git pull
docker compose -f docker-compose.searxng.yml up -d          # SearXNG em http://localhost:8888
Remove-Item cache_fontes.json -ErrorAction SilentlyContinue   # opcional: zera esperas/fontes aprendidas
python descoberta.py --planner openai --search searxng --only "enfermagem#run 1"
python gerar_relatorio.py                                     # gera o HTML do relatório
```
Flags úteis: `--sem-fontes` (ignora toda a memória), `--sem-cache`, `--sem-flex`, `--planner file` (usa `plans.json`), `--planner-model`.
Os relatórios commitados ficam em `relatórios\relatorio-descoberta{N}.html`. O usuário (Victor) roda em outra máquina, faz commit do HTML e pede para você avaliar.
Ler um relatório: `m=re.search(r'const D\s*=\s*',html); D=json.JSONDecoder().raw_decode(html,m.end())[0]`; `D['runs'][i]` tem `candidatos, consultas, rastro, funil, marcos, plano_uso, vagas`.

## 3. Pipeline (descoberta.py, ~2.400 linhas)
- **E2** planejador (OpenAI gpt-4.1-mini) ou banco de sinônimos / `plans.json`: termos, empregadores, consultas.
- **E3a** busca na API do Gupy. **E3b** busca web (SearXNG; Brave/Tavily opcionais).
- **E4** consolida candidatos (domínios, slugs Gupy, fontes aprendidas) e aplica política de ignorados e memória de esperas.
- **E5** sonda cada candidato (robots, páginas, detecção de lista de vagas). **E6** coleta as vagas.
- **E7** Jev classifica o fit (OpenAI). Depois: **fase 2** (mais fontes/páginas até a meta) e **flex** (v8: relaxa filtros em 5 passos, cortes 0,70/0,65/0,60/0,55/0,50, não conta no `fim_s`).
- Memória: `cache_fontes.json` e `cache_areas.json` (gitignored). Fontes aprendidas guardam `entrada`. Esperas ("seca") dobram de 24 h até 30 dias.
- Constantes: `PROBE_DEADLINE=10.0`, `PROBE_PAR=8`, `PROBE_PAGE_BUDGET=8`, `PROBE_MAX_PAGES=5`, `REPROBE_MOTIVOS`, `SEARX_RETRY_S=(4.0,8.0)`, `LEARNED_MAX=6`, `FONTE_SEM_VAGA_MAX=3`.
- Observabilidade: `run.rastro` (cada requisição: `t, ms, etapa, fonte, url, status, erro, como, achou, para`) e a seção "Rastro da busca" do relatório.

## 4. Histórico recente (compatíveis em Enfermagem)
| Relatório | Compatíveis | Observação |
|---|---|---|
| R6 | 21 | |
| R8 | 16 | |
| R9 | 8 | |
| R10 | 8 | |
| **R11** | **11** | melhor recente; `selecao.go.gov.br` e `goiania.go.gov.br` entregavam |
| R12 | 9 | |
| R13 | 5 | SearXNG devolveu 0/5 (cold start + suspensão do motor) |
| R14 | 5 | busca web OK; BNE e Trabalha Brasil rejeitados por sondagem pela home |
| **R15** | **9** | cache zerado; 3 fontes; fase 1 = 6, fase 2 = +3; fase 2 terminou em 53 s |

Correções já feitas: v8.1 (rastro, `entrada`, retry), v8.2 (SearXNG com Bing/Yahoo, aquecimento, retry escalonado), v8.3 (re-sondagem pela URL da busca, `robots` único por site, motivo das esperas no relatório).

## 5. Problemas abertos (R15)
1. **Latência**: mediana de 2,5 s por requisição E5 (p90 3,4 s). Em R14 era 2,1 s. Com `PROBE_DEADLINE=10 s` cabem ~4 requisições sequenciais por fonte.
2. **Timeouts**: `goias.gov.br`, `adzuna.com.br`, `ovg.org.br`, `goianesia.go.gov.br` (rejeitados por timeout, 1–2 páginas lidas).
3. **`sem_vagas_legiveis_por_maquina`** com só 2 páginas lidas: `selecao.go.gov.br`, `saude.goiania.go.gov.br`, `hospitalsaolucasgoiania.com.br`. O primeiro entregou no R11, então provavelmente o prazo corta cedo.
4. **Planejador de IA** inventa domínios: os 6 empregadores do plano no R15 deram `dominio_inexistente` (`hc.ufg.br`, `hugo.go.gov.br`, `unimedgo.com.br`…) e slugs Gupy inexistentes. Consome sondagens e tempo.
5. **Tempo total**: fase 1 = 28 s, mas a fase 2 termina em ~53 s. Decidir se o critério de 40 s usa a fase 1 ou o total.
6. **Memória de esperas** pune testes repetidos (24 h dobrando). Não foi exercitada no R15 (cache zerado). Não se sabe por que `goiania.go.gov.br` e `selecao.go.gov.br` ficaram em espera nos R12 a R14; o relatório novo registra o motivo, mas o R15 não tinha esperas.
7. **Gupy**: poucos termos úteis (`enfermagem` 21 vagas/1 relevante; `enfermeiro` 7/4). Só 8 consultas.
8. A re-sondagem do v8.3 foi reproduzida só em teste local com memória semeada; no relatório real ainda não disparou.

## 6. Ideias pendentes
- Prazo de sondagem adaptativo à latência medida (ex.: `max(10, k × mediana)`), e mais páginas para fontes promissoras.
- Validar domínios do plano de IA (DNS/HEAD barato) antes de sondar, ou tirar a IA da geração de domínios e usar só busca web.
- Teto para esperas do tipo "filtro" e flag de teste que ignore só as esperas.
- Ampliar o Gupy para o Brasil inteiro quando o estado esgotar; um termo por palavra na escada do Gupy.
- Coleta por famílias adjacentes (flex passo 4 não traz vagas novas); Workday por empresa; Adzuna/Jooble via API; blocklist de termos genéricos.
- LinkedIn, Indeed, Glassdoor e Catho estão fora por política/ToS (ignorados por `ignorado por politica`). Não tentar contornar.

## 7. Restrições do ambiente
- Rede corporativa: usar `requests` com `truststore.inject_into_ssl()`; **nunca `curl.exe`**. `PYTHONIOENCODING=utf-8`.
- Dentro do SearXNG (Docker), DuckDuckGo e Yahoo falham por SSL da CA corporativa nesta máquina; na máquina do Victor os motores são bing, duckduckgo e yahoo (Google CSE leva `too many requests`). Latência ~1,5–2,5 s por requisição em ambas.
- Nesta máquina não há chave OpenAI. Para testar, simule `d.Jev.ask` (fit 0,8 se "enfermeir" estiver no texto, senão 0,1). Esses números NÃO equivalem aos do Jev real.
- WSL limitado a 3 GB (`C:\Users\A0179601\.wslconfig`). O container SearXNG pode estar rodando: `docker compose -f docker-compose.searxng.yml down`.
- Matar processos só por PID. Não fazer push nos repos de backend/frontend sem aprovação. Não ler o `.env` do backend.
- Rodar `py_compile` depois de cada edição.

## 8. Como trabalhar com o Victor
- Português do Brasil, respostas de até ~100 palavras, tabelas pequenas são bem-vindas.
- Verifique antes de afirmar: ele já foi prejudicado por hipóteses não verificadas. Mostre o dado (relatório, rastro, teste reproduzido).
- Ele faz o commit do relatório; faça `git pull` e leia o `relatorio-descoberta{N}.html` (a seção "Rastro da busca" e a tabela de esperas).
- Não relaxe o critério de aceite (fit ≥ 0,7); o flex só complementa.

## 9. Arquivos
- `descoberta.py`: motor. `gerar_relatorio.py`: relatório HTML. `plans.json`: perfis de fallback.
- `searxng/settings.yml` e `docker-compose.searxng.yml`: SearXNG local.
- `README.md`: seções v4 a v8.3. `relatórios\`: HTML dos relatórios 1 a 15.
