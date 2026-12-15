# HANDOFF — descoberta de fontes por perfil (WatchJobs)

Briefing para retomar em um chat novo. Estado: **v8.10** (ver `git log`), branch `main`. Último teste real: **massa v8.9** (`massa-v88/`, 268 perfis de 67 áreas + 45 repetições, 11/12): acerto 35% bruto, **43% (38/89) sem os runs afetados pela manutenção do BNE/Trabalha Brasil**; resultado e ressalvas na seção 6.7. **Próximos passos: seção 6.6, item 11 (cadastro de empresas fora da Gupy; Fase A parte 1 e A1 feitos; Fase B implementada, A/B não passou, flag desligada, item fechado como "memória apenas" (decisões P-019: 1A 2B 3B 4A 5B)); itens 5–10 feitos (`termos_curados.json` aprovado pelo Victor em 12/12; ranking de fontes em `ranking_fontes.json`).** Decisão do Victor: não rerodar a massa; seguir os itens 5–12 e fazer o teste final (item 13) no fim. B, C e E (seção 5, item 13) entram no item 6.6-12: **P-022 = 1A 2A 3A 4A 5A (B e E cortadas, C sem reserva, sementes religadas se o A/B passar, A/B com cassete); passo 1 (cassete) e passo 2 (C, +6,6% de compatíveis no A/B com cassete) feitos; A/B inicial de sementes com C: −3,2%, não passou; passo 4b (`city_match` na `_chave` do Jev, decisão 3A) testado e REVERTIDO (P-026, 1B: +0,7% no total, mas varejo SP −14%; também não salvou as sementes, −2,9%); P-026 2A implementada (`SEMENTE_JEV_MAX = 10`): A/B novo passou no total (−0,91%), mas falhou por perfil (administração Fortaleza −17,5%); P-043 1A: limite mantido sob a flag, sementes desligadas; sementes continuam desligadas.**

## 1. Objetivo
Protótipo em Python que, dado um perfil (área, nível, modo, cidade/UF), descobre fontes de vagas e coleta vagas relevantes.
Critérios de sucesso **por perfil**:
- ≥ 3 fontes válidas
- ≥ 10 vagas relevantes (fit do Jev ≥ 0,7) compatíveis com local e modo do perfil
- ≤ 40 s (`fim_s` da fase 1 = 1ª entrega; v8.8: fecha na meta ou em 40 s, sem cancelar o trabalho em voo)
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
Flags úteis: `--sem-fontes` (ignora toda a memória), `--sem-esperas` (ignora só as esperas), `--sem-cache`, `--sem-flex`, `--planner file` (usa `plans.json`), `--planner-model`, `--sem-ranking` (ignora `ranking_fontes.json`: nem evitar nem sementes), `--com-prioridade-area` (liga as sementes do ranking por área, desligadas por padrão; cada semente tem teto de 10 vagas no Jev; `--sem-prioridade-area` força desligar), `--sem-fila-jev` (Jev em FIFO por lote, sem a fila global com troca no teto do item 6.6-12).

Teste em massa (268 perfis de 67 áreas + 45 repetições = 313 runs; critério: ≥ 10 compatíveis ao fim da fase 2):
```powershell
python teste_massa.py --planner openai --sem-esperas --teto-total 1.5   # ~4-5 h, ~US$ 0,70; retoma se interrompido
python teste_massa.py --analisar                       # <pasta>/relatorio-massa.html + runs.zip (commitar os dois, resumo.jsonl e lote.json)
```
- A pasta padrão é `LOTE_PADRAO` em `teste_massa.py` (hoje `massa-v88`, que já tem a v8.9). **Para o teste final, troque `LOTE_PADRAO` (ex.: `massa-v810`) ou passe `--dir`.** `lote.json` trava a retomada se o conjunto de perfis mudou ou se a pasta é de lote antigo.
- O lote não roda `--analisar` sozinho; é sempre um 2º comando. O lote bloqueia a suspensão do Windows e checa BNE/Trabalha Brasil antes de cada perfil (`sentinela`).
- Antes do teste final na máquina do Victor, se a memória de fontes tiver sido afetada por manutenção: `python limpar_cache_fontes.py --hosts bne.com.br,trabalhabrasil.com.br --restaurar-de massa-v88/runs.zip` (backup automático; já rodado em 11/12).
`--sim` valida o lote sem Jev nem OpenAI (caches isolados em `massa-sim/`; essa pasta tem resumo antigo sem `lote.json`, então apague-a ou use `--dir`); `--so id1,id2` roda só alguns perfis.
Os relatórios commitados ficam em `relatórios\relatorio-descoberta{N}.html`. O usuário (Victor) roda em outra máquina, faz commit do HTML e pede para você avaliar.
Ler um relatório: `m=re.search(r'const D\s*=\s*',html); D=json.JSONDecoder().raw_decode(html,m.end())[0]`; `D['runs'][i]` tem `candidatos, consultas, rastro, funil, marcos, plano_uso, vagas`.

## 3. Pipeline (descoberta.py, ~2.800 linhas)
- **E2** planejador (OpenAI gpt-4.1-mini) ou banco de sinônimos / `plans.json`: termos, empregadores, consultas.
- **E3a** busca na API do Gupy. **E3b** busca web (SearXNG; Brave/Tavily opcionais).
- **E4** consolida candidatos (domínios, slugs Gupy, fontes aprendidas e, com `--com-prioridade-area`, sementes do ranking por área) e aplica política de ignorados, a lista "evitar" do `ranking_fontes.json` (item 6.6-10; o host evitado ocupa a posição no teto sem ser sondado) e memória de esperas.
- **E5** sonda cada candidato (robots, páginas, detecção de lista de vagas), numa fila por prioridade (`PrioPool`: lista montada dos agregadores/busca web/aprendidas → plano IA → slugs Gupy) com prazo adaptativo à latência. **E6** coleta as vagas.
- **E7** Jev classifica o fit (OpenAI), numa fila global por prioridade (`JEV_FILA`, item 6.6-12 C: `PrioPool` com `JEV_PAR` workers; com o teto de `MAX_JOBS_E7` cheio, a vaga melhor troca a pior pendente; `--sem-fila-jev` volta ao FIFO por lote). Depois: **fase 2** (mais fontes/páginas até a meta) e **flex** (v8: relaxa filtros em 5 passos, cortes 0,70/0,65/0,60/0,55/0,50, não conta no `fim_s`).
- Memória: `cache_fontes.json` e `cache_areas.json` (gitignored). Fontes aprendidas guardam `entradas` por UF (v8.7; só página de lista). Esperas ("seca") dobram de 24 h até 30 dias (tipo "filtro": teto de 72 h).
- Constantes: `PROBE_DEADLINE=10.0`, `PROBE_PAR=8`, `PROBE_PAGE_BUDGET=8`, `PROBE_MAX_PAGES=5`, `PROBE_LAT_K=5`, `PROBE_DEADLINE_MAX=15.0`, `REPROBE_MOTIVOS`, `REPROBE_FATOR=1.5`, `FASE1_ALVO_S=35.0`, `FASE1_MAX_S=40.0` (v8.8), `SECA_FILTRO_MAX_H=72`, `GUPY_SLUG_GUESS=False`, `SYN_FIT_2A=False` (v8.5), `SEARX_RETRY_S=(4.0,8.0)`, `LEARNED_MAX=6`, `FONTE_SEM_VAGA_MAX=3`.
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
13. **Rerun real v8.7** (10 perfis + 2 repetições, commit b307a0f, `massa-v87/`; comparar com `massa/` = v8.6):
   - 7/10 perfis com ≥ 10 compatíveis (v8.6: 1–2/10). O ganho veio do BNE, do Trabalha Brasil e do Melhores Empregos. "Compatível" é por UF (`local_check`); só na cidade, 5/10 (direito 11, enfermagem 33, Manaus 23, Fortaleza 23, Anápolis 18).
   - `fim_s` > 40 s em 4 runs: enfermagem Recife 47,5; psicologia Anápolis r1 52,4; adm Florianópolis 41,4; fisio Manaus 40,7. Os 7 que acertaram chegaram à 10ª compatível (`e7_end_s`) entre 13,9 e 37,0 s.
   - **O rabo não é só o Jev.** Última requisição E5/E6 vs último Jev: Recife 44,9/47,5; Anápolis r1 48,0/52,4; adm 41,4/33,5 (só E5/E6); Manaus 40,3/40,7. Causas medidas:
     - (a) A re-sondagem só dispara no `reprobar()` depois de `wait(pfuts)`, isto é, quando **todas** as sondagens acabam. Exemplos: o melhoresempregos de Anápolis r1 gastou 10 s só no `robots.txt` (7,1 s no apex com 301 + 3,1 s), foi re-sondado só em 43,8 s, aceito em 1 s e trouxe 32 vagas; o trabalhabrasil de Recife estourou o prazo pela home em ~14 s e só foi re-sondado em 35,9 s, trazendo 50 vagas.
     - (b) Domínios do plano de IA e resultados de busca de posição 15–20 começam a ser sondados entre 25 e 31 s, com prazo de 12–15 s (vonk, neurovida, embraco, senior, saude.am.gov.br: todos com timeout).
     - (c) O Jev fica saturado (8 em voo) antes da meta: eng. elétrica 27 de 31,5 s; Manaus 19,8 de 37 s (br.trabajo.org ficou disponível em 25,7 s e só entrou no Jev em 35,8 s).
   - Simulação da fila do Jev (`e7_start/end` reais; disponibilidade = fim do E6/E3a; a FIFO reproduz o t10 real com até 2,5 s de folga). Com prioridade global (local ok + título da área primeiro), a meta chega antes: eng. elétrica 31,5 → 25,8; Manaus 37,0 → 31,8; nutrição Florianópolis 33,5 → 26,3; os outros ficam iguais. Com `JEV_PAR=16`: 23,3, 29,5 e 25,5 s, supondo a mesma latência da OpenAI (a medir).
   - **Propostas** (A implementada na v8.8; as demais pendentes):
     - A. **Feito (v8.8).** A fase 1 fecha (`fim_s` e contagem) quando `meta_count ≥ META` (no fim da classificação que fez a 10ª), em `FASE1_MAX_S = 40` s ou quando todo o trabalho acaba. Nada é cancelado: o que está em voo continua, soma no total e na decisão da fase 2. `funil.fase1.fechou_por` (`meta`/`prazo`/`concluida`), `compativeis_fim_trabalho` e `fim_trabalho_s`. `fim_s` passou a significar a **1ª entrega ao usuário**, não o fim do trabalho. Validado no `--sim` nos 3 caminhos.
     - B. Re-sondar assim que a sondagem é rejeitada (chamar a lógica do `reprobar()` no `probe_then_collect`), não só nos 3 pontos fixos. Os portais acima ficariam disponíveis por volta de 15 s em vez de 36–44 s. **Cortada (P-022, 1A; números na seção 6.6, item 12).**
     - C. Fila global por prioridade no `E7Stream`: trocar o `submit` por lote por uma `PriorityQueue` com 8 workers. **Feita sem reserva (P-022, 3A; item 6.6-12, passo 2): A/B com cassete +6,6% de compatíveis (556 → 592,5), nenhum perfil cai, t10 −1,2 s.**
     - D. (opcional) Não iniciar sondagem nova depois de `FASE1_ALVO_S − prazo`. Com A, esse corte vira só economia.
   - **3 perfis sem acerto: agronomia e fisio = falta oferta local; adm = termos e fontes errados (corrigido em 10/12).**
     - adm pleno Florianópolis (2; as 2 compatíveis são de Joinville e Blumenau, contadas pela UF; 0 na cidade). **Há oferta, mas a busca não chegou nela.**
       - Termos do planejador: "administração", "administrador financeiro/logístico/comercial/projetos". O mercado usa "analista/assistente administrativo" e "analista financeiro". Gupy ao vivo (10/12, filtro SC, Floripa nas 100 primeiras): "administracao" 7 em SC/0 Floripa; "administrador" 7/0; "administrativo" 77/14; "assistente administrativo" 29/6; "analista financeiro" 10/4 (inclui "Analista Financeiro Pleno").
       - As 6 fontes da busca com essas vagas na cidade foram ignoradas pela política de generalistas (Catho, InfoJobs, Vagas, Indeed, LinkedIn, Glassdoor).
       - BNE (40), Trabalha Brasil (30) e Empregos.com.br (1) entraram pela lista "auxiliar-administrativo", então só vieram auxiliares (fit 0,57–0,69, borderline correto para pleno).
       - A fase 2 gastou as 60 classificações na Gupy nacional p3–p8 ("administracao"), com 0 ganhas.
       - Proposta F: para a área Administração, gerar termos de cargo ("analista administrativo", "assistente administrativo", "analista financeiro") em vez de "administrador X", e, no BNE/Trabalha Brasil, ler também a lista do cargo do perfil, não só a URL que a busca trouxe. Não verificado: listas BNE ao vivo (a página não trouxe JSON-LD por `requests` simples).
     - agronomia sênior SP (8; r2 = 7): 6 na cidade. Outras 8 relevantes são home office (BNE `Home_Office`, Trabalha Brasil "Home-Office"), corretamente fora num perfil PRESENCIAL; 24 são de outra UF. A Gupy SP tem 5 vagas.
     - fisio estágio Joinville (7 = 4 na fase 1 + 3 na fase 2): 1 na cidade; a Gupy tem 0 em SC e 3 no Brasil. As 5 do BNE são "Fisioterapeuta" (duas dizem "aceitamos estagiários" ou "cursando os últimos períodos"). O banco de sinônimos gerou 6 consultas Gupy inúteis ("estagio fisioterapia musculos", "…cardiaca": 0 vagas, ~18 s).
   - **Desperdício da fase 2** (vale para os 3): 53–56 das 60 classificações (`FASE2_JOBS`) foram para vagas de outra UF (adm: Gupy nacional p3–p8; agronomia: BNE seguindo links nacionais e fora da área, como "auxiliar de produção" e "assistente comercial ?HomeOffice=True"). Proposta E: na fase 2, local ok/desconhecido primeiro no Jev, e o BNE/Trabalha Brasil só segue página da mesma lista (`?Page=N`). Ganho incerto: talvez +1–2 em agronomia, sem garantia de bater 10. **Cortada (P-022, 2A; números na seção 6.6, item 12).**

## 6. Análises de 10/12 e plano aprovado (próximos passos)
Base: `massa/` (v8.6, 140 runs), `massa-v87/` (12 runs), API pública da Gupy ao vivo e Novo CAGED. Scripts ad hoc (não versionados); refazer extraindo `runs.zip` para `%TEMP%`.

### 6.1 Termos de busca (Gupy, filtro na UF do perfil, v8.6)
| | usados | úteis (≥ 1 relevante nova) | 0 vagas na UF | só repetidas | novas sem relevante |
|---|---|---|---|---|---|
| nome da área (automático, `gupy_terms(prof, [])[0]`) | 140 | 97 (69%) | 40 (29%) | — | 3 |
| termos do planejador (com os encurtamentos da escada E3a) | 693 de 900 gerados | 224 (32%) | 214 (31%) | 115 (17%) | 140 (20%) |
- Só 59/140 perfis tiveram ≥ 1 termo do planejador útil. Das vagas novas trazidas por esses termos, 55% foram relevantes.
- "Errado" não é medível direto (0 na UF pode ser falta de oferta); o caso adm Florianópolis (seção 5, item 13) foi o único com contraprova.
- **Recontagem de 10/12 (agente, critério explícito: termo consultado no E3a com filtro de UF; útil = ≥ 1 vaga nova com `fit_class=relevante`) diverge desta tabela:** nome da área útil 82/140 (59%); planejador ~470 termos consultados (os "693" parecem ser os não podados: 900 − 210), ~72 úteis; relevantes entre as novas 28% (não 55%); perfis com ≥ 1 termo útil 60–63. A conclusão (termos do planejador rendem pouco) fica mais forte.

### 6.2 Entrada nos agregadores (BNE, Trabalha Brasil, Empregos.com.br, Melhores Empregos)
- **Não é a IA que escolhe**: `add()` (~linha 1316) usa a 1ª URL do host que aparece na busca (ou a entrada aprendida). Não há checagem de cargo/nível na URL. (Item 6.6-8, feito: agora a lista é montada com o termo da área + lugar do perfil; a URL da busca vira fallback.)
- Lista correta (local + área + nível compatível): v8.6 58–70% de 158 (a faixa depende de exigir todas as palavras da área ou uma); 22% sem o local. v8.7: 81% de 32, que geraram 247 das 248 compatíveis desses hosts; as 3 com nível conflitante são as de adm ("auxiliar-administrativo" para pleno).

### 6.3 De onde vêm as compatíveis e o que o motor de fato leu
| origem das compatíveis (fase 1 + 2) | v8.6 (960) | v8.7 (317) |
|---|---|---|
| Gupy portal | 93% | 18% |
| BNE/TB/Empregos/ME | 3% | 78% |
| Gupy de empresa | 2% | 1% |
| outros sites | 2% | 3% |
- Por run: 43–55 domínios na busca, ~18 sondados (teto 20), 6–7 aceitos.
- Dos 5.414 "outros sites" candidatos na v8.6, **só ~10% tiveram as vagas lidas** (v8.7: 7%). O resto é desconhecido: em espera 32%, generalista bloqueado 16%, sem vagas legíveis 13%, timeout 10%, adiado pelo teto 10%. Não dá para afirmar que esses sites não têm vagas; só uma auditoria com gabarito (navegador real + contagem manual, ~10 por categoria) mede a ineficácia.
- O motor não usa navegador (nada no projeto executa JS). "sem vagas legíveis" = sem ATS/JSON-LD/sitemap/feed.
- Por sistema (v8.6): Gupy de empresa 506 aceitas, 13.706 vagas, 23 compatíveis; Workday 27/881/0 relevantes; Pandapé 44/676/4; **Solides 28, InHire 14 e Lever 8 aceitas com 0 vagas.** Verificado no código (10/12): Solides e InHire **não têm leitor** (`detect_ats` os reconhece, mas não estão em `ATS_SUPPORTED`) e ainda assim são aceitos; o Lever tem leitor (`api.lever.co/v0/postings/{slug}`), esse sim pode estar quebrado.
- Achado: `vagas.solides.com.br/vagas/todas/<cidade>-<uf>` é um portal público de todas as empresas, com as vagas embutidas no HTML (formato Next.js, escapado); hoje o motor ignora como "busca degradada".
- **Empresas sugeridas pelo planejador (v8.6): 707 → 77 aceitas → 693 vagas → 0 relevantes.** 134 tinham domínio inexistente (inventado), 265 timeout.
- Empresas que usam Gupy já aparecem na busca da Gupy; procurá-las em outro ATS não rende (cada empresa usa 1 ATS).

### 6.4 Catálogo de áreas (aprovado pelo Victor): 30 atuais + 26 novas ≈ 56
- Base: Gupy ao vivo (vagas no Brasil por termo; mediana das 30 atuais = 320) e Novo CAGED nov/2025–out/2026 (ranking top 50 por admissões, tabulação de terceiros: https://ganhaquanto.com/rankings/profissoes-que-mais-contratam/; total oficial 26,56 mi admissões no período, sumário executivo do MTE de out/2026). Com as 20 novas abaixo, o catálogo cobre 82% das admissões do top 50 (~50% do total, piso).
- **Novas (20, Gupy):** Professor (só Fund. II/Médio por disciplina e Idiomas; o perfil precisa da disciplina), Varejo (operador de caixa, atendente de loja, repositor, açougueiro), Medicina, Serviços gerais/Limpeza, Qualidade, Recepção/Secretariado, Segurança do Trabalho, Gestão de Projetos, Produção industrial (auxiliar/operador de produção, operador de máquinas, embalador), Compras, Auditoria, Veterinária, Economia, Biomedicina, Portaria/Vigilância, Educação Física, Química, Garçom/Bar, Segurança da Informação, Fonoaudiologia.
- **Novas (6, CAGED):** Construção civil (servente, pedreiro; 1,15 mi), Lanchonete/alimentação (0,45 mi), Trabalho agropecuário (0,38 mi), Manutenção predial/zeladoria (0,22 mi), Frentista (0,22 mi), Soldagem/metalurgia (0,12 mi).
- **Professor:** infantil/Fund. I entram em Pedagogia; ensino superior vira termo adjacente da própria área ("professor de psicologia"); educação física entra em Educação Física.
- **Termos novos em áreas existentes:** Logística (estoquista, almoxarife, operador de empilhadeira, auxiliar de logística), Vendas (consultor de vendas, promotor), Manutenção (técnico de manutenção).
- Níveis válidos por área (ex.: servente e frentista sem "sênior"). Áreas atuais com volume baixo na Gupy (eng. mecânica 13, UX 16, eng. elétrica 19) podem ser termo errado; a validação dirá.

### 6.5 Decisões do Victor
- Termos: lista por área e nível gerada **dos dados** (títulos relevantes do Jev, normalizados) + termos úteis atuais + CBO só nas lacunas; validação pela contagem na Gupy por UF (não por outro agente de IA); revisão humana rápida.
- Empresas: cadastro curado por área × UF com ATS + identificador, **excluindo empresas da Gupy** (já cobertas pelo portal). Guardar todas; na busca chamar só as N com vaga comprovada da área no local (evidência do rastreio noturno) + 1–2 de exploração. **Desligar a sugestão de empresas do planejador quando houver lista curada para a área.**
- A massa de descoberta roda de madrugada, na máquina do Victor (com chave OpenAI).
- Em aberto: índice próprio de vagas (rastreio noturno + confirmação na busca) muda a arquitetura; decidir depois.

### 6.6 Plano em sequência
**Antes da madrugada**
1. ~~Registrar análises e plano no HANDOFF~~ (feito, esta seção).
2. ~~Catálogo~~ (feito, commit 256b7ae): 67 áreas (30 atuais + 37 novas **no fim** de `AREAS`, para os 120 perfis atuais ficarem iguais e comparáveis com v8.6/v8.7). Professor = 12 áreas, uma por disciplina (sem campo novo). `NIVEIS` por área; áreas sem qualificação (Varejo, Serviços Gerais, Portaria, Garçom, Lanchonete, Frentista) e Professor têm `nivel` vazio = sem senioridade (motor trata nos prompts do planejador e do Jev; flex "nível acima" pulado). 268 perfis + 45 repetições = 313 runs. `TIER_OK_AREAS`: o teto de auxiliar/técnico (0,69) não vale para perfis sem nível nem para áreas em que esse é o cargo-alvo (Produção, Agropecuário, Manutenção Predial, Seg. do Trabalho, Qualidade, Química, Logística, Mecânico, Cozinha); Cozinha/Logística/Mecânico mudam em relação à v8.6/v8.7. Gupy nacional baixa (< 20): servente, trabalhador rural, lanchonete, Professor de Artes/Português/Espanhol/Filosofia/Sociologia.
3. Movido para junto do item 11 (decisão do Victor): sem lista curada, não muda nada.
4. ~~Massa~~ (feita: v8.9, `massa-v88/`, 10–11/12; resultado na seção 6.7). Rodou com `--sem-esperas --teto-total 1.5` (313 runs, 0 erros, US$ 0,69). A taxa não é comparável com a v8.6 (esta rodou com esperas).
   - v8.10 (após o lote v8.8): BNE/Trabalha Brasil em manutenção de madrugada viraram fonte seca; agora é `fora_do_ar` (transitório), o lote bloqueia a suspensão do Windows, checa os dois sites antes de cada perfil (`sentinela`; `--analisar` exclui os afetados) e `limpar_cache_fontes.py` limpa/restaura a memória (ver README).

**Termos (com os dados da v8.9, `massa-v88/runs.zip`)** (feitos)
5. ~~Script~~ (feito: `minerar_termos.py` → `termos/candidatos.json`; README "Termos de busca a partir dos dados"). 8.733 relevantes, 1.211 candidatos, 387 com suporte, 203 termos-núcleo em 65 áreas (sem núcleo: Eng. Aeroespacial, Professor de Sociologia). Os termos atuais renderam pouco: 0–7 de 10–39 consultados por área trouxeram relevantes da Gupy.
6. ~~Validador~~ (feito: `validar_termos.py` → `termos/validacao_gupy.json`, 11/12). 233 ok, 141 raros (< 20), 13 só nos agregadores, 0 descartados. A Gupy casa por **radical** (auditor = auditoria; "agronomo" pega "AGRONOMICA"), então termos com o mesmo radical são redundantes lá (marcados `≡` na revisão). Hipótese da oferta baixa confirmada para os professores de Artes/Espanhol/Filosofia/Português/História/Geografia/Biologia (11–23 no Brasil) e para trabalho rural; em limpeza, só "servente" era fraco.
7. ~~Formato e motor~~ (feito; decisões do Victor: JSON área → nível, curados primeiro e o planejador completa, proposta de cortes feita por mim). `termos_curados.json` (139 termos em 65 áreas; 64 cortados com o motivo em `_cortados`), gerado por `curar_termos.py`; o motor lê em `curated_terms`, põe antes do banco e do planejador e roda os 4 primeiros na Gupy antes do E2; `--sem-curados` desliga. Validado em `--sim` (varejo Recife, eng. civil estágio POA). `termos_curados.json` aprovado pelo Victor em 12/12. Sem núcleo: Eng. Aeroespacial e Professor de Sociologia (o planejador continua sozinho nelas). Os 6 `so_fora` (trabalhador/produtor agropecuário, tratador de animais, gerente de lanchonete, coletor de dados...) ficam para os agregadores (item 8).

**Fontes**

8. ~~Agregadores~~ (feito: `minerar_listas.py` → `listas_agregadores.json`, cache versionado em `termos/listas_cache.json`; motor em `agg_entries`; README "Listas dos agregadores"). Um termo por área e host (`"*"`) e um de estágio (`"ESTAGIO"`); a URL vai com a cidade/UF do perfil (só Brasil, não só remoto) e vence a aprendida e a da busca; lê só a própria lista (redirect ou página sem vagas = `lista_montada_vazia`, que não pune o host nem vira entrada aprendida) e, se for rejeitada, re-sonda na hora pela URL da busca desse host (a da cidade antes da só da UF) ou, sem ela, pela entrada aprendida; se a da busca (ou a re-sondagem da promissora) também falhar, tenta a seguinte uma última vez (no máximo 2 re-sondagens por host) (promissora com timeout re-sonda a própria lista se couber na fase 1). Fora do teto em todas as chamadas do E4; a espera estrutural vale para ela. O minerador respeita o robots.txt, para o host no 1º 429 e não cacheia erro nem redirect fora da home. Cobertura (67 áreas): BNE 63 com `"*"`/0 com `"ESTAGIO"`, Trabalha Brasil 64/0, Melhores Empregos 55/7 (minerador sem erros em 12/12). Nível fora: a URL não aceita (BNE `enfermeiro-junior` → home; Melhores Empregos `enfermeiro-pleno` → 0) e o Victor decidiu um cargo por área. Melhores Empregos por UF. Lista "Home Office" do BNE para remoto ficou fora. `--sem-listas` desliga.

9. ~~Leitores Solides/InHire/Lever~~ (feito: README "Leitores Solides/InHire/Lever"). O portal Solides (`solides_jobs`, `initialData` do HTML) virou lista de agregador por cidade, com fallback para a UF e, para perfil só remoto, a lista de remotas (decisão 2A). Ficou com 44 áreas `"*"`/15 `"ESTAGIO"`; Produção Industrial e Recepção ficaram sem termo (308/timeout). O InHire usa o JSON público `api.inhire.app/job-posts/public/pages` + `X-Tenant` (decisão 1A) e o Lever é paginado (`limit=100`). A Solides por empresa e os ATS sem leitor viram `ats_sem_leitor`, e não são mais aceitos com 0 vagas. A lista vence o link de ATS em `_probe` (anti-sequestro). A observabilidade é o `ats_formato_mudou` (`run.alertas_formato`, banner no relatório, contagem no `teste_massa`). Corpo cortado pelo prazo = timeout, sem alerta. Replay de 9 perfis do v88 (SearXNG fora do ar):
   - E6 LIMITACAO de Solides/InHire/Lever: 9 → 0 (+ Lever da CI&T com FALHA → OK);
   - sequestros: 0;
   - rodada 2 (correções do testador e do revisor):
     - fonte aprendida InHire/Lever vai direto ao leitor (`ats_entrada`);
     - parada estrita no 1º 403/429 (`pre_send`);
     - tenant InHire inexistente REJEITADO na sondagem (`slug_ats_inexistente`);
     - filtro por local no InHire/Lever;
     - Lever mantém as páginas já lidas;
     - slug curto (`cat`) em `slug_parece_host`;
   - antes → rodada 1 → rodada 2:
     - mediana de fim_s: 6,69 → 6,88 → 4,38 s;
     - mediana de compat: 33 → 41 → 52 (dev remoto 33 → 52 → 52, seg. info remoto 11 → 16 → 16, soldagem Palmas 9 → 10 → 10);
   - Vendas júnior Campina Grande: 93 → 41 → 84 (87 no 2º run, com a Riachuelo aprendida). Na rodada 1, a Riachuelo (737 vagas, 5 locais) consumia 49 das 100 classificações do teto geral do Jev (`MAX_JOBS_E7`), e não do da fase 2, que nem rodou. Agora entram só as 5 locais (732 descartadas por local);
   - 2º run seguido com clavis/riachuelo/ciandt aprendidas: as três foram aceitas pelo leitor (E5 de 0 a 4 s), sem espera estrutural;
   - ao vivo (SearXNG): Vendas júnior CG 90 compatíveis; enfermagem pleno Goiânia 79, portal Solides OK;
   - rodada 3 (ressalvas leves):
     - a lista de hosts do leitor virou `ATS_HOSTS_LEITOR`; `ATS_HOSTS` (+4 na E4) voltou a ser a de `52ca311`;
     - InHire com 0 vagas publicadas = REJEITADO `ats_sem_vagas_abertas` (temporário: só a espera do perfil, tipo filtro, sem `seca|*`);
     - fonte ATS_API de cache antigo sem `entradas` e com chave de domínio próprio (`riachuelo.com.br`) usa `ats_entrada(ats)` (replay CG: ACEITO pelo leitor em 4,3 s, 87 compatíveis).

10. ~~Ranking de fontes por área~~ (feito: `ranquear_fontes.py` → `ranking_fontes.json`, versionado; motor em `ranking_evitar`/`ranking_sementes`/`e4(sementes=)`; README "Ranking de fontes"). Decisões do Victor: 1C (lista "evitar" global + prioridade por área), 2A (evitar = ≥ 3 sondagens sem relevante, com protegidos por sufixo de host: `PROTEGIDOS_HOSTS` = bne, trabalhabrasil, melhoresempregos, empregos.com.br e solides.com.br, a mesma tupla no motor e no gerador; `AGG_URL`; `ATS_HOSTS_LEITOR`, que inclui `*.gupy.io`; Solides/InHire/Lever), 3C (validade de 30 dias, merge na regeneração) e 4A (o host evitado ocupa a posição dele no teto, sem sondar; ADIADO não é promovido). Números do `massa-v88` (sem as linhas de BNE/Trabalha Brasil afetadas): **280 hosts evitar** (2.430 sondagens, 7,8/run); **17 sementes em 16 áreas** (máx. 2 por run); LOO: evitar pula 44,1% das sondagens e perde 0,6% dos compatíveis (10 de 1.550). Rodada 2 (orquestrador): o filtro por local do item 9 passou a valer para a **Gupy por empresa** (`FILTRO_LOCAL_ATS`; ex.: `ambev.gupy.io` 344 de 369 vagas descartadas em Londrina) e as **sementes ficaram desligadas por padrão** (`--com-prioridade-area` liga), porque mesmo com o filtro o ranking completo ficou em 597 compatíveis contra 638 do sem ranking (−6,4%; critério: ≥ −1%): as vagas da empresa no estado (até 50, quase todas de outro cargo) ocupam as 100 classificações do Jev (`MAX_JOBS_E7`) antes dos agregadores (Garçom Campinas 79 → 56, Vendas Londrina 90 → 75). A/B por replay (10 perfis, in-sample, `massa-sim\item10\ab2`), padrão (só evitar) contra `--sem-ranking`: sondados 98 → 69 (−30%), sondados no teto 60 → 38 (−37%), compatíveis da fase 1 100 → 100, total 638 → 634 (−0,6%), mediana `fim_s` 5,51 → 4,70 s, 0 protegidos ignorados; arquivo vencido = funil igual ao `--sem-ranking`. Filtro Gupy sozinho (base 639 → sem ranking 638): neutro. Para religar as sementes com ganho, limitar as vagas da semente que vão ao Jev ou dar a vez aos agregadores no teto (ver seção 7). Rodada 3 (revisão e QA): (1) `empregos.com.br` e subdomínios protegidos (`PROTEGIDOS_HOSTS`): saíram `candidato.`, `vagas.` e `empresa.empregos.com.br` (283 → 280); (2) o merge do `ranquear_fontes.py` passou a guardar os totais brutos em `_agregados` (por chave e por área × chave, inclusive abaixo do corte) e a deduplicar por run `(pasta, id, rodada)`. Um lote retomado soma só os runs novos, e o merge de A depois B é igual ao recálculo de A+B (`massa-sim\item10\teste_merge.py`). Um anterior sem `_agregados` gera erro e pede `--sem-anterior`; (3) um `ranking_fontes.json` válido com formato errado gera aviso e o run segue sem ranking; (4) o evitado que aparece primeiro irrelevante e depois relevante passa a usar a URL do relevante e ocupa a posição dele no teto (4A); (5) o `lote.json` guarda `retomadas` (data, flags, `ranking_sha`) quando o lote é retomado com flags ou ranking diferentes. A/B final (replay, 10 perfis, `massa-sim\item10\ab3`), padrão contra `--sem-ranking`: compatíveis **636 → 636 (0,0%)**, fase 1 100 → 100, sondados 96 → 70 (−27%), no teto 58 → 39 (−33%), mediana `fim_s` 4,83 → 4,79 s (E5 ao vivo: ruído de ±1 s por run), 0 protegidos ignorados. Rodada 4: (1) a identidade do run no merge passou a ser `(pasta, criado_em, id, rodada)`, com o `criado_em` do `lote.json` (`None` se faltar); `_meta.lotes` usa `(pasta, criado_em)`. Um lote recriado na mesma pasta ou uma pasta de mesmo nome soma, e a retomada continua sem duplicar. Um anterior da rodada 3 (runs sem `criado_em`) gera erro e pede `--sem-anterior`. `ranking_fontes.json` regenerado com `--sem-anterior`: 280 hosts, 2.430 sondagens, 313 runs. (2) O JSON de cada run grava o bloco `ranking`: flags efetivas (`sem_ranking`, `com_prioridade_area`, `sem_prioridade_area`) e `ranking_sha`.

← **começar aqui**

11. Cadastro de empresas fora da Gupy (busca reversa `site:jobs.lever.co`, `site:boards.greenhouse.io`, `site:pandape.infojobs.com.br`, `myworkdayjobs.com Brazil`; empresas das vagas dos agregadores + `detect_ats`; memória de fontes), rastreio noturno; na busca, só as N com evidência. Prioridade: Solides portal > Pandapé > Greenhouse/Lever só para TI; Workday rende pouco (sem dado forte: 27 aceitas na v8.6). **Inclui o antigo item 3** (desligar empresas do planejador quando a área tiver lista curada).
   - **Decisões do Victor (P-019): 1A 2B 3B 4A 5B.**
     - 1A: desligar as empresas do planejador em todas as áreas (feito: A1, abaixo).
     - 2B: Fase A + cadastro experimental (Fase B), desligado por padrão.
     - 3B: N = 2 empresas do cadastro por busca, sem exploração.
     - 4A: rastreio rodado à mão.
     - 5B: Pandapé, mais Greenhouse/Lever só para TI.
   - **A1 feito** (plano, seção 2): `USE_EMPRESAS_PLANO = False`; `--com-empresas-plano` (em `descoberta.py` e `teste_massa.py`, repassada ao subprocesso, ao `rodar_um` e às flags do `lote.json`) volta ao comportamento anterior.
     - Desligado: os `employers` do plano (domínio e palpite de slug Gupy) não entram nos candidatos do E4 nem em `dominios_brutos`; `prune_employers` não roda, então o banco não é podado.
     - O run registra `empresas_plano` ("desligadas"/"ligadas") e `n_employers_plano`. Schema, prompt e `BASE_KEYS` do planejador não mudaram (o `cache_areas.json` continua valendo).
     - Teste: `massa-sim\item11\teste_A1.py` (e4 desligado: 0 empregadores; ligado: igual ao `171debc`; `run_niche` offline: poda só quando ligado).
     - Replay rápido (`massa-sim\item11\A1`, 6 perfis × 1, padrão contra `--com-empresas-plano`): sondados 59 contra 71 (16 do plano); compatíveis 386 contra 403, sem BNE/TB/ME 149 contra 147 (a diferença é ruído dos agregadores); 0 compatíveis do plano; mediana `fim_s` 4,42 contra 4,23 s (ruído de ±1 s, 1 repetição); soma de `fim_trabalho_s` 98,4 contra 108,9 s (−9,6%).
   - **Fase B feita (não commitada; A/B NÃO passou: flag desligada, item fechado como "memória apenas")** (cadastro experimental, desligado por padrão, conforme 2B 3B 4A 5B):
     - Código: `rastreio_empresas.py` (rastreio à mão, 4A: sitemap Pandapé `pandapeindexofertas.xml.gz` + slugs Greenhouse/Lever de `empresas_sementes.json`; robots do motor, 1 req/s global, escrita atômica `.tmp` + `os.replace`, empresa sai após 3 rastreios vazios, `--k` slugs por rodada, incremental); `empresas_ats.json` (fora do git, no `.gitignore`; por empresa, vagas por `área|UF` e remotas por área; o motor ignora se tiver mais de 7 dias); `cadastro_entries` em `descoberta.py` (até `CADASTRO_N` = 2 empresas com evidência na área×UF, a de mais vagas primeiro; exclui aprendidas, listas montadas e sementes); origem "cadastro" (prioridade 0, fora do teto de fontes), `CADASTRO_VAGAS_MAX` = 10 vagas por empresa e, no Jev, `SEMENTE_JEV_MAX` = 10 + filtro de título "estrito". Flags `--com-cadastro` / `--cadastro-n` (também no `teste_massa.py`); `USE_CADASTRO = False`. O run grava `funil["cadastro"]` só com a flag. Sem a flag o comportamento é idêntico ao anterior (padrão contra o A/B de sementes, mesmas fitas: 9 de 10 perfis iguais; Fortaleza difere por ruído ao vivo da fita).
     - Testes: `teste_cadastro.py` (10 testes); `teste_filtro_semente`, `teste_fila`, `teste_qa_fila --seeds 250` (24/24) e `teste_cassete` seguem OK.
     - Rastreio K = 1000 (Pandapé: 3.423 slugs no sitemap; 1.015 lidas, 1.013 no cadastro: 999 Pandapé, 13 Greenhouse, 1 Lever): **~52 min** (critério < 25 min NÃO atendido; ~3 s por slug com robots e a leitura da 1ª página). `pandape_collect` lê só a 1ª página (~20 vagas), então `vagas_total` tem teto ~20.
     - A/B com cassete (`massa-sim\item11\faseB\ab.ps1`; `massa-sim\item12\medidas_cadastro_ab.json`; fitas10, 10 perfis, 2 tocadas por modo, `gravar-faltantes` nos dois modos antes; misses 0; hash do `cache_fontes.json` igual): compatíveis **606 → 597 (−1,5%; critério ≥ −1%: FALHOU)**; sem agregadores (bne, trabalhabrasil, melhoresempregos, empregos.com.br) 142 → 156 (+14: ganho > 0 OK); mediana `fim_s` 17,14 → 17,15 s (OK); vagas do cadastro classificadas por run ≤ 17 (≤ 20 OK), mas **1 de 107 de local não ok** (varejo Goiânia; "todas do local" falhou por 1); **agregadores perdem classificações**: varejo Goiânia bne 12 → 4, vendas Londrina melhoresempregos 19 → 5, garçom Campinas trabalhabrasil 11 → 8 (critério 4 FALHOU). Por perfil: direito Campinas +6, garçom Campinas +6, varejo Goiânia −12 (76 → 64), vendas Londrina −8, administração Fortaleza −1, demais 0. Cadastro: 2 empresas em 9 de 10 perfis (enfermagem Recife: 0 por falta de cobertura).
     - Causa (a mesma das sementes, P-043): as vagas do cadastro chegam rápido (Pandapé ~4 s) e gastam o teto global de 100 do Jev antes dos agregadores. O limite por fonte e o filtro estrito reduzem, mas não eliminam; as vagas do cadastro não ficam fora do teto global. O Jev é simulado (`--sim`): **não mede a relevância real**, então o ganho sem agregadores pode ser maior ou menor ao vivo.
     - **Correção da revisão (mesma rodada, sem commit):** (1) os radicais de área do rastreio agora são o nome da área mais os radicais dos termos curados que aparecem em no máximo `DF_MAX` = 3 áreas e não são nome de outra área (antes "Operador de Loja" contava em finanças/logística/produção/varejo e "Auxiliar de Produção" em design UX/UI, inflando a contagem que ordena as empresas em `cadastro_entries`). `rastreio_empresas.py --recalcular` refaz o resumo do `empresas_ats.json` sem rede, a partir dos títulos gravados (chave com todos os títulos: exata; chave cortada em 5 títulos: estimada pela proporção que casou), e as 64 empresas Pandapé com vagas remotas foram relidas (as remotas não guardam títulos). Não foi preciso refazer os 52 min. (2) O filtro de título estrito padrão agora vale só para fontes de origem cadastro (`E7Stream.set_sementes(sementes, cadastro)`, `_filtro_fonte`); as sementes do ranking seguem só `--semente-filtro-titulo`. Testes novos em `teste_cadastro.py` (18 no total com `teste_filtro_semente`). A/B rápido (`ab4.ps1`; 4 perfis, 2 tocadas, B = `--com-cadastro`, A = `fb_pad1/2`): compatíveis 299 → 285 (−4,7%); administração Fortaleza 51 → 50/51, garçom Campinas 81 → 87, vendas Londrina 91 → 83, varejo Goiânia 76 → 65; as mesmas empresas entraram (a ordem quase não mudou) e os agregadores perderam as mesmas classificações (bne Goiânia 12 → 5, melhoresempregos Londrina 19 → 5, trabalhabrasil garçom 11 → 8). A conclusão não muda: o teto global é o gargalo; flag desligada.
     - Para religar: reservar cota do teto global para os agregadores (ver seção 7) e só então repetir o A/B.
   - **Fase A parte 1 feita** (commit `171debc`):
     - **A2:** o filtro de local antes do Jev (item 9) vale para todos os ATS com leitor por empresa: `FILTRO_LOCAL_ATS = ("inhire","lever","gupy","pandape","greenhouse","workday","ashby")`. Mesma regra: perfil presencial ou híbrido com UF; vaga sem local fica; perfil só remoto não é filtrado; corte antes de `JOBS_PER_SOURCE`; contagem em `e6.descartadas_local`. Não perde compatível, porque o compatível exige o `local_ok` do mesmo `local_check`. Em troca, a flexibilização (passo 3, outra localização) deixa de receber as vagas de outro local desses ATS, a mesma troca já aceita para inhire/lever/gupy (decisão do orquestrador, rodada 2).
       - Correção na Pandapé: o card PCD trazia "Pessoa com deficiência" como local. Agora vale o 1º detalhe "Cidade - UF".
       - Workday "N Locais" e Pandapé "Todo Brasil" ficam como local: decide a UF no título.
       - **Rodada 2:**
         - **Local desconhecido no corte** (`local_desconhecido`): só país ("Brasil", "Todo Brasil", "Remote - Brazil"), `N locais|locations|localidades` e só "Pessoa com deficiência" ficam para o Jev. O `local_check` e a contagem de compatíveis não mudaram.
         - **`SLUG_STOP`:** ganhou `blog`, `ajuda`, `suporte`, `www2` e `site`, então `blog.pandape.com.br` não vira fonte.
         - **README:** a seção do filtro foi renomeada para os 7 ATS.
         - **`teste_qa.py`:** 4 checagens do testador foram ajustadas à decisão (Greenhouse "Brazil"/"Remote - Brazil", Pandapé "Todo Brasil" remota, Ashby "Brazil" com isRemote: agora ficam).
     - **A3:** `{slug}.pandape.com.br` em `ATS_PATTERNS` e `pandape.com.br` em `ATS_HOSTS_LEITOR`. A fonte aprendida vai direto ao leitor e fica protegida do `evitar` no motor e no gerador. Ao vivo: 301 para `{slug}.pandape.infojobs.com.br`, com os mesmos 20 cards, e o leitor segue no host infojobs.
     - **Testes:** `massa-sim\item11\teste_faseA.py`: 105 checagens (rodada 2). No `161c424` falham 14 das 50 primeiras, e o teste para em `local_desconhecido`, que não existe lá. `massa-sim\item11\qa\teste_qa.py` também passa.
     - **A/B por replay** (`massa-sim\item11\faseA`: v88 r1, Jev simulado, E5/E6 ao vivo, memória semeada com as fontes aprendidas do r1; 19 perfis = 14 do planejador + 5 que exercitam o filtro; × 2):
       - compatíveis 2.201 → 2.292 (+4,1%); sem BNE/TB/ME: 760 → 779 (+2,5%);
       - vagas de ATS no Jev: 407 → 221; de outro local: 151 → 6;
       - `e6.descartadas_local`: 2.863 → 4.294 (Greenhouse 324, Pandapé 232, Workday 66 novos);
       - mediana `fim_s`: 5,6 → 5,6 s.
       - As diferenças de InHire/Lever (que já eram filtrados) são da coleta ao vivo (Riachuelo e CI&T com timeout num dos modos).

**Tempo**

12. Propostas B, C e E (seção 5, item 13). Plano detalhado: `item12-plano.md` (sessão do orquestrador).
   - **Decisões do Victor (P-022): 1A 2A 3A 4A 5A.**
     - 1A: **B cortada.** No replay, 0 compatíveis vieram de re-sondagem no motor atual; 6 re-sondagens esperaram 23,1 s sem compatível. O ganho que motivou B (v8.7) já foi capturado pelo item 8 (listas montadas + re-sondagem na hora): prof. química Ribeirão Preto 40 → 25 s no v88, hoje 15–17 s.
     - 2A: **E cortada.** No replay, 6 runs com fase 2, 279 classificadas, 92% fora do local e 0 compatíveis. No v88, a fase 2 deu 47 compatíveis em 4.838 classificadas, com só 14 vagas locais sem nota, e custou US$ 0,088 em 198 runs; cortar as de outro local tiraria ~2.200 vagas da flexibilização (passo 3, outra localização).
     - 3A: **C sem reserva** (fila global por prioridade no Jev, com troca no teto de classificações). Estimativa do plano: +16,6% de compatíveis na fase 1 no replay de 32 runs (1.133 → 1.321) e +3,5% no v88 (Jev real).
     - 4A: religar as sementes do ranking (item 10) se o A/B de C passar.
     - 5A: medir com o cassete (A/B determinístico).
     - Ordem: cassete → C → A/B de C → A/B das sementes com C.
   - **Passo 1, cassete: feito** (README "Cassete (A/B determinístico)"). `cassete.py` (novo) + `descoberta._baixar()` (o bloco `requests.request` + leitura do corpo do `http()`; sem cassete, igual a antes) + `teste_massa.py --cassete gravar|tocar|gravar-faltantes --cassete-dir --sim-latencia`. Fita = um `.json.gz` por run com a chave `(método, URL, data, cabeçalhos extras sem segredo, n-ésima ocorrência)` e status, Location/Content-Type, corpo, `cut`, `encoding`, demoras e timeout (ou a exceção). `rate_wait`, robots, `pre_send` e contadores não mudam. Detalhes que valem para o próximo dev:
     - O timeout do `requests` é por operação, não pelo total: ao vivo, respostas chegam com demora > timeout. No tocar, só vira `Timeout` se o timeout de agora for menor que o da gravação e `min(ms, to gravado)` não couber nele (a 1ª versão, "ms > to → Timeout", fazia o tocar estourar sondagens que ao vivo passaram).
     - URL pedida mais vezes que na gravação repete a última resposta (`reusadas`); URL nunca gravada = `ConnectionError("cassete: miss")`, contado em `misses`.
     - `PYTHONHASHSEED=0` no subprocesso (a ordem de `set` escolhe a "vaga de amostra do sitemap"); o `teste_massa` avisa se faltar.
     - `--sim-latencia massa-v88/lat_jev_v88.json` (5.000 latências reais do Jev, versionado): o Jev simulado dorme uma latência sorteada com a semente `perfil|rodada|vaga` (no `replay12.py` era um sorteio global, que muda com a ordem das threads).
     - Tocar o lote não aquece o SearXNG (a busca web também vem da fita).
   - **Aceite** (16 perfis do `massa-sim\item12\roda_rp.ps1`, replay da busca do `massa-v88` + `--sim`, motor atual; `massa-sim\item12\roda_cass.ps1`, `analisar_cass.py`, `medidas_cass.json`; ao vivo, 2 replays iguais diferiam ~15%):
     - fita crua (`cass\grav`, ao vivo: 534 compatíveis, 857 requisições), 2 tocadas (`cass\crua_t1`/`crua_t2`): (a) Σ|Δ compatíveis| = 11 em 549,5 = **2,0%** (15/16 perfis idênticos; a diferença é administração Fortaleza 17 × 28: das 150 vagas, o teto de 100 classificações pega outras 100 conforme a ordem de chegada das threads); (b) misses 59 de 1.786 = **3,3%**, os mesmos nas duas tocadas. Causa: o tocar é mais rápido que o ao vivo (sem a disputa de CPU da rede) e o motor alcança URLs que a gravação não pediu antes do prazo (ex.: `sitemap.xml` depois da home; re-sondagens que ao vivo não aconteceram).
     - fita unida (`gravar-faltantes` no modo base, `cass\uniao`: +58 respostas ao vivo, 846 da fita), 2 tocadas (`cass\t1`/`t2`): (a) **0 em 555 = 0,0%** (16/16 idênticos, fase 1 também); (b) **0 misses em 1.804 requisições**. Por isso o roteiro do A/B passa a ser gravar + `gravar-faltantes` no modo base antes de tocar (README).
     - (c) `cache_fontes.json` com hash `68249C83…` inalterado nas 6 passadas (backup e conferência no `roda_cass.ps1`).
     - Testes: `massa-sim\item12\qa\teste_cassete.py` (servidor HTTP local: gravar = tocar em status/corpo/redirect/encoding/demora, timeout e erro de conexão gravados reproduzidos, miss conta e levanta, ocorrência a mais reusa, X-Tenant na chave e Authorization fora da fita, `gravar-faltantes` une, sem cassete nada muda) e os 8 antigos (item 9, 10 e 11) passam.
   - **Passo 2, C: feito** (README "Fila global do Jev com troca no teto"). `JEV_FILA = True`; o `E7Stream` usa um `PrioPool` (`JEV_PAR` workers) com prioridade `_chave(vaga)` = (banco de talentos, local não ok, sem palavra da área no título, fonte não nova, rank) entre lotes; `pend` (pendentes não iniciadas) e `trocas`; com o teto cheio, a vaga melhor tira a pior pendente via `Future.cancel()` sob a trava (a trocada vai ao backlog com `nao_classificada="teto"` e `trocada_por_prioridade`; se `cancel()` falha porque já começou, tenta a próxima); `_one_pend`; `requeue`/`drain` na mesma fila, `drain` descarta as canceladas. `funil.fase1.jev_fila`/`trocas_teto` (e `fase2.trocas_teto`); relatório: linha "trocas no teto do Jev". `--sem-fila-jev` (motor e `teste_massa`, repassada ao subprocesso e gravada no `lote.json`) volta ao FIFO por lote; `flex_run` não mudou. Teste: `massa-sim\item12\qa\teste_fila.py`.
     - A/B 5.3 (16 perfis do `roda_rp.ps1`, fita do passo 1 + `gravar-faltantes` em C, 2 tocadas por modo; `massa-sim\item12\cadeia_c.ps1`, `analisar_ab.py`, `medidas_c_ab.json`; base = `--sem-fila-jev`): compatíveis **556,0 → 592,5 (+6,6%)**, abaixo do alvo de +8% (entre +3,5% e +8%: reportado); nenhum perfil cai (varejo SP 53 → 65, produção industrial 58 → 67,5, administração Fortaleza 28 → 37, RH Rio 62 → 67, compras Goiânia 66 → 67; 11 iguais); acertos 12 → 12; t10 mediano 11,50 → 10,32 s; `fim_s` mediano 14,46 → 13,13 s; local não ok classificadas 606 → 575,5 (−5,0%); flex passo 3 355 → 339 (−4,5%); 178 trocas; misses 0/1.813 → 4/1.816 (0,22%); ruído Σ|r1 − r2| 0 → **1** (produção industrial 67 × 68: a troca depende de a vaga já ter começado, o que varia com a ordem das threads). Hash do `cache_fontes.json` inalterado em todas as passadas.
     - O "+16,6% na fase 1" do plano é o `compativeis_fim_trabalho`; `fase1.relevantes_compativeis` é limitado pela meta (10) e não muda.
   - **Passo 4, sementes com C: não passou; continuam desligadas** (decisão 4A só religava se o A/B passasse). A/B com cassete nos 10 perfis do item 10, no cenário do A/B do item 10 (memória vazia, `plano_reserva`, busca do v88 por texto de consulta: `massa-sim\item12\replay_qa_cass.py`; `cadeia_s.ps1` grava `fitas10` + `gravar-faltantes` nos dois modos; `cadeia_s_toca.ps1` toca 2× cada; `medidas_sementes_ab.json`), padrão contra `--com-prioridade-area`, ambos com C: compatíveis **682,5 → 661,0 (−3,2%**; critério ≥ −1%); pior perfil **garçom Campinas 81 → 72 (−11,1%**; critério ≤ 10%); vendas Londrina 89 → 80; administração Fortaleza 49 → 45; farmácia Salvador 95 → 96; fase 1 100 → 100; t10 10,00 → 9,97 s; misses 0; ruído 1 × 0. Causa: a vaga da semente é do estado (`cocobambu.gupy.io` 47 vagas de SP, `ambev.gupy.io` 24 do PR), tem `local_ok = True` com `city_match = False` e disputa o teto do Jev com a mesma prioridade das vagas da cidade; a troca de C não a tira (garçom: 31 da semente classificadas, 7 relevantes, 30 vagas locais de agregador ficaram sem nota). A 1ª tentativa com `replay_cass.py` (memória com as fontes aprendidas do r1) foi descartada: só 4 sementes entravam, porque semente que já é fonte aprendida não entra de novo.
   - **Passo 4b, `city_match` na `_chave` do Jev (decisão 3A do Victor): testado e REVERTIDO (P-026, 1B); as sementes continuam desligadas** (README "Fila global do Jev", passo 4b). Motivo: +0,7% no total dos 26 perfis, mas varejo São Paulo −14% (65 → 56); e C + cidade não salvou as sementes (−2,9%). O motor voltou à `_chave` do commit `2e489a7`; o registro do experimento fica aqui. `_chave` testada = (banco de talentos, local não ok, sem palavra da área no título, `city_match` não True, fonte não nova, rank). A cidade entrou **depois** da palavra da área, não antes como foi proposto: nas vagas de local ok classificadas, a relevância é ~0–18% sem palavra da área contra 61–84% com ela, e cidade × estado dá resultado misto. Com `--sem-fila-jev` a ordem do lote era a antiga. Resultados com cassete, 2 tocadas por modo, 0 misses nos 10 perfis, `cache_fontes.json` intacto:
     - A/B 5.4 (padrão × `--com-prioridade-area`, ambos com C + cidade, 10 perfis, `fitas10`): **684,0 → 664,5 (−2,9%)**; pior perfil **garçom Campinas 81 → 72,5 (−10,5%)**; vendas Londrina 91 → 82; administração Fortaleza 49 → 46; t10 10,33 → 9,90 s; ruído 2 × 5. **Não passou.** Causa: as 47 vagas de `cocobambu.gupy.io` chegam em 2,6 s (38 sem palavra da área e do estado) e são classificadas entre 2,6 e 7,4 s, antes de os agregadores chegarem (11–12 s). Sem pendente, não há troca; seria preciso reserva (excluída pela decisão 3A) ou limite de vagas da semente.
     - Padrão `2e489a7` × padrão com cidade: 10 perfis **682 → 684 (+0,3%)**, t10 9,99 → 10,33 s, ruído 0 → 2; 16 perfis (`fitas`) **587 → 594 (+1,2%)**, RH Rio 61 → 77, **varejo São Paulo 65 → 56 (−13,8%)**, t10 10,50 → 10,48 s, `fim_s` 13,55 → 13,92 s, acertos 12 = 12, misses 2 → 4 (0,22%). Total dos 26 perfis: 1.269 → 1.278 (+0,7%). Pela regra (manter se o padrão não piorar ≥ −1%), o `city_match` ficaria, mas o Victor decidiu reverter (P-026, 1B), porque é sobretudo uma redistribuição: em varejo SP, a chave nova troca vagas do estado com palavra da área (23 de 33 relevantes) por vagas da cidade, e o "compatível" conta o estado.

   - **P-026, 2A: teto de 10 vagas por semente implementado; A/B 5.4 não passou por perfil.** `SEMENTE_JEV_MAX = 10` só vale com prioridade por área ativa. O excedente vai ao backlog como `nao_classificada="teto_semente"` e fica fora da fase 2: reprocessá-lo poderia exceder 10 chamadas por fonte no mesmo run e reintroduzir a disputa que o limite evita. Vagas entre as dez permitidas que ficaram no backlog pelo teto global continuam elegíveis à fase 2. A contagem `funil.sementes_vagas_teto` também aparece no relatório.
     - QA: `teste_fila.py` passa com o limite ativo e inativo; `teste_qa_fila.py --seeds 250` passa 24/24. Os mutantes `sem_cancel` e `sem_backlog` retornam falha como esperado.
     - Cassete `fitas10`, 10 perfis, duas tocadas por modo; `cadeia_s.ps1` fez gravação/`gravar-faltantes` nos modos antes de `cadeia_s_toca.ps1`; análise em `medidas_sementes_jev10_ab.json`. As 40 tocadas tiveram `rc=0`, misses 0/701 no padrão e 0/737 com sementes, e hash do cache igual em todas.
     - Totais tocados (versão com contador corrigido): padrão 606 e 601 (média **603,5**); com limite 598 e 598 (**−0,91%**). Passa o critério total (≥ padrão −1%), mas administração Fortaleza cai de 48,5 para 40 (**−17,5%**, deve perder no máximo 10%); falha o critério por perfil. Demais médias: Direito Campinas 67→67; Enfermagem Recife 78→78; Farmácia Salvador 94→94,5; Garçom Campinas 81→84; Logística Rondonópolis 0→0; Química Recife 24→24; Segurança da Informação Rio 44→44; Varejo Goiânia 76→80; Vendas Londrina 91→87.
     - Resultado: sementes permanecem desligadas (`USE_PRIORIDADE_AREA = False`); sem nova decisão, não religar. Os excedentes não participam da fase 2, por definição do limite agregado por fonte; os primeiros dez permitidos podem ser reclassificados se não couberam na fase 1.
   - **Experimento de título da semente, etapa 2:** `--semente-filtro-titulo estrito` e `genericos` são opcionais e só atuam com sementes ligadas; a versão com genéricos aceita assistente, auxiliar e analista. Filtradas vão ao backlog e podem entrar na fase 2 sem palavra da área, com limite de 10 admissões por fonte. No A/B com `fitas10`, quatro perfis, duas tocadas por modo, `gravar-faltantes` antes e zero misses, o padrão sem sementes somou **291/291** compatíveis locais simulados; V1 sem filtro **291/287**, V2 estrito **298/297**, V3 genéricos **294/289**. Médias: 291 → 289 (−0,69%), 297,5 (+2,23%) e 291,5 (+0,17%); os três passaram os critérios nessa amostra e V2 teve o maior total. Medidas: `massa-sim\item12\medidas_filtro_titulo_ab.json` (ignorado pelo Git). O Jev é simulado, não mede relevância real; a fase 2 não ocorreu nessas tocadas.
   - **Experimento de título, etapa 3:** 10 perfis, `fitas10`, duas tocadas por modo, fila C em ambos: padrão sem sementes × `--com-prioridade-area --semente-filtro-titulo estrito`. Compatíveis locais simulados:

     | Perfil | Padrão 1/2 | V2 1/2 | Variação da média |
     |---|---:|---:|---:|
     | Administração Fortaleza | 49/43 | 50/44 | +2,17% |
     | Direito Campinas | 67/67 | 67/67 | 0% |
     | Enfermagem Recife | 78/78 | 78/78 | 0% |
     | Farmácia Salvador | 94/94 | 95/94 | +0,53% |
     | Garçom Campinas | 81/81 | 83/84 | +3,09% |
     | Logística Rondonópolis | 0/0 | 0/0 | sem base |
     | Química Recife | 24/24 | 24/24 | 0% |
     | Segurança da Informação Rio | 44/44 | 44/44 | 0% |
     | Varejo Goiânia | 76/76 | 80/80 | +5,26% |
     | Vendas Londrina | 91/91 | 89/90 | −1,65% |
     | **Total** | **604/598** | **610/605** | **+1,08%** |

     Médias totais **601 → 607,5**: passou ≥ −1%; pior perfil com base, vendas, caiu **1,65%**, dentro do limite de 10%; logística ficou zero nos dois modos. Misses **0/700 → 0/722**; ruído Σ|r1−r2| **6 → 9**. Após `gravar-faltantes` nos dois modos, a segunda tocada V2 original teve dois misses em Farmácia; as duas URLs foram complementadas individualmente pela implementação de cassete/HTTP, respeitando `robots`, com HTTP 200. Repetiram-se `gravar-faltantes` nos dois modos e **as quatro tocadas de Farmácia**, todas sem misses, preservando os nove demais perfis de cada tocada original. Pastas finais `filt3r_pad1`, `filt3r_pad2`, `filt3r_v21`, `filt3r_v22`; medidas em `massa-sim\item12\medidas_filtro_titulo_v2_10_ab.json` (ignoradas pelo Git). Nos 40 replays, flags, fila C e zero misses conferidos; máximo observado de 10 classificações iniciadas por fonte semente. A fase 2 foi executada em 4 replays; o Jev simulado não mede relevância real e o ganho é próximo ao ruído. Cache preservado: SHA-256 `68249C83F11F776A91E14940014339CA0A21B159852BC94DC80CAF9790A0F638`. **Sementes e filtros seguem desligados por padrão; não religar sem decisão.** **Decisão do Victor (15/12): adotar o V2 (`--semente-filtro-titulo estrito`) como o filtro das sementes daqui em diante; o V3 (genéricos) fica só como experimento. O padrão de `USE_PRIORIDADE_AREA` continua False até o teste massivo (item 13), que deve comparar com e sem sementes + V2 usando o Jev real.**

**Validação e decisões**

13. Rodar a massa de novo (pasta nova; ver seção 2) e comparar (meta ≥ 10 compatíveis em ≤ 40 s). Bases válidas: v8.6 (`massa/`) para os 120 perfis antigos (ela rodou com esperas; a nova roda sem); v8.9 (`massa-v88/`) só nos 89 runs não afetados e nos pares r1/r2 da manhã. Excluir runs marcados pela `sentinela`.
    - **Pendente para o item 13 (decisão do Victor, 15/12; fazer depois):** (a) observabilidade por fonte no `funil` e no relatório: chegada (s), classificadas, compatíveis e não classificadas por motivo (`teto`, `teto_semente`, `filtro_titulo_semente`), para ver quem tomou a cota do Jev de quem (hoje isso é reconstruído por scripts em `massa-sim`, fora do git); (b) script versionado de análise A/B para rodar na outra máquina; (c) o lote real compara quatro modos com o Jev real: padrão, só sementes + V2 (`--com-prioridade-area --semente-filtro-titulo estrito`), só `--com-cadastro`, e os dois, com repetições (as fontes são ao vivo e a ordem de chegada varia); (d) a reserva de cota do teto global para os agregadores fica adiada até esse lote medir o efeito.
14. Decidir: índice próprio, auditoria com navegador (Playwright) dos "sem vagas legíveis"/timeout, política dos generalistas.

### 6.7 Resultado da massa v8.9 (`massa-v88/`, commit 256b7ae, rodada 10/12 22:58 → 11/12 09:08)
| | resultado |
|---|---|
| runs / erros / custo | 313 / 0 / US$ 0,69 (US$ 0,0022/run) |
| acerto (r1) | 93/268 = 35% bruto; **38/89 = 43% sem os afetados** (IC 95% 33–53%) |
| 120 perfis antigos vs v8.6 | acerto 30 → 41 (ganhou 12, perdeu 1); compatíveis 788 → 1.182; `fim_s` mediano 33,5 → 25,3 s |
| `fim_s` | mediana 26 s; > 40 s em 9 runs: 7 entre 40,0 e 40,1 s (corte de 40 s) e 2 por PC suspenso (abaixo) |
| por grupo (bruto) | operacional 64%, educação 21%, engenharia 17%, TI 15%, saúde 34%, negócios 33% |
| por nível (bruto) | sem nível 38%, estágio 6%, júnior 57%, pleno 30%, sênior 24% |
| 4/4 | Técnico de Enfermagem, Vendas, Motorista, Varejo, Serviços Gerais, Recepção, Frentista |
| 0/4 (19 áreas) | Eng. Aeroespacial, Eng. Produção, Eng. Elétrica, Eng. Mecânica, UX/UI, Suporte de TI, Economia, Biomedicina, Educação Física, Finanças, Auditoria, RH, Administração, Professor de Sociologia/Espanhol/Filosofia/Biologia/Inglês/Português |
| origem das compatíveis (r1) | Gupy 1.776; outras 1.059 (melhoresempregos, BNE, trabalhabrasil, empregos.com.br…) |
| repetibilidade | 45 pares r1/r2: mesmo acerto em 31 (69%) |
- **Manutenção do BNE e do Trabalha Brasil** de ~22:58 a ~03:11: BNE devolvia 200 com título "Em Manutenção" para toda URL (inclusive `robots.txt`); TB redirecionava (302) para a home "Manutenção". 0/170 e 0/103 aceitos na madrugada; 89/92 e 65/76 de manhã. 179 dos 209 runs da madrugada afetados (sondaram BNE ou TB). Pareado (mesmo perfil, r1 madrugada × r2 manhã, 35 pares): acerto 11 → 23, compatíveis 361 → 628, nenhuma perda. Explica as "regressões" vs v8.7 (fisio Manaus 25 → 0, nutrição Fortaleza 41 → 2, eng. elétrica BH 17 → 0, agronomia r1 8 → 0); planejador, fase 1/2 e código v8.8/v8.9 descartados como causa.
- Efeito colateral (bug antigo, corrigido na v8.10): a página de manutenção virou `sem_vagas_legiveis_por_maquina` → contou como seca → após `FONTE_SEM_VAGA_MAX = 3` o `record_sources` **apagou** BNE/TB aprendidos em ~15 áreas. Memória restaurada na máquina do Victor com `limpar_cache_fontes.py --restaurar-de`.
- **PC suspenso** de 01:33 a 07:49: 2 runs (Professor de Espanhol Rondonópolis 5.935 s, Ji-Paraná 16.572 s); uma requisição ao SearXNG "durou" 16.537 s. No Windows o timeout do subprocesso não conta o tempo suspenso. v8.10 bloqueia a suspensão durante o lote.
- v8.10 (commit 07a20eb): `fora_do_ar` = falha transitória (só na home/entrada ou redirect para a home; não conta seca, não apaga fonte, host ignorado no resto do run; revisado contra falsos positivos como "Técnico em Manutenção"); `sentinela` por perfil; `--analisar` mostra o acerto sem os afetados, com inferência retroativa para lotes antigos.
- Hipótese conferida no item 6 (contagem Gupy, 11/12): **confirmada** para Professor de Artes/Português/Espanhol/Filosofia (11–23 vagas no Brasil; Sociologia sem termo-núcleo) e trabalho rural. Em limpeza, só "servente" é fraco ("auxiliar de serviços gerais" tem 552). Em lanchonete, "atendente de lanchonete" tem 11, mas cozinha/restaurante tem oferta. Parte dos 0/4 de professor é falta de oferta publicada.

## 7. Ideias pendentes
- **Sementes do ranking por área (P-026, 2A) — implementação e A/B concluídos:** `SEMENTE_JEV_MAX = 10`; resultado total atende −1% (−0,91%), mas Administração Fortaleza perde 17,5%, então falha no critério por perfil. Permanecem desligadas por padrão. O `city_match` continua revertido (P-026, 1B); não há novo passo autorizado para religar.
- **Separar `_agregados` do `ranking_fontes.json`** (ex.: `ranking_agregados.json`, também versionado): hoje o bloco é ~93% dos ~930 KB e o motor o lê sem usar (carga 10,2 ms contra 2,9 ms sem ele, +7 ms por run). Na mesma mudança, decidir se os totais de `_agregados` devem expirar: hoje nunca expiram, então 1 relevante antigo mantém um host fora do `evitar` para sempre.
- Validar domínios do plano de IA (DNS barato) antes de sondar, ou tirar a IA da geração de domínios e usar só busca web.
- O limite de 20 candidatos sondados (`MAX_CANDIDATES`) pode adiar `.gov.br` úteis quando a busca traz muito ruído (`nfe.fazenda.gov.br`, `receitafederal`…); visto no teste local com planner `file`.
- Gupy no Brasil inteiro só ajuda o flex (vagas fora do local). Mais vagas locais têm de vir de outras fontes (portais regionais, concursos/seletivos, ATS de hospitais).
- Extratores para `rhgestor` e `sistemapeoplenet` (ATS de hospitais de Goiânia achados por consultas web de especialidade: Santa Bárbara, ACCG, Santa Casa). Verificar robots/ToS antes.
- Coleta por famílias adjacentes (flex passo 4 não traz vagas novas); Workday por empresa (Adzuna/Jooble descartados: pagos); blocklist de termos genéricos.
- LinkedIn, Indeed, Glassdoor e Catho estão fora por política/ToS (ignorados por `ignorado por politica`). Não tentar contornar.

## 8. Restrições do ambiente
- Rede corporativa: usar `requests` com `truststore.inject_into_ssl()`; **nunca `curl.exe`**. `PYTHONIOENCODING=utf-8`.
- Dentro do SearXNG (Docker), DuckDuckGo e Yahoo falham por SSL da CA corporativa nesta máquina; na máquina do Victor os motores são bing, duckduckgo e yahoo (Google CSE leva `too many requests`). Latência ~1,5–2,5 s por requisição em ambas.
- Nesta máquina não há chave OpenAI. Para testar, simule `d.Jev.ask` (fit 0,8 se "enfermeir" estiver no texto, senão 0,1). Esses números NÃO equivalem aos do Jev real.
- WSL limitado a 3 GB (`C:\Users\A0179601\.wslconfig`). O container SearXNG pode estar rodando: `docker compose -f docker-compose.searxng.yml down`.
- Matar processos só por PID. Não fazer push nos repos de backend/frontend sem aprovação. Não ler o `.env` do backend.
- Rodar `py_compile` depois de cada edição.

## 9. Como trabalhar com o Victor
- Português do Brasil, respostas de até ~100 palavras, tabelas pequenas são bem-vindas.
- Verifique antes de afirmar: ele já foi prejudicado por hipóteses não verificadas. Mostre o dado (relatório, rastro, teste reproduzido).
- Ele faz o commit do relatório; faça `git pull` e leia o `relatorio-descoberta{N}.html` (a seção "Rastro da busca" e a tabela de esperas).
- Não relaxe o critério de aceite (fit ≥ 0,7); o flex só complementa.

## 10. Arquivos
- `descoberta.py`: motor. `gerar_relatorio.py`: relatório HTML. `plans.json`: perfis de fallback.
- `searxng/settings.yml` e `docker-compose.searxng.yml`: SearXNG local.
- `README.md`: seções v4 a v8.10. `relatórios\`: HTML dos relatórios 1 a 15. `massa\`: teste em massa v8.6 (resumo, relatório, runs.zip). `massa-v87\`: rerun v8.7 com 10 perfis (mesmo formato). `massa-v88\`: massa v8.9 (268 perfis; + `lote.json`). `perfis_massa.json`: perfis gerados por `teste_massa.py --gerar-perfis` (catálogo `AREAS`/`NIVEIS`). `limpar_cache_fontes.py`: limpa/restaura a memória de fontes de hosts específicos.
- `minerar_listas.py`: gera `listas_agregadores.json` (versionado; termo da URL de lista do BNE/Trabalha Brasil/Melhores Empregos por área) a partir de testes ao vivo; cache das respostas em `termos/listas_cache.json` (versionado).
- `ranquear_fontes.py`: gera `ranking_fontes.json` (versionado; lista "evitar" global e sementes por área, com validade de 30 dias; o bloco `_agregados` guarda os totais brutos e os runs já contados para o merge com o anterior) a partir das massas (`--lotes massa-v88`; `--avaliar` imprime o leave-one-out). Os protegidos vêm de `descoberta.PROTEGIDOS_HOSTS`. Testes em `massa-sim\item10\` (`teste_merge.py`, `teste_formato.py`, `teste_retomada.py`, `qa\teste_motor.py`, `qa\teste_regen.py`).
- `cassete.py`: cassete HTTP para A/B determinístico (grava/toca as respostas do `http()`; `teste_massa.py --cassete`). `massa-v88/lat_jev_v88.json`: 5.000 latências reais do Jev do lote v8.9, para o `--sim-latencia`. Scripts e teste em `massa-sim\item12\` (`roda_cass.ps1`, `replay_cass.py`, `analisar_cass.py`, `qa\teste_cassete.py`); fitas em `massa-sim\item12\fitas\` (não versionadas). Passos 2 e 4 (C e sementes): `massa-sim\item12\analisar_ab.py`, `replay_qa_cass.py`, `cadeia_c.ps1`, `cadeia_s.ps1`, `cadeia_s_toca.ps1`, `qa\teste_fila.py`, `medidas_c_ab.json`, `medidas_sementes_ab.json`; passo 4b (`city_match`): `cadeia_cid_base.ps1` (motor do `2e489a7`), `cadeia_cid.ps1`, `medidas_cidade_sementes_ab.json`, `medidas_cidade_padrao10.json`, `medidas_cidade_padrao16.json`; fitas dos 10 perfis do item 10 em `massa-sim\item12\fitas10\`.
