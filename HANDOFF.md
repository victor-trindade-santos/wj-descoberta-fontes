# HANDOFF — descoberta de fontes por perfil (WatchJobs)

Briefing para retomar em um chat novo. Estado: v8.7 (ver `git log`), branch `main`. Último teste real: teste em massa v8.6 (25% de acerto, 30/119; `massa/`). A v8.7 corrige as 5 causas achadas nele (README v8.7, seção 5 item 12) e foi testada só localmente (Jev simulado). Próximo passo: rerun real com `--so` em ~10 perfis e depois o lote inteiro.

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
Flags úteis: `--sem-fontes` (ignora toda a memória), `--sem-esperas` (ignora só as esperas), `--sem-cache`, `--sem-flex`, `--planner file` (usa `plans.json`), `--planner-model`.

Teste em massa (120 perfis estratificados + 20 repetições; critério: ≥ 10 compatíveis ao fim da fase 2):
```powershell
python teste_massa.py --planner openai                 # ~2-2,5 h, ~US$ 0,60; retoma se interrompido
python teste_massa.py --analisar                       # massa/relatorio-massa.html + massa/runs.zip (commitar os dois e massa/resumo.jsonl)
```
`--sim` valida o lote sem Jev nem OpenAI (caches isolados em `massa-sim/`); `--so id1,id2` roda só alguns perfis.
Os relatórios commitados ficam em `relatórios\relatorio-descoberta{N}.html`. O usuário (Victor) roda em outra máquina, faz commit do HTML e pede para você avaliar.
Ler um relatório: `m=re.search(r'const D\s*=\s*',html); D=json.JSONDecoder().raw_decode(html,m.end())[0]`; `D['runs'][i]` tem `candidatos, consultas, rastro, funil, marcos, plano_uso, vagas`.

## 3. Pipeline (descoberta.py, ~2.800 linhas)
- **E2** planejador (OpenAI gpt-4.1-mini) ou banco de sinônimos / `plans.json`: termos, empregadores, consultas.
- **E3a** busca na API do Gupy. **E3b** busca web (SearXNG; Brave/Tavily opcionais).
- **E4** consolida candidatos (domínios, slugs Gupy, fontes aprendidas) e aplica política de ignorados e memória de esperas.
- **E5** sonda cada candidato (robots, páginas, detecção de lista de vagas), numa fila por prioridade (`PrioPool`: busca web/aprendidas → plano IA → slugs Gupy) com prazo adaptativo à latência. **E6** coleta as vagas.
- **E7** Jev classifica o fit (OpenAI). Depois: **fase 2** (mais fontes/páginas até a meta) e **flex** (v8: relaxa filtros em 5 passos, cortes 0,70/0,65/0,60/0,55/0,50, não conta no `fim_s`).
- Memória: `cache_fontes.json` e `cache_areas.json` (gitignored). Fontes aprendidas guardam `entradas` por UF (v8.7; só página de lista). Esperas ("seca") dobram de 24 h até 30 dias (tipo "filtro": teto de 72 h).
- Constantes: `PROBE_DEADLINE=10.0`, `PROBE_PAR=8`, `PROBE_PAGE_BUDGET=8`, `PROBE_MAX_PAGES=5`, `PROBE_LAT_K=5`, `PROBE_DEADLINE_MAX=15.0`, `REPROBE_MOTIVOS`, `REPROBE_FATOR=1.5`, `FASE1_ALVO_S=35.0`, `SECA_FILTRO_MAX_H=72`, `GUPY_SLUG_GUESS=False`, `SYN_FIT_2A=False` (v8.5), `SEARX_RETRY_S=(4.0,8.0)`, `LEARNED_MAX=6`, `FONTE_SEM_VAGA_MAX=3`.
- Observabilidade: `run.rastro` (cada requisição: `t, ms, etapa, fonte, url, status, erro, como, achou, para`) e a seção "Rastro da busca" do relatório.

## 4. Histórico recente (compatíveis em Enfermagem)
| Relatório | Compatíveis | Observação |
|---|---|---|
| R6 | 21 | |
| R8 | 16 | |
| R9 | 8 | |
| R10 | 8 | |
| **R11** | **11** | melhor recente, graças a `melhoresempregos.com` e `trabalhabrasil.com.br`. Correção: `selecao.go.gov.br` foi rejeitado no R11 e `goiania.go.gov.br` foi aceito por um feed de notícias (fit ~0,02, falso positivo) |
| R12 | 9 | |
| R13 | 5 | SearXNG devolveu 0/5 (cold start + suspensão do motor) |
| R14 | 5 | busca web OK; BNE e Trabalha Brasil rejeitados por sondagem pela home |
| **R15** | **9** | cache zerado; 3 fontes; fase 1 = 6, fase 2 = +3; fase 2 terminou em 53 s |

Correções já feitas: v8.1 (rastro, `entrada`, retry), v8.2 (SearXNG com Bing/Yahoo, aquecimento, retry escalonado), v8.3 (re-sondagem pela URL da busca, `robots` único por site, motivo das esperas no relatório), v8.4 (itens 1–4 e 6–7 abaixo; detalhes no README).

## 5. Problemas do R15 e o que a v8.4 fez
1. **Latência** (mediana 2,5 s por requisição E5): prazo agora adaptativo (5 × mediana, 10–15 s). Feito.
2. **Timeouts** (`goias.gov.br`, `adzuna`, `ovg`, `goianesia`): parte era fila FIFO (os `.gov.br` da busca esperavam 7–12 s por slot atrás de slugs chutados) e `robots.txt` baixado 2–3×; `goias.gov.br` tinha feed, mas a espera pelo sitemap consumia o prazo. Feito: fila por prioridade, robots 1×, feed antes do sitemap. Teste ao vivo: `goias.gov.br` aceito por feed; os outros 3 agora terminam como `sem_vagas_legiveis_por_maquina` dentro do prazo (não têm vaga legível).
3. **`selecao.go.gov.br`** não é problema de prazo: a exploração termina com 2 páginas sem links de vaga, e ele nunca entregou (nem no R11). Aberto, baixa prioridade.
4. **Domínios inventados**: o plano do R15 veio do banco `plano_base` (`cache_areas.json`), não da IA. Feito: domínio inexistente é removido do banco; slugs Gupy vão para o fim da fila.
5. **Tempo**: critério de 40 s vale para a **fase 1** (`fim_s`), decidido com o Victor. Re-sondagem só se couber até 35 s.
6. **Esperas**: teto de 72 h para o tipo "filtro" e `--sem-esperas`. Feito.
7. **Gupy**: em Goiás há ~28 vagas de enfermagem no total (`enfermagem` 21, `enfermeiro` 8; especialidades dão 0). A API exige todas as palavras, então mais termos não ajudam. Feito: poda de termos redundantes (8 → ~3 consultas). Nacional não serve (vagas fora do local).
8. Re-sondagem (v8.3 e a nova por "promissora") ainda não disparou em relatório real.
9. Teste local da v8.4 (planner `file`, Jev simulado, SearXNG com bing/google): `fim_s` 22–24 s, 9–10 fontes válidas. Não comparável ao R15 (outro planejador e outros resultados de busca).

10. **v8.5 (plano e sinônimos, medido nos R2–R15)**: slugs Gupy chutados e 2ª classificação do Jev com sinônimos desligados (custo sem retorno). Domínios do plano mantidos (inventados custam 0,1–0,3 s; `raizen.com` rendeu no agro). Sinônimos só ajudam na Gupy pela palavra comum (`enfermeiro`). As 26 vagas da Gupy em GO são as mesmas do R6 ao R15; a queda de 15 para 5 compatíveis é o teto de técnico (`TIER_CAP`), não perda de fonte.
11. **v8.6**:
   - Bug: `UF_NAMES` só tinha GO, então toda vaga fora de Goiás era marcada como incompatível com o local (perfis de outras UFs ficavam com 0 compatíveis). Corrigido para as 27 UFs; 17 casos testados.
   - Criado o `teste_massa.py`. Na validação simulada, 99% das compatíveis vieram da Gupy, mas a causa foi o ambiente: o SearXNG desta máquina, só com Bing, devolve o mesmo top-5 genérico para qualquer consulta. O lote agora marca a busca como degradada (2+ consultas com o mesmo top-5) e tira esses perfis da taxa. Nos reais R6–R15, a busca web entregou de 0 a 6 compatíveis por execução de enfermagem. Só o teste em massa real diz se ela funciona em outras áreas e regiões.
12. **v8.7** (teste em massa real v8.6: 25%):
   - Jev: na fase 1 só vai ao Jev vaga com radical da área no título ou local ok (poupa 7.179/13.530 classificações, mantém 788/788 compatíveis); o que sobra do teto vai para um backlog que a fase 2 classifica primeiro.
   - E4: resultado da busca sem cidade/UF nem área é ignorado (busca degradada do Bing; barra hapvida/grupogr/ambev); consultas marcadas `degradada`.
   - Memória: `entradas` por UF, só páginas de lista; URL local da busca atual vence a aprendida.
   - Extratores de lista: BNE, Trabalha Brasil e microdados `JobPosting`; até 3 páginas por lista.
   - `teste_massa --analisar`: tabela de domínios genéricos entre perfis.
   - A/B simulado: enfermagem Recife 23 → 50, psicologia Anápolis 3 → 18; tempo da fase 1 igual.

## 6. Ideias pendentes
- Validar domínios do plano de IA (DNS barato) antes de sondar, ou tirar a IA da geração de domínios e usar só busca web.
- O limite de 20 candidatos sondados (`MAX_CANDIDATES`) pode adiar `.gov.br` úteis quando a busca traz muito ruído (`nfe.fazenda.gov.br`, `receitafederal`…); visto no teste local com planner `file`.
- Gupy no Brasil inteiro só ajuda o flex (vagas fora do local). Mais vagas locais têm de vir de outras fontes (portais regionais, concursos/seletivos, ATS de hospitais).
- Extratores para `rhgestor` e `sistemapeoplenet` (ATS de hospitais de Goiânia achados por consultas web de especialidade: Santa Bárbara, ACCG, Santa Casa). Verificar robots/ToS antes.
- Coleta por famílias adjacentes (flex passo 4 não traz vagas novas); Workday por empresa (Adzuna/Jooble descartados: pagos); blocklist de termos genéricos.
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
- `README.md`: seções v4 a v8.7. `relatórios\`: HTML dos relatórios 1 a 15. `massa\`: teste em massa v8.6 (resumo, relatório, runs.zip).
