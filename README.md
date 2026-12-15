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

Opções de `descoberta.py`: `--planner {file,openai}`, `--planner-model`, `--planner-preco`, `--search {auto,ddg,brave,tavily,searxng}` (auto = Brave se houver chave, senão Tavily, senão SearXNG se SEARXNG_URL, senão DuckDuckGo), `--only`, `--env-file`, `--out` (padrão `results.json`), `--pais` / `--pais-codigo` (país do perfil; padrão o de `plans.json`, senão Brasil/BR), `--sem-cache` (não lê nem grava `cache_areas.json`) e `--sem-listas` (não monta a URL de lista dos agregadores; ver "Listas dos agregadores").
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
- Desistência antecipada na sondagem: se a URL do resultado (já com cara de vagas) foi lida e não tem ATS, JSON-LD, feed nem sinal de lista de vagas (página estática; sinal = ≥1 link de vaga individual com slug/dígito no mesmo host, marcador de SPA, iframe de terceiros ou pouco texto), a sondagem não explora outros caminhos ("chutados", várias páginas). Antes de rejeitar, o sitemap ainda é consultado em paralelo (espera de no máximo 3 s); só se ele também não render sai o motivo `sem_vagas_legiveis_por_maquina` ("desistência antecipada"). Listas estáticas com links de vaga (ex.: `/vagas/analista-dados`) não são mais descartadas: a sondagem segue e usa até 2 vagas de amostra para achar JSON-LD. Também caíram: orçamento por sondagem de 10 para 8 s, páginas de 6 para 5, caminhos chutados para 3 (`/carreiras`, `/trabalhe-conosco`, `/vagas`) e só se a home não tem links. Medido em 10 páginas "trabalhe conosco" (hospitais, universidades, fábricas): antes 5–11 s e 7–10 requisições por site (1 estourou os 10 s); depois 2–5 s e 2–4 requisições (31,8 s no total sequencial). Limite conhecido: a requisição de robots.txt não entra nessa contagem.
- Novos coletores E6: **Workday** (API pública `POST https://{tenant}.wdN.myworkdayjobs.com/wday/cxs/{tenant}/{site}/jobs`, robots e 1 req/s por host respeitados; o slug agora é `tenant/wdN/site`, e se o site não aparece na página ele é descoberto pelo sitemap do robots.txt, com tentativa por candidato). Filtra por Brasil usando a faceta `locationCountry` quando existe (todas as vagas do Brasil + até 3 buscas por termo dentro do Brasil); sem a faceta, usa a busca `brazil` e prioriza essas vagas (campo `br`). Cada busca tolera falha isolada (vagas parciais mantidas, erro registrado no detalhe) e o E6 do Workday tem prazo próprio de 12 s. Medido: Airbus 12 vagas do Brasil (antes 46 do mundo todo); GE Aerospace sem faceta de país: 21 vagas, quase todas de fora do Brasil (só alguma de Petrópolis). **Pandapé** (HTML server-side `a.card-vacancy`, só a 1ª página): Applus 13 vagas.
- **Solides** continua como LIMITACAO: a lista de vagas é carregada por uma API interna não documentada (sem DNS/permissão conhecida para uso público) e a página não traz as vagas no HTML/sitemap; não há forma confiável e permitida de coletar, então não contornamos. *Revisto no HANDOFF 6.6-9:* isso continua valendo para a página por empresa (`{slug}.vagas.solides.com.br`), que agora é rejeitada como `ats_sem_leitor` em vez de aceita sem vagas. O **portal** `vagas.solides.com.br/vagas/...` traz as vagas no HTML (`initialData` do Next.js) e virou lista de agregador (ver "Leitores Solides/InHire/Lever").
- Sites de concursos públicos (`*concurso*` no host — jcconcursos, pciconcursos, qconcursos, concursosnobrasil… — e folhadirigida) entram no BLOCK_POLICY e ficam IGNORADO ("ignorado por política: site de concursos públicos…"). A mensagem de política não diz mais "(bloqueio/ToS)".
- Fonte válida = fonte ACEITA na sondagem **e** com ≥1 vaga coletada no E6 (`fonte_valida` no candidato). O funil mantém `aceitos` (aceitos na sondagem) e `aceitos_com_vagas` (fontes válidas); o critério "≥3 fontes válidas" do relatório usa a segunda, e o relatório mostra válidas/aceitas/sondadas e a tag "sem vagas".

## Mudanças da v4 (termos do E2 por especialidade, país e banco de talentos)

- **E2 com sinônimos e especialidades.** O planejador devolve termos curtos (1 a 3 palavras) em `terms_pt` (v4: 8; ver "v4.2" e "v5" abaixo para as regras atuais do prompt e do banco), com o nível aplicado só em ESTAGIO (`estagio avionica`) e TRAINEE. Novo campo `terms_pt_prioritarios` (os 4 primeiros): rodam já no E3a; o restante (`terms_pt_reserva`) é reserva, usada só se a área + prioritários acharem menos de 10 vagas (até 4 consultas extras, `reserva_usada` no run). O nome `terms_pt` foi mantido por compatibilidade (guarda os termos no idioma local).
- **Validação em código** (`validate_terms`/`normalize_plan`): descarta vazios, duplicados (sem caixa/acento) e termos com mais de 3 palavras; limita a 8. Plano sem `terms_pt_prioritarios` (plans.json antigo, resultados antigos) continua valendo: os prioritários são os 4 primeiros. `plans.json` agora traz 8 termos + prioritários por perfil.
- **País é variável do perfil** (`pais`, `pais_codigo`; padrão Brasil/BR; CLI `--pais`/`--pais-codigo`). O prompt do E2 é um template (`plan_system`): país Brasil → português; outro país → inglês (termos no idioma local/inglês). O texto do template não cita nenhum país fixo (só `{pais}`); os exemplos few-shot são de TI e Direito. Fora do Brasil a Gupy portal não é consultada e a busca web básica usa "jobs/careers".
- **Escada da Gupy**: a API exige todas as palavras, então `estagio avionica` zera. Agora, depois do termo completo, tenta-se só a especialidade (`avionica`; o Jev filtra o nível) e só então encurta pelo fim; nos degraus ENCURTADOS (sem o nível e prefixos) sequências formadas só por palavras genéricas (`estagio`, `engenharia`, `analista`, `consultor`, `supervisor`...; `SHORTEN_STOP`) são puladas, pois traziam dezenas de vagas de outras áreas. O termo COMPLETO e a área do perfil são sempre consultados (`analista de sistemas`, `engenheiro de sistemas`, área `Engenharia`/`Tecnologia`). `GENERIC_TERM` voltou à lista original, sem palavras que formam cargos válidos.
- **Teto da E3a**: a E3a inteira (área, prioritários, passada nacional e reserva) para em 20 s de parede (`E3A_WALL_S`) ou 30 consultas (`E3A_MAX_REQ`) e segue com o que tem (`plano_uso.teto_e3a` = `tempo`|`requisicoes`; `plano_uso.gupy_consultas`). A reserva e a passada nacional só rodam se faltarem vagas. As vagas vão para a fila do Jev (E7) a cada consulta (callback `on_jobs`), e não só no fim da escada.
- **Cache por área** (substituído pelo banco de sinônimos da v5; `cache_areas.json`, fora do git, ~1 KB): com `--planner openai`, grava os termos do plano (da Gupy) que renderam ≥ 1 vaga relevante por (área, nível, país) e reaproveita até 2 deles como primeiros termos do plano seguinte (`terms_cache` no relatório). Não grava termos que a escada encurtou nem a própria área. Com `--planner file` (plans.json) e com `--sem-cache` o cache não é usado, para não distorcer comparações. Próximo passo: expirar entradas antigas e compartilhar o cache entre máquinas.
- **Banco de talentos** (`tipo = "banco_de_talentos"`): detecta pelo TÍTULO normalizado (pontuação vira espaço; singular/plural): só quando o título é essencialmente o cadastro — começa com "banco(s) de talentos/currículos", "cadastro de currículo/talentos", "cadastre/envie seu currículo"; ou é o título inteiro "cadastro (de) reserva", "(join our) talent pool/community/network"; ou "talent pool/community/network" seguido de separador. NÃO marca "Técnico de Enfermagem - Cadastro Reserva", "Analista de Banco de Talentos", "Talent Pool Manager", "Talent Network Engineer", "Banco do Brasil", "Banco de Dados", "Talent Acquisition". Não é descartada: continua na lista com fit, mas recebe `fit_class = "banco_de_talentos"`, fica por último na fila do Jev, não conta em `relevantes`/`borderline` nem na meta, e o funil ganha `banco_talentos` e `banco_talentos_relevantes`. "Página de Carreiras" é nome de empresa na Gupy e não aciona o detector (só o título é analisado).
- **Relatório**: E2/E3a mostram prioritários × reserva (com a marca "cache"), se a reserva foi usada e vagas/relevantes por termo efetivo da Gupy; filtro e tag "banco de talentos", tabela separada no E7 e linha própria no funil. Dados antigos (sem os campos novos) continuam abrindo.
- **Testes** (scripts temporários, não versionados): unitários de validação, normalização, template pt/en (sem Brasil/Brazil no texto do template, sem aero/agro/enfermagem nos exemplos), detector de banco de talentos (`Banco de Talentos - Engenheiros Agronomos` marcado; `ENFERMEIRO AMBULATORIAL` da empresa `Pagina de Carreiras` não), cache e escada; fluxo completo com OpenAI e SearXNG falsos em 127.0.0.1 + Jev real para aero/agro/enfermagem (plano com os novos termos usado, relatório gerado, `node --check` do JS e execução das telas E2/E3a/E5/E6/E7 com DOM falso sem erro). Limite: como a OpenAI foi simulada, os termos do "modelo" foram escritos por nós; a qualidade real dos termos do gpt-4o-mini não foi medida aqui.

## Mudanças da v4.2 (prompt do E2: uma especialidade diferente por termo)

- **Motivo (relatório 6):** o gpt-4o-mini gerou `estagio engenheiro aeroespacial`, `estagio projetos aeroespaciais`, `estagio sistemas aeroespaciais` — todos com a palavra "aeroespacial", que zera na Gupy (busca AND) — e a escada caiu no genérico `estagio engenharia`, trazendo vagas de outras áreas.
- **Prompt (pt e en, sincronizados):** 8 termos; o buscador exige todas as palavras, então usar palavras que aparecem em títulos reais; cada termo traz uma especialidade/subárea/setor DIFERENTE (a segunda palavra não se repete); os 4 primeiros = cargo mais comum + 3 especialidades mais contratadas, SEM variação de gênero e com a palavra do nome da área em no máximo 2 termos; os 4 últimos = vocabulário de mercado (setor/produto/atividade) e a disciplina mais próxima e ampla que contrata o perfil; proibido termo só com nível + palavra genérica. Exemplos few-shot (TI e Direito) refeitos com especialidades distintas.
- **Medição com modelos pequenos como proxy** (Claude Haiku e Gemini Flash; NÃO são o gpt-4o-mini, então são otimistas) e contagem real de vagas por termo na Gupy (nacional): com o prompt antigo, aero 0 termos com vaga (só "aeroespacial/aeronáutica" e gênero duplicado); com o v4.2, núcleos distintos 8/8 nos três perfis, raiz da área em ≤ 1 termo (aero) e termos com vaga: aero 2–3 (`estagio mecanica` 13, `estagio aviacao` 1), agro 4–5, enfermagem 7–8. Aero continua limitado pela oferta: quase não há estágio aeroespacial na Gupy.
- **Modelo do E2 (relatório 7):** o gpt-4o-mini gerou só 3–5 termos, com genéricos (`estagio testes`), uma palavra inventada (`agronomista`) e inglês no meio (`estagio propulsion`). O padrão de `--planner-model` passou a `gpt-4.1-mini` (US$ 0,40/1,60 por 1M tokens; ~US$ 0,001 por E2). Alternativas já precificadas: `gpt-4.1-nano`, `gpt-4o-mini`. Modelos de raciocínio (gpt-5-mini etc.) exigiriam `reasoning_effort` e mais `max_completion_tokens`; não suportados ainda.
- **Trocar o modelo do E2 por flag:** `--planner-model <modelo>` (padrão `gpt-4.1-mini`; também `gpt-4.1-nano`, `gpt-4o-mini`, `gpt-5-mini`, `gpt-5-nano` ou qualquer outro). Modelos de raciocínio (`gpt-5*`, `o1/o3/o4*`) usam `reasoning_effort` mínimo/baixo, 4000 tokens de saída e timeout de 90 s. Modelo sem preço mapeado: `--planner-preco ENTRADA,SAIDA` (US$ por 1M tokens), senão o custo do E2 aparece como 0. Exemplo: `python descoberta.py --planner openai --planner-model gpt-5-mini --search searxng`. O modelo usado aparece no relatório.
- **Correções da revisão (após o relatório 8):** (a) o banco compara termos por `tkey` (sem acento/underscore/pontuação), então `estagio dinâmica_voo` e `estagio dinamica voo` não duplicam mais; `validate_terms` troca `_` por espaço; (b) `update_cache` casa o termo da Gupy com o do banco (antes criava duplicados e inflava a contagem até 10) e usa o plano completo (banco + novos), não só os termos novos do E2, para atualizar os relevantes dos termos de execuções anteriores; (c) banco com 10 termos e sem `plano_base` agora grava a base; (d) `load_cache` só devolve `{}` para arquivo ausente/corrompido; em erro de leitura (trava de OneDrive/antivírus) quem vai gravar não sobrescreve o banco; (e) Jev: a 2ª chamada com sinônimos só roda para fit original entre `SYN_FIT_MIN` (0,2) e 0,7, e só nesses casos espera o plano. Antes quase toda vaga fazia 2 chamadas e todas esperavam o E2, o que atrasava o fim (44 s no relatório 8).
- **Validação final** é a rodada real com `--planner openai` (relatório 7).

## Mudanças da v5 (banco de sinônimos por área)

Substitui o "cache por área" da v4 e o limite fixo de 8 termos do E2.

- **Banco de sinônimos** (`cache_areas.json`, fora do git), chave `área|nível|país`: guarda até 10 termos (`SYN_ENOUGH`) gerados pelo E2, com as vagas relevantes que cada um já rendeu, e o plano-base (`plano_base`: employers, web_queries, terms_en, familias_adjacentes, source_types).
- **Cresce aos poucos.** O E2 recebe os termos já conhecidos (e é instruído a não repeti-los nem variá-los) e gera de 2 (`SYN_MIN`) até as vagas restantes do banco (10 na 1ª execução), só com termos bons e distintos; não há laço para completar 10. Valida em código (`validate_terms`, `usable_term`: até 3 palavras e ao menos uma palavra que não seja genérica) e só entra no banco o que não está lá. O banco nunca passa de 10.
- **Busca da execução** = área do perfil + banco (os que já renderam relevantes primeiro) + novos. Os 4 primeiros viram prioritários; o resto, reserva.
- **Com 10 sinônimos o agente NÃO é chamado**: usa-se o banco e o `plano_base` salvo (`plano_uso.modo = "banco_sinonimos"`, custo E2 US$ 0). Entradas antigas com 10+ termos mas sem `plano_base` chamam o E2 no modo "completo" (sem pedir `terms_pt`).
- **Jev classifica com os sinônimos, só acrescentando.** O perfil ORIGINAL sempre classifica primeiro; se o fit não deu relevante (< 0,7), há uma 2ª chamada com a descrição ampliada ("Equivalent job titles and specialties of the same professional area (they also fit): …", termos sem palavras de nível e sem a própria área, até 10) e o fit final é o MÁXIMO das duas (`fit_sinonimo`, `via_sinonimo` na vaga). Assim os sinônimos nunca excluem uma vaga que o nome original aceitaria. Motivo: no relatório 7 a descrição ampliada, usada sozinha, rebaixou os técnicos de enfermagem (0,71–0,86 → 0,28–0,43) e a enfermagem caiu de 23 para 11 relevantes. A 2ª chamada espera o plano até `SYN_WAIT_S` = 10 s; a 1ª não espera. Risco a medir: mais falsos positivos por sinônimos genéricos (`estagio testes` trouxe uma vaga de hardware com 0,51 no aero).
- `--sem-cache` desliga o banco; `--planner file` não o alimenta, mas o Jev recebe os termos do plans.json.
- **Medição com modelos pequenos (proxy, otimista), 1ª execução com banco vazio:** Haiku gerou 6–7 termos distintos por perfil e Gemini 5, sem repetir e sem completar com termos fracos. Termos com vaga na Gupy: enfermagem 5–7, agronomia 1 (`engenheiro agronomo` 4), aero 0 (não há estágio aeroespacial na Gupy; o termo mais produtivo seria `estagio mecanica`, que o prompt não gera por estar fora da área). Teste unitário determinístico: 5 execuções chamam o agente, a 6ª não, e o banco termina com exatamente 10.

## Mudanças da v6 (diagnóstico dos relatórios 6–8: oferta, medição e latência)

Diagnóstico (3 agentes + revisão): o teto era **oferta e cobertura** (aero: a Gupy tem ~1 estágio ligado à aviação e os termos do E2 davam 0), a **medição** (contava vaga presencial para perfil remoto) e a **latência** (E2 lento + 2ª passada do Jev). Mudanças:

- **Medição:** o critério "≥ 10 relevantes" agora conta só vagas com local/modo **compatível** (`relevantes_local_ok`); incompatíveis e com local/modo não informado aparecem separados no veredito (`relevantes_incompativeis`, `relevantes_local_desconhecido`) e cada vaga tem `modo_local`.
- **Pré-filtro antes do Jev** (`pre_filtro`): para perfil brasileiro, vaga de fonte global sem faceta de país (Workday sem `locationCountry`, marcada `pais_incerto`) cuja localidade não tem sinal de Brasil (país, estado, ou cidade grande/polo de `BR_CIDADES`, lista curta por desenho) não gasta Jev (`pre_filtrada`; no aero eram ~32 vagas de GE/Airbus com fit < 0,25 e ~10 s de cauda). **Dedupe** por título + cidade + empresa com palavra em comum (`duplicada_de`): a mesma vaga no portal da Gupy e na página da empresa (Unimed) conta uma vez.
- **Dedupe mais estrito (após o relatório 9):** a empresa só casa se os nomes forem iguais sem palavras genéricas/ruído (`COMPANY_DEDUPE_STOP`: rede, casa, saúde, estadual, "trabalhe conosco"...) ou se todos os tokens de um estiverem no outro (`same_company`); slug colado ("unimedgoiania") casa com "Trabalhe Conosco Unimed Goiânia". Antes bastava UMA palavra em comum ("Rede D'Or" × "Rede Mater Dei") e os pares da Unimed não uniam. Funil: `duplicadas_titulo_cidade`. Reaplicado nos relatórios 8 e 9, uniu só os pares da Unimed e nenhuma vaga de empresa diferente.
- **Patamar** (`abaixo_do_patamar`, `TIER_LOW`): título com técnico/auxiliar para perfil cuja área não é técnica tem o fit limitado a 0,69 (`fit_antes_patamar`), ou seja, "Técnico de Enfermagem" não conta como relevante para enfermeiro (8 de 14 no relatório 8). O Jev é um classificador e não separa esse patamar de forma confiável.
- **Gupy:** perfil de estágio usa o filtro de tipo da própria Gupy (`type=vacancy_type_internship`) nos termos sem a palavra do nível (ex.: "engenharia" 615 → 217 vagas; "aeronave" → 1 estágio de manutenção de aeronaves). O prompt do E2 agora exige ao menos 2 termos de nível + UMA palavra de especialidade (raiz curta, ex.: `estagio aeronave`), que a escada antes não tentava sozinha.
- **Latência:** o E2 roda em paralelo com a busca web básica: os `EARLY_CANDS` (6) melhores candidatos dela são sondados sem esperar o plano; o resto disputa as vagas com os empregadores do plano quando ele chega. O E6 espera o plano só para ler os termos.
- Modelo para o teste: `--planner-model gpt-5-mini` (o padrão continua `gpt-4.1-mini`).

## Mudanças da v7 (memória de fontes e fase 2 até a meta)

- **Memória de fontes** (`cache_fontes.json`, fora do git, como `cache_areas.json`): por `área|país` (independe do nível) guarda as fontes que **entregaram vaga relevante** (host, estratégia, ATS, relevantes, compatíveis, relevantes por UF, `vezes_entregou`, `sem_vaga_seguidas`). Na rodada seguinte as até 6 melhores (`LEARNED_MAX`; ranking por UF do perfil, depois relevantes) entram **primeiro** na sondagem, com origem `fonte aprendida`, fora do teto de candidatos. Fonte que fica 3 rodadas seguidas sondada sem entregar sai (`FONTE_SEM_VAGA_MAX`); timeout/erro de rede não conta como seca. Máx. 30 fontes por chave. Em produção o mesmo mecanismo vira o banco compartilhado entre usuários da mesma área. `--sem-fontes` desliga; `--sem-cache` desliga também este banco.
- **Fase 2 (completar até a meta sem atrasar a entrega):** a 1ª entrega (`marcos.fim_s`, critério de 40 s) é o fim da fase 1. Se os relevantes compatíveis < meta (`--meta`, padrão 10), a fase 2 continua **só nas fontes que já deram relevante**: próximas páginas da Gupy (2 por vez, de onde a consulta parou) e o próximo lote de páginas das fontes JSON-LD/sitemap. No Jev entram só títulos com palavra da área (filtro lexical, pode perder títulos sem nenhum termo do plano, ex.: "Engenheiro Agrícola"). Para por meta, 45 s (`FASE2_S`), US$ 0,01 de Jev (`FASE2_USD`), +60 vagas classificadas (`FASE2_JOBS`), 3 lotes por fonte ou fim das páginas. Resultado em `funil.fase1`, `funil.fase2` (`parou_por`, rodadas, vagas novas, compatíveis ganhas, usd, duração) e `funil.fontes_aprendidas`; `marcos.fase2_fim_s` é o fim total. `--sem-fase2` desliga.
- Limite conhecido: a Gupy filtrada por estado esgota rápido (enfermagem GO: 21 vagas no total); nesse caso a fase 2 para por `sem_mais_paginas` e não amplia a busca para o Brasil todo.
- **Fase 2 mais enxuta (após o relatório 11):** um lote sem vaga aproveitável (vazio, só de outra área ou repetida) encerra a paginação daquela fonte (`fase2.lotes_inuteis`); no relatório 11 a fase 2 gastou 19–32 s paginando bne.com.br e vagasflix.com sem ganhar nenhuma vaga. A ordem dos lotes prioriza quem já deu relevante compatível.
- **Memória negativa (fontes em espera):** fonte sondada que não deu vaga relevante fica em espera e o E4 não a sonda de novo (`funil.em_espera`). Espera de 24 h, dobrando a cada seca seguida (até 30 dias), e só para o mesmo conjunto de filtros (área, nível, modo, UF, país): com outro filtro a fonte volta a ser sondada. Entrega relevante tira a fonte da espera. Rejeição estrutural (robots, domínio inexistente, slug Gupy inexistente, sem vaga legível por máquina, captcha/403) independe do filtro e vale para todos. Não contam como seca: timeout/erro de rede, Jev fora do ar e fonte cujas vagas foram repetidas em outra fonte (ex.: `empresa.gupy.io` x portal). Mesmo arquivo `cache_fontes.json` (chaves `seca|...`); `--sem-fontes` e `--sem-cache` desligam. Após o relatório 12: só `dominio_inexistente`, `slug_gupy_inexistente` e `robots` são estruturais sempre; `sem_vagas_legiveis_por_maquina` e `captcha/403` só contam se a sondagem terminou em menos de 80% do prazo (lenta = inconclusiva; o `bne.com.br` foi rejeitado assim por lentidão), e fonte que já entregou vaga em qualquer área nunca fica em espera estrutural.

## Mudanças da v8 (flexibilização do filtro)

Para nichos com pouca oferta (ex.: estágio remoto aeroespacial) as vagas que não batem no filtro original são classificadas em **passos**, do mais próximo do que o usuário pediu ao mais distante. Cada vaga recebe o **menor** passo em que entra (`vaga.passo`, `vaga.passo_rotulo`); cada passo relaxa **uma** variável e mantém as demais do filtro original; o corte de fit diminui a cada passo.

| Passo | Relaxa | Regra | Corte de fit |
|---|---|---|---|
| 0 | nada (filtro original) | local/modo compatível | 0,70 |
| 1 | modo de trabalho | perfil remoto aceita vaga não remota (na cidade do perfil, se informada; sem cidade, qualquer uma). Remoto nunca entra no lugar do presencial | 0,65 |
| 2 | senioridade | um nível acima (`NIVEL_ACIMA`: estágio/trainee → júnior, júnior → pleno, pleno → sênior), demais variáveis do filtro original | 0,60 |
| 3 | localização | perfil presencial aceita outra cidade/UF (não remota) | 0,55 |
| 4 | área | só aqui: famílias adjacentes do plano do E2 (`familias_adjacentes`), local original | 0,50 |

- Roda depois das fases 1 e 2, sobre as vagas já classificadas. Os passos 2 e 4 usam uma consulta extra ao Jev (`fit_nivel_acima`, `fit_area_adjacente`), limitada a `FLEX_JOBS`=40 vagas por consulta, `FLEX_S`=15 s e `FLEX_USD`=0,004. Resultado em `funil.flex` (`por_passo`, `total`, `consultas`, `usd`, `duracao_s`, `parou_por`).
- O critério de aceite (≥ 10 relevantes compatíveis, fit ≥ 0,7) **não muda**: o veredito mostra a contagem com flexibilização à parte. No relatório, a tabela de vagas ganhou a coluna **Passo** e ordena do passo mais próximo ao mais distante.
- Limites: o modo da vaga só é conhecido como remoto/não remoto (híbrido e presencial não se distinguem), então para perfil presencial o passo 1 não acrescenta nada. A busca ainda não coleta vagas pelas famílias adjacentes; o passo 4 só reclassifica o que as buscas da área do perfil já trouxeram. Não há `--meta` para a flexibilização: ela só rotula. `--sem-flex` desliga.

## Mudanças da v8.1 (rastro da busca e fontes aprendidas com URL de entrada)

- **Rastro:** cada requisição HTTP do run (`run.rastro`) guarda etapa, fonte, URL, HTTP, ms, por que foi feita (`como`) e o que achou na página (`achou`: JSON-LD, ATS, feeds, links de vaga, vagas coletadas, amostra de títulos). A busca da Gupy guarda, por consulta, os filtros enviados, o total na API e os títulos devolvidos (`eventos[E3a].vagas`). Teto de 900 requisições por nicho (`TRACE_MAX`).
- **Relatório:** nova seção "Rastro da busca": 1) de onde vieram as vagas (por fonte: coletadas, únicas, relevantes, compatíveis); 2) consultas web (status, tentativas, domínios); 3) consultas à Gupy; 4) cada fonte sondada página a página; 5) o que não foi sondado e por quê. Relatórios antigos mostram só as seções 1 a 3.
- **Fontes aprendidas guardam a URL de entrada** (`entrada` em `cache_fontes.json`: a página que deu vagas). Antes a sondagem recomeçava pela home, que muitas vezes não tem JSON-LD, e uma fonte boa (ex.: BNE) parecia vazia quando a busca web não respondia. Fontes gravadas por versões anteriores não têm `entrada` até serem reaprendidas num run em que a busca web funcione.
- **SearXNG:** consulta que volta com 0 resultados é repetida uma vez (`SEARX_RETRY_S`) e o detalhe passa a listar os motores sem resposta.

### v8.2: por que o SearXNG voltava 0/5 (diagnosticado ao vivo)

- **Causa:** a instância só tinha 2 motores ativos. O DuckDuckGo falha com `SSL error: certificate validation has failed` dentro do container (rede corporativa) e o Google CSE dá timeout na 1ª consulta a frio. O SearXNG **suspende** o motor que falhou, então as consultas seguintes da rajada ficam sem nenhum motor e voltam com 0 resultados. O retry de 2 s era menor que a suspensão.
- **`searxng/settings.yml`:** liga Bing (e Yahoo, que depende de o container confiar no certificado da rede), `request_timeout` 8 s e suspensão curta (`ban_time_on_fail` 2 s, máx. 10 s). Depois de editar: `docker compose -f docker-compose.searxng.yml restart`.
- **`searx_warmup`:** antes do primeiro nicho o motor faz uma consulta de aquecimento (até 4 tentativas) e imprime os motores que responderam e os que falharam. Se não responder, avisa no console.
- **Retry escalonado:** consulta com 0 resultados é repetida após 4 s e depois 8 s (`SEARX_RETRY_S`); `consultas[].tentativas` guarda quantas foram feitas.
- Direto da máquina de teste só Bing e Yahoo respondem (DuckDuckGo 202, Brave 429, Startpage/Mojeek captcha, Qwant 403); o Yahoo foi o que devolveu BNE e Trabalha Brasil para enfermagem.

## Mudanças da v8.3 (o que o relatório 14 mostrou)

- **Fonte aprendida sem URL de entrada era sondada pela home e rejeitada.** No relatório 14 o BNE deu `sem_vagas_legiveis_por_maquina` e o Trabalha Brasil deu timeout, mesmo com a busca web trazendo a URL certa (`result_url`): ela chegava depois que a sondagem já tinha começado. Agora a fonte rejeitada por `sem_vagas_legiveis_por_maquina`, `timeout` ou `erro_conexao` que ganha uma `result_url` nova é **sondada de novo por ela** (`REPROBE_MOTIVOS`; o candidato guarda `reprobada` e o relatório mostra a etiqueta "re-sondada"). Reproduzido localmente semeando a memória sem `entrada`: os dois voltaram a ser aceitos.
- **`robots.txt` lido uma vez por site quando há redirect apex → www** (antes eram 3 leituras do BNE, ~8 s com a latência de 2 s por requisição).
- **Relatório mostra por que cada fonte está em espera:** tipo (filtro/estrutural), motivo gravado, nº de falhas, última falha e até quando (`candidatos[].espera`). Relatórios anteriores à v8.3 não têm esse dado.
- Dica de teste: `--sem-fontes` ignora a memória (aprendidas e esperas) e `--sem-cache` também a desliga.

## Mudanças da v8.4 (o que o relatório 15 mostrou)

- **Fila da sondagem por prioridade** (`PrioPool`): busca web e fontes aprendidas primeiro, depois empregadores do plano, por último os palpites de slug Gupy. No R15 a fila era FIFO: 6 slugs chutados (~5,4 s cada) e os empregadores do plano ocuparam os 8 slots, e os `.gov.br` achados pela busca aos 6,4 s só começaram aos 13,9–18,2 s.
- **Prazo da sondagem adaptativo**: `PROBE_LAT_K` (5) requisições na mediana de latência medida, entre 10 s e `PROBE_DEADLINE_MAX` (15 s). Com a mediana de 2,5 s do R15 seriam 12,5 s. O relatório mostra o prazo de cada fonte.
- **Re-sondagem de fontes promissoras**: timeout em fonte com sinal de vaga (≥ 3 links de vaga ou "N vagas" no título) é sondado de novo com prazo × 1,5 (`REPROBE_FATOR`), se ainda couber até 35 s (`FASE1_ALVO_S`).
- **Feed lido antes de esperar o sitemap** e só com itens que parecem vaga (`feed_jobby`: ≥ 2 itens e ≥ 30% com cara de vaga). Testado ao vivo: `goias.gov.br` agora é aceito pelo feed (8 de 10 itens são processos seletivos; no R15 deu timeout esperando o sitemap) e o feed de notícias de `goiania.go.gov.br` é rejeitado (no R11 ele foi aceito por esse feed, com fit ~0,02: era falso positivo).
- **Menos `robots.txt` repetido**: a sondagem começa pelo host da URL da busca (sem apex → www), `robots.txt` com redirect vira alias do destino, `http://` reaproveita o `https://` do mesmo host e os subdomínios `*.gupy.io` compartilham as regras (iguais em todos). Teste ao vivo: 1 download por site em `hospitalsaolucasgoiania`, `adzuna` e `ovg` (eram 2–3).
- **Empregadores inventados saem do banco**: domínio inexistente de um empregador do plano é removido do `plano_base` em `cache_areas.json` (`alucinacao.removidos_do_banco`). No R15 o plano veio desse banco e 6 domínios deram `dominio_inexistente`.
- **Gupy sem consultas inúteis**: a API exige todas as palavras do termo, então termo que contém todas as palavras de uma consulta já lida por inteiro não é consultado (`plano_uso.gupy_podadas`); a palavra inicial comum a ≥ 2 termos (ex.: `enfermeiro`) é consultada no lugar (`gupy_cabecas`). Em Goiás a Gupy tem só ~28 vagas de enfermagem (`enfermagem` 21, `enfermeiro` 8; especialidades dão 0): mais termos não trazem vaga nova.
- **Esperas do tipo "filtro" limitadas a 72 h** (`SECA_FILTRO_MAX_H`), inclusive as já gravadas; as estruturais continuam até 30 dias. `--sem-esperas` ignora só as esperas (mantém as fontes aprendidas).

## Mudanças da v8.5 (o que os relatórios 2–15 dizem do plano e dos sinônimos)

Medido em todos os relatórios (enfermagem, agronomia, aeroespacial):
- **Palpites de slug Gupy desligados** (`GUPY_SLUG_GUESS = False`): ocupavam ~5 s de slot de sondagem cada (7 no R15, 9 no agro R10) e renderam 2 vagas relevantes em ~40 execuções (`cocamar.gupy.io`). As 3 do `unimedgoiania.gupy.io` no R6 eram técnicos de enfermagem, que hoje ficam no teto de 0,69. O portal da Gupy (E3a) já cobre essas empresas.
- **Domínios dos empregadores do plano mantidos** (desligados por padrão desde o item 6.6-11, A1: ver "Empregadores do plano de IA desligados"): os inventados custam 0,1–0,3 s (o DNS barra antes de qualquer requisição) e saem do banco (v8.4); os reais às vezes rendem (`raizen.com`: 5 das 8 relevantes do agro no R10). Mesmo com o domínio real (`hugo.org.br`, `hospitalanisrassi.com.br`, HC-UFG/Ebserh), os hospitais de Goiânia não têm vaga legível por máquina.
- **2ª classificação do Jev com sinônimos desligada** (`SYN_FIT_2A = False`): ~600 chamadas nos relatórios 8–15 e nenhuma vaga virou relevante. Os sinônimos continuam no flex (passo "nível acima").
- **Sinônimos na Gupy**: termos de especialidade nunca trouxeram vaga relevante em nenhum perfil (Goiás: 0 em todos); a ajuda real é indireta, a palavra comum `enfermeiro` (4 das 5 relevantes da Gupy no R15), que a v8.4 consulta primeiro e usa para podar as especialidades.
- **Sinônimos na busca web** (testado ao vivo, não implementado): consultas por especialidade ("vaga enfermeiro UTI Goiânia") trazem páginas de hospitais locais em `rhgestor`, `sistemapeoplenet` e Solides, que hoje não conseguimos ler (Solides sem API pública; rhgestor deu timeout); só `empregoshub.com.br` rendeu 1 vaga compatível.

## Mudanças da v8.6: teste em massa e bug de local fora de Goiás

**Bug corrigido**: `UF_NAMES` só tinha GO. Para qualquer outra UF, "Porto Alegre, Rio Grande do Sul" era comparado com "rs" e a vaga virava incompatível com o local, o que zerava as compatíveis de todo perfil fora de Goiás. Os relatórios R1–R15 não mostraram o bug porque só tinham perfis de GO ou remotos. Agora valem as 27 UFs (nome e sigla). "Mato Grosso" não casa com "Mato Grosso do Sul". "Pará" no título é ignorado (confunde com "para"). A sigla no título só conta depois de `-`, `/`, `(` ou `,`. No teste simulado, Administração em Fortaleza foi de 0 para 20 compatíveis, Direito em Campinas de 1 para 26 e Engenharia Civil em Porto Alegre de 0 para 5.

**Teste em massa** (`teste_massa.py`, perfis em `perfis_massa.json`):
- 268 perfis: 67 áreas (saúde, TI, engenharia, negócios, educação, operacional; as 37 novas da seção 6.4 do HANDOFF, com professor por disciplina, vêm depois das 30 originais, cujos 120 perfis não mudaram) × 4 combinações de nível e cidade. Áreas em `NIVEIS` só usam os níveis válidos (ex.: servente sem sênior); varejo, serviços gerais, portaria, garçom, lanchonete, frentista e os 12 professores não têm nível (`nivel` vazio, id sem o nível, "SEM_NIVEL" no relatório; o motor diz ao planejador e ao Jev que não há exigência de senioridade). São 30 cidades das 5 regiões (capitais e interior), com o mesmo peso por região, mais 12 perfis remotos. Os 3 perfis antigos (enfermagem e agro em Goiânia, aeroespacial remoto) fazem parte do lote. 45 perfis rodam 2 vezes; a 2ª execução já usa a memória de fontes da 1ª.
- Critério de acerto: ≥ 10 compatíveis ao fim da fase 2. Com 268 perfis, o IC 95% da taxa tem margem de cerca de ±6 pontos (±9 só nos 120 das áreas originais) e "acerto ≥ 70%" fica provado com poder de ~98% se a taxa real for 80%.
- Cada perfil roda num subprocesso (timeout de 360 s). O resumo vai para `massa-v88/resumo.jsonl` (padrão `LOTE_PADRAO`; `massa/` é o lote v8.6 e `massa-v87/` o rerun v8.7), então o lote retoma de onde parou; perfis com erro rodam de novo. Há teto de gasto total (`--teto-total`, padrão US$ 1).
- Trava da pasta: o lote grava `<dir>/lote.json` (sha256 dos perfis, nº de perfis, data, commit). Se a pasta já tem `resumo.jsonl` sem `lote.json` (pastas antigas) ou de outro conjunto de perfis, o lote aborta e sugere uma pasta nova em vez de misturar resultados e somar o custo antigo ao teto.
- `--analisar` gera `massa-v88/relatorio-massa.html` (outra pasta com `--dir`) com:
  - taxa de acerto e IC de Wilson, no geral e por grupo, nível, região, capital/interior e modo;
  - tempos;
  - quanto das compatíveis veio da Gupy;
  - concordância nas repetições;
  - piores perfis.
  O mesmo comando gera `runs.zip` na pasta com os runs completos.
- `--sim` (só para validar o lote): Jev e planejador simulados, caches isolados em `massa-sim/`. Não mede a qualidade da classificação.
- **Busca degradada**: o perfil sai da taxa de acerto quando menos de 50% das consultas dão certo ou quando 2 ou mais consultas diferentes devolvem o mesmo top-5. O segundo caso foi visto aqui: o SearXNG local, só com Bing, devolveu vagas.com.br/SP, Indeed e Catho para "vagas cozinheiro Palmas" e "vagas assistente administrativo Fortaleza". Nos relatórios reais R6–R15 isso não aconteceu nenhuma vez. Por isso o "99% das compatíveis vieram da Gupy" da validação simulada não vale para a busca web. Nos reais, a web entregou de 0 a 6 compatíveis por execução de enfermagem (4 de 9 no R15, 6 de 11 no R11).

```powershell
python teste_massa.py --planner openai                 # real, em massa-v88/: 313 execucoes (268 + 45 repeticoes)
python teste_massa.py --analisar                       # massa-v88/relatorio-massa.html + massa-v88/runs.zip (--dir massa: v8.6)
```


## Mudanças da v8.7 (o que o teste em massa v8.6 mostrou)

Lote real v8.6: 25% de acerto (30/119). Cinco causas, medidas nos runs (`massa/runs.zip`):

1. **Teto do Jev gasto com vagas sem valor** (`MAX_JOBS_E7=100` atingido em 116/120 perfis). Na fase 1, vaga sem radical da área no título (5 letras: `enfer`, `psico`) **e** fora do local não vai ao Jev. Nos runs v8.6 isso poupa 7.179 de 13.530 classificações e mantém as 788/788 compatíveis. A fila do Jev põe primeiro local ok e título da área; banco de talentos por último.
2. **Vagas que ficaram fora do teto não voltavam** (Recife: 26 "ENFERMEIRO" da Gupy sem nota, perfil com 0). Agora levam `nao_classificada: teto`, vão para um backlog e a fase 2 as classifica primeiro (`fila_fase1`). Funil: `nao_classificadas_teto`.
3. **Páginas genéricas aceitas em todo perfil** (hapvida, grupogr, ambev.gupy.io em 84–117 perfis, ~0 compatíveis). Causa: o Bing do SearXNG degrada a consulta; 46% dos resultados não citam cidade, UF nem área. O E4 ignora esses resultados (motivo "busca degradada"; não são sondados). Se outro resultado do mesmo site citar a cidade/área, ele volta. Vocabulário de recrutamento ("trabalhe conosco", "carreira") não conta como área ("trabalhista" e "carreta" casavam). Fontes aprendidas e do plano não passam pelo filtro. Nos runs v8.6: os três genéricos são barrados em todos os perfis; perdem-se 4 compatíveis (ambev, que o portal da Gupy já cobre). Cada consulta grava `irrelevantes` e `degradada` (≥ 50% irrelevantes); os resultados do SearXNG gravam `engines`.
4. **Fonte aprendida entrava por vaga de outra cidade** (Anápolis usava uma vaga do BNE de Londrina-PR). A memória grava `entradas` por UF (`{"GO": url}` ou `"*"` para lista sem lugar), só página de **lista** (≥ 2 vagas); vaga avulsa não vira entrada. O campo antigo `entrada` é ignorado. Se a busca atual trouxe uma URL da cidade/UF e a aprendida não é local, vale a da busca (`entrada_trocada`).
5. **Fora da Gupy a web quase não entregava** (8.991 vagas, 22 compatíveis). O extrator só lia JSON-LD de vaga avulsa. Novos extratores de **página de lista** (Termos de Uso conferidos pelo Victor): BNE (JSON no `value` do `<input>`), Trabalha Brasil (cartões `a.job-link`) e microdados schema.org `JobPosting` (Melhores Empregos). A coleta lê até `LIST_PAGES=3` páginas da lista (`?Page=N`, `?Pagina=N`, `/N/`) e descarta URLs de outra UF. Ao vivo: BNE psicólogo Anápolis 50 vagas locais, Trabalha Brasil 46.

Teste A/B simulado (mesma hora, mesma rede; Jev simulado, não mede a classificação real):

| Perfil | v8.6 | v8.7 |
|---|---|---|
| enfermagem júnior Recife | 23 compatíveis, fase 1 35,7 s | 50, 36,3 s |
| psicologia pleno Anápolis | 3, 47,5 s | 18, 48,4 s |

**`teste_massa.py`**: o resumo guarda `fontes_aceitas`, `consultas_degradadas`, `irrelevantes_busca` e `nao_classificadas_teto`. O relatório ganhou a tabela **domínios genéricos** (aceitos em perfis de 3+ áreas e 3+ cidades e em ≥ 15% dos perfis, com quantos entregaram compatíveis). Recalculado sobre o v8.6: hapvida 117 perfis (0 com compatíveis), grupogr 114 (0), ambev.gupy.io 84 (3).

Pendente: Empregos.com.br (API interna) e Adzuna (403) sem extrator; links relativos do Melhores Empregos geram alguns 404.

## Mudanças da v8.10: site em manutenção não é fonte seca

Na madrugada do lote v8.8 o BNE (200, título "Em Manutenção" em toda URL, inclusive robots.txt) e o Trabalha Brasil (robots.txt, listas e sitemap redirecionados para a home "Manutenção") estavam fora do ar; o motor leu `sem_vagas_legiveis_por_maquina`, contou execução seca e apagou as fontes aprendidas em ~15 áreas.

- **Motivo novo `fora_do_ar`** (relatório: "fora do ar (manutenção)"): robots.txt, home ou página de entrada com HTTP 503, ou página cujo `<title>` (ou `<h1>`, sem título) é de manutenção ("Em Manutenção", "Manutenção", "Site em manutenção", "Maintenance", "Service Unavailable", "Voltaremos em breve"...; "Técnico em Manutenção" não casa). É falha transitória (`MOTIVOS_TRANSITORIOS`, como timeout): não conta seca, espera nem `sem_vaga_seguidas`. O host fica marcado no run (`fora_do_ar`) e as outras sondagens dele não fazem requisição. Não re-sonda (manutenção não volta em segundos).
- **`teste_massa.py`**: bloqueia a suspensão do Windows durante o lote (`SetThreadExecutionState`; a tela pode apagar). Antes de cada perfil checa a home do BNE e do Trabalha Brasil (no máx. 1 vez a cada 5 min) e grava `sentinela` no resumo; o `--analisar` mostra a taxa de acerto sem os runs com agregador fora do ar (lotes antigos: inferido dos runs). v8.8: 178 dos 268 runs r1 afetados; 35% → 43% (38/89) sem eles.
- **`limpar_cache_fontes.py --hosts bne.com.br,trabalhabrasil.com.br [--arquivo ...] [--dry-run] [--restaurar-de massa-v88/runs.zip]`**: zera `sem_vaga_seguidas` e remove as esperas dos hosts (backup `.bak-AAAAmmdd-HHMMSS` antes de gravar). Fonte apagada pelo motor não volta pelo cache; `--restaurar-de` a recria a partir dos runs em que ela entregou vaga relevante (só onde não existe mais).

## Termos de busca a partir dos dados (HANDOFF 6.6, itens 5–6)

Os termos do planejador renderam pouco no lote v8.8: por área, de 10 a 39 termos consultados, só 0 a 7 trouxeram vaga relevante da Gupy. Os dois scripts abaixo propõem termos a partir dos títulos que o Jev aprovou. Eles não mudam o motor.

- **`minerar_termos.py [--dir massa-v88] [--saida termos/candidatos.json]`**: lê os títulos relevantes (fit ≥ 0,7) de `runs.zip`, sem repetir URL, e tira deles cidade/UF, empresa, nível, ruído ("banco de talentos", PCD, ano) e marcadores de gênero. Fica o trecho com mais radicais da área, cortado em 3 palavras. O vocabulário do BNE e do Trabalha Brasil só é usado dos runs em que eles estavam no ar (`sentinela_retro`). Agrupa por área, com a contagem por nível e as chaves `area|nivel|BR` do banco. Passa no suporte o termo com ≥ 2 vagas e (≥ 2 empresas ou ≥ 2 runs). Um termo fica "coberto" por outro mais curto que tenha pelo menos o mesmo número de vagas, porque a Gupy exige todas as palavras. Para cada termo, grava a precisão (relevantes / classificadas com o mesmo termo), as outras áreas em que ele apareceu, as fontes e exemplos, além do rendimento dos termos atuais. No v8.8: 313 runs, 8.733 relevantes, 1.211 candidatos, 387 com suporte e 203 termos-núcleo em 65 das 67 áreas (sem núcleo: Eng. Aeroespacial e Professor de Sociologia).
- **`validar_termos.py [--ufs SP,MG,...] [--todos]`**: conta cada candidato com suporte na API pública da Gupy (≤ 1 req/s; o cache `termos/contagens_gupy.json` permite retomar). Primeiro lê o total do Brasil com `limit=10`. Se der ≤ 100, uma consulta com `limit=100` dá todas as UFs; acima disso, faz 1 consulta por UF da amostra (padrão SP, MG, PE, BA, PR, GO, PA, AM). O estágio (`type=vacancy_type_internship`) só é contado nas áreas que têm nível ESTAGIO. Vereditos: `ok` (≥ 20 no Brasil), `raro` (1–19), `so_fora` (0 na Gupy, mas com relevantes no BNE e outros agregadores: serve a eles) e `descartar` (0, só Gupy). Resultado: 233 ok, 141 raros, 13 só fora e 0 descartados (1.623 requisições, 28 min). **`--revisao`** gera `termos/revisao.md`, uma tabela por área com os termos-núcleo para a revisão humana: 147 ok, 50 raros, 6 só fora; 9 deles são `≡` a outro termo da área.
- **Como a busca da Gupy se comporta** (testado): ignora acento, preposição e gênero, exige todas as palavras e **casa por radical**. "auditor" = "auditoria", "contabil" = "contabilidade", "pedagogo" = "pedagogia", e "agronomo" pega até "AGRONOMICA", que é nome de lugar. Também casa com a cidade no título ("artes" pega "Embu das Artes"). Com `limit=100` o `total` vem truncado em 100.
- **Hipótese da oferta baixa** (seção 6.7 do HANDOFF): confirmada para Professor de Artes (11), Espanhol (18), Filosofia (19), Português (15–23), História (22), Geografia (23), Biologia (21) e trabalho rural (técnico agrícola 30; trabalhador/produtor agropecuário 0 na Gupy, só nos agregadores). Para limpeza, a oferta baixa era de "servente": "auxiliar de serviços gerais" tem 552.

### Termos curados no motor (item 7)

- **`termos_curados.json`** (versionado): `{"areas": {"<área>": {"*": [termos], "<NIVEL>": [termos]}}}`. Os termos vão sem acento e têm de 1 a 3 palavras. `"*"` vale para todos os níveis, e uma chave de nível (`ESTAGIO`, `JUNIOR`, ...) entra antes dela. O nome da área é comparado sem acento nem caixa. `_cortados` só registra a proposta (o motor ignora). Para mudar um termo, edite o arquivo à mão.
- **`curar_termos.py [--forcar]`** gera a proposta a partir dos termos-núcleo, cortando: `so_fora` (0 na Gupy), `≡` (equivalente a outro da área), precisão < 0,5, palavra única genérica (> 1.000 na Gupy e < 10 relevantes) e uma lista manual justificada (por exemplo, "engenheiro *" em Construção Civil, que é área operacional; disciplina solta nas áreas de professor). Resultado: 139 termos em 65 áreas e 64 cortados. Não sobrescreve um arquivo existente sem `--forcar`.
- **Motor** (`curated_terms`): só para perfis do Brasil, os curados vêm **antes** do banco de sinônimos e do planejador em `normalize_plan`. Os 4 primeiros viram prioritários, e o planejador só completa as vagas restantes (até `MAX_TERMS` = 10). Como não dependem do E2, esses 4 rodam na Gupy junto com a área, enquanto o planejador espera a OpenAI, e a E3a não repete as mesmas consultas depois. O plano ganhou `terms_curados` (o relatório marca "(curado)") e o E2 informa quantos são. Arquivo ausente = nenhum curado; JSON inválido = aviso e nenhum. **`--sem-curados`** (em `descoberta.py` e `teste_massa.py`) desliga, para comparar.

## Listas dos agregadores (HANDOFF 6.6-8)

Antes, a entrada no BNE, no Trabalha Brasil e no Melhores Empregos era a 1ª URL do host que a busca web trazia (ou a entrada aprendida). Às vezes era a lista de outra cidade (Lanchonete no Rio entrou por `/vagas-em-santarem-pa/`) ou a home. Agora o motor monta a URL da lista com o termo da área e o lugar do perfil.

- **Formatos** (`AGG_URL` em `descoberta.py`):
  - BNE: `/vagas-de-emprego-para-{cargo}-em-{cidade}-{uf}`. O cargo é o slug exato do catálogo, com preposição (`tecnico-de-enfermagem`); cargo fora do catálogo dá 302 para a home.
  - Trabalha Brasil: `/vagas-de-emprego-em-{cidade}-{uf}/{termo}` (busca tolerante, com ou sem preposição).
  - Melhores Empregos: `/vagas-de-{termo}-em-{uf}/`, **por UF** (sem preposição rende mais; estágio = `estagio-{curso}`).
  - Portal Solides (HANDOFF 6.6-9): `vagas.solides.com.br/vagas/{termo}/{cidade}-{uf}` (busca tolerante; estágio = `estagio-{curso}`). Se a lista da cidade vier vazia, a sondagem tenta a da UF (`/vagas/{termo}/{UF}`). **Exceção de remoto (decisão 2A do dono):** perfil só remoto recebe `/vagas/{termo}/remoto` (`AGG_URL_REMOTO`); BNE, Trabalha Brasil e Melhores Empregos continuam fora dos perfis só remotos.
  - Nível na URL não funciona (BNE `enfermeiro-junior` → 302 para a home; Melhores Empregos `enfermeiro-pleno` → 0 vagas). Decisão do Victor: um cargo por área (`"*"`) e um termo próprio de estágio (`"ESTAGIO"`).
- **`listas_agregadores.json`** (versionado): `{"areas": {"<área>": {"<host>": {"*": termo, "ESTAGIO": termo}}}, "_validacao": ...}`. `_validacao` guarda, por área/host/nível, as vagas e quantas casam de cada candidato (o motor ignora). Cobertura atual (67 áreas, todas com ao menos um host): BNE 63 áreas com `"*"` e 0 com `"ESTAGIO"` (o catálogo não tem estágio por curso); Trabalha Brasil 64 e 0 (a busca devolve vagas genéricas para "estagio-X"); Melhores Empregos 55 e 7 (as disciplinas de professor quase não têm lista).
- **`minerar_listas.py [--so <área> ...] [--dry] [--sem-cache] [--dir massa-v88]`** gera o JSON. Os candidatos por área vêm dos cargos do lote (`teste_massa.AREAS`), dos termos curados e dos títulos relevantes do BNE no lote. Cada um é testado ao vivo em São Paulo/SP (≥ 1,1 s entre requisições por host), contando as vagas cujo título contém as palavras do termo. Vence o 1º, na ordem de preferência, com ≥ 5 que casam; se nenhum chegar a 5, vence o que mais casa (mínimo 2). Professor de X só aceita "professor-X". Estágio: `estagio-{curso}`/`estagiario-{curso}`; no BNE, só se o catálogo tiver.
  - O cache `termos/listas_cache.json` (**versionado**) guarda as respostas: a lista lida (200) e o "sem lista" (404/410 ou redirect para a home do próprio host, como o BNE faz com cargo fora do catálogo, desde que a home esteja no ar). Rodar de novo não repete requisições; `--sem-cache` refaz tudo; `--dry` não grava nem o JSON nem o cache. Com `--so`, só as áreas filtradas mudam no JSON (as outras ficam como estavam).
  - Respeita o `robots.txt` (o leitor do motor, `Ctx.robots_ok`): termo com Disallow fica com status `robots` (não lido, não entra no cache) e é listado à parte.
  - Erro persistente (rede, timeout, 5xx, manutenção ou outro status depois de 3 tentativas; redirect para outro lugar ou para uma home fora do ar; `robots.txt` inacessível) **não** é "sem lista": o status fica `erro`, não entra no cache e o termo nunca é escolhido. No 1º 429 o host para no run (sem insistir) e os termos restantes dele ficam com erro. O resumo lista os trios (área, host, nível) com erro, o JSON mantém o termo anterior só desse nível (erro no `"ESTAGIO"` não apaga o `"*"`), e o script sai com código 1 (é só rodar de novo).
- **Motor** (`agg_entries`, `e4(montadas=)`): vale só para perfil do Brasil com cidade e UF que **não seja só remoto** (`modo` como texto ou lista; `PRESENCIAL_OU_HIBRIDO` conta como presencial); a exceção é o portal Solides, que também monta a lista de remotas para o perfil só remoto. A cidade vira slug sem acento e sem apóstrofo (`Santa Bárbara d'Oeste` → `santa-barbara-doeste`: o BNE manda `d-oeste` para a home). Estágio usa só o termo `"ESTAGIO"`; sem ele, o host fica sem lista montada. A lista entra como candidato de origem "lista montada", com prioridade 0 na fila e fora do teto de candidatos em todas as chamadas do E4 (como a fonte aprendida). Ignora a espera de tipo filtro, mas não a estrutural (robots, captcha/403...). A URL dela vence a entrada aprendida e a URL da busca (relatório: "URL de lista montada") e nunca vira entrada aprendida (é remontada a cada run). O run grava `listas_montadas`.
  - A sondagem lê só a própria lista: não segue redirect nem vai à home/sitemap. Redirect, status não 2xx ou página sem vagas legíveis = rejeição `lista_montada_vazia` ("lista montada vazia ou redirecionada"), uma falha da URL e não do site: não conta seca/espera nem desconta da fonte aprendida.
  - **Fallback**: se a busca web trouxer uma URL desse host que cite o lugar do perfil, ela fica em `url_busca` (a 1ª que cite a cidade; só na falta, a 1ª da UF). Se a lista montada for rejeitada por um motivo de `REPROBE_MOTIVOS` (`lista_montada_vazia`, sem vagas legíveis, timeout, erro de conexão), a fonte é re-sondada pela `url_busca` (a montada fica em `entrada_trocada`; o relatório marca "re-sondada"). Sem `url_busca`, depois de todas as buscas web, vale a entrada aprendida do host (ordem: montada → URL da busca → aprendida). Se a re-sondagem pela URL da busca também for rejeitada e a aprendida for outra URL, há uma 2ª e última re-sondagem por ela; se a re-sondagem da promissora (prazo maior) falhar, a 2ª vai pela URL da busca ou, sem ela, pela aprendida. No máximo 2 re-sondagens por host, só se couber na fase 1 (`reprobada2`; relatório "re-sondada 2ª vez"). A re-sondagem começa assim que a montada é rejeitada (não espera o fim da fase 1), na frente da fila e sem repetir (guarda `reprobada`). Exceção: lista montada promissora (página com lista de vagas) que estourou o prazo é re-sondada pela própria lista, com prazo maior, só se isso couber na fase 1 (`FASE1_ALVO_S`); senão cai no fallback. Sem `url_busca` nem aprendida, o host fica rejeitado no run.
  - **`--sem-listas`** (em `descoberta.py` e `teste_massa.py`) desliga, para comparar.

## Leitores Solides/InHire/Lever (HANDOFF 6.6-9)

No lote v8.9, 57 runs tinham fonte aceita sem vagas: Solides (35 aceitas com 0 vagas), InHire (32) e Lever (`JSONDecodeError` da CI&T em 5 runs). Além disso, um link de ATS no HTML "sequestrava" a página: `empregos.com.br` virava "InHire riachuelo", `guiadoestudante` virava Solides etc.

- **Aceitação (`_probe`):**
  - só vira fonte ATS o que está em `ATS_SUPPORTED`. ATS sem leitor (ex.: Solides por empresa) dá a rejeição `ats_sem_leitor` ("ATS sem leitor"), que conta como seca estrutural rápida, como "sem vagas legíveis";
  - a lista vence o link: em página com ≥ 2 vagas legíveis (JSON-LD), o link de ATS é ignorado e a página é aceita pela própria lista;
  - página com sinal de lista (≥ 3 links de vaga ou "N vagas" no título) só aceita o link de ATS se o slug lembrar o host (`slug_parece_host`). Senão o link é ignorado (nota `ats_ignorado` no detalhe) e a sondagem segue. Slug curto (2 ou 3 letras, ex.: Workday `cat`) só vale se for igual a um rótulo do host (`cat.com`) ou, com 3 letras, o início dele (`caterpillar.com`). `vemsergran` em `grancursosonline` continua sem casar;
  - InHire aceito (pela URL ou por link) tem a empresa conferida já na sondagem, no JSON público: "Tenant not found" = REJEITADO `slug_ats_inexistente` (seca estrutural); 0 vagas publicadas = REJEITADO `ats_sem_vagas_abertas` ("empresa sem vagas abertas no ATS agora"), que é temporário: grava só a espera do perfil (tipo filtro, como a coleta VAZIO), não a `seca|*`. As vagas lidas ficam para a coleta, que não repete a requisição. Com a API parada, lenta ou fora do ar, aceita sem conferir, e a coleta dá o status;
  - fonte aprendida ATS volta direto ao leitor: `record_sources` grava como entrada a URL do ATS (`ats_entrada`: `{slug}.inhire.app/`, `jobs.lever.co/{slug}`...). Uma fonte aprendida cuja chave já é de host de ATS (`ATS_HOSTS_LEITOR`, cache antigo sem entrada) usa `https://{chave}`; com chave de domínio próprio (`riachuelo.com.br` com `ats ["inhire","riachuelo"]`) e sem `entradas`, `known_entries` usa `ats_entrada(ats)`. (`ATS_HOSTS`, o +4 de prioridade da E4, é outra lista e não mudou.) Antes, ela ia pela home (SPA do InHire = `sem_vagas_legiveis_por_maquina` + espera estrutural; CI&T = timeout) a partir do 2º run;
  - `solides` e `files` entram em `SLUG_STOP` (o portal tem link para `solides.vagas.solides.com.br`; os anexos do InHire ficam em `files.inhire.app`).
- **Portal Solides** (`solides_jobs`, em `LIST_EXTRACTORS`): lê o `initialData` embutido no HTML (`self.__next_f.push`). São 14 vagas por página, com título, empresa, cidade/UF e remoto (`jobType`). A URL da vaga é `{slug}.vagas.solides.com.br/vaga/{id}`, ou `vagas.solides.com.br/vaga/{id}` quando a empresa é confidencial. A paginação (`?page=N`, até 10 páginas; `LIST_PAGES` na fase 1) vem de `totalPages`.
- **InHire** (`inhire_collect`): faz 1 requisição por empresa a `GET https://api.inhire.app/job-posts/public/pages` com o cabeçalho `X-Tenant: {slug}` (o robots libera).
  - Só entram as vagas `published`. Cidade e UF vêm de `location` ("Itaguaí, RJ, BR") e o remoto de `workplaceType`.
  - URL da vaga: `{slug}.inhire.app/vagas/{jobId}`.
  - Empresa inexistente (404 "Tenant not found") é rejeitada na sondagem (acima). No 1º 403/429 a API fica parada no run: a checagem fica no gancho `pre_send` do `http()`, depois da espera do `rate_wait`, então com 5 workers só sai 1 requisição. As demais dão `Skipped`, e a coleta fica BLOQUEADO, sem seca. O Lever (`api.lever.co`) usa a mesma parada.
- **Lever** (`lever_collect`): paginado com `&limit=100&skip=` (até 5 páginas; antes, o JSON da CI&T, com 1,5 MB, vinha truncado). O remoto vem de `workplaceType` e o Brasil de `country` (a CI&T tem 79 vagas: 57 no Brasil, 52 remotas). Se uma página posterior estourar o prazo ou mudar de formato, as vagas das páginas já lidas ficam: a coleta dá TIMEOUT ou FORMATO_MUDOU (com o alerta) e mantém as parciais.
- **Lista do portal no minerador:** `vagas.solides.com.br` ganhou termo em 44 áreas (`*`) e em 15 áreas de estágio. Duas áreas ficaram sem termo: Produção Industrial (o portal responde 308 para o slug canônico) e Recepção e Secretariado (timeout). Rode `minerar_listas.py --so ...` de novo mais tarde.
- **Corpo cortado pelo prazo não é mudança de formato:** quando `http()` corta a resposta (por prazo ou tamanho, `Resp.cortada`), o leitor trata como TIMEOUT e não grava `ats_formato_mudou`. O portal Solides é lento (3 a 6 s por página), então a coleta pode ficar parcial.
- **Filtro por local nos ATS por empresa (InHire, Lever, Gupy, Pandapé, Greenhouse, Workday, Ashby)** (`collect`): com perfil que tem UF e não é só remoto, as vagas com `local_check` False (outra UF ou remota) saem antes do corte de `JOBS_PER_SOURCE`. A contagem fica em `e6.descartadas_local` e aparece no relatório. Sem o filtro, a Riachuelo (`riachuelo.inhire.app`, 737 vagas, só 5 em Campina Grande) entrava com 50 vagas de outras cidades e consumia 49 das 100 classificações do teto geral do Jev (`MAX_JOBS_E7`). Melhores Empregos caía de 35 para 6 classificadas e Trabalha Brasil de 27 para 0 (Vendas júnior CG: 93 → 41/44). Desde o item 6.6-10 o filtro vale também para a **Gupy por empresa** (`*.gupy.io`, `FILTRO_LOCAL_ATS`): a `ambev.gupy.io` tinha 369 vagas e só 25 no Paraná (344 descartadas para Vendas Londrina). Vaga da Gupy sem local fica. Desde o item 6.6-11 (Fase A, parte 1) o filtro vale para **todos os ATS com leitor por empresa**: `FILTRO_LOCAL_ATS = ("inhire","lever","gupy","pandape","greenhouse","workday","ashby")`.
  - **Não perde compatível, mas tira vagas da flexibilização:** o compatível exige `local_ok` True, e o `local_ok` sai do mesmo `local_check` (`JobStream.add`). Então o corte só tira do Jev vagas que nunca virariam compatíveis. Em troca, o passo 3 da flexibilização (outra localização) deixa de receber as vagas de outro local desses ATS. É a mesma troca já aceita para InHire, Lever e Gupy.
  - **Local desconhecido fica** (rodada 2, `local_desconhecido`, só no corte): quando o local não diz cidade nem UF, a vaga vai ao Jev. Vale para:
    - só país: "Brasil", "Brazil", "Todo Brasil", "Remote - Brazil";
    - `N locais|locations|localidades` (Workday);
    - só "Pessoa com deficiência" (card PCD da Pandapé sem cidade).

    Vaga com `uf` estruturada nunca é desconhecida. O `local_check` não mudou: essas vagas só viram compatíveis se o título trouxer a UF, então a contagem de compatíveis fica igual.
  - **O que vale:** perfil presencial ou híbrido com UF é filtrado; perfil só remoto ou sem UF, não. Vaga sem local fica (`local_check` None).
  - **Onde cada leitor põe o local:**
    - Greenhouse: `location.name`, ex.: "São Paulo, Brazil", "Salvador, Bahia, Brazil".
    - Lever: `categories.location` ("São Paulo", "Remoto") e `country`.
    - Ashby: `location` ("São Paulo").
    - Workday: `locationsText` ("Sao Paulo, Brazil"). "2 Locais" e nome de planta ("LOUVEIRA PLANT") ficam como estão. "N Locais" fica para o Jev (local desconhecido, acima) e só vira compatível com a UF no título. Esvaziar o campo trocaria esse acerto por `None`.
    - InHire/Gupy: `uf` próprio.
    - Pandapé: o 1º detalhe do card no formato "Cidade - UF".
  - **Correção da Pandapé:** o card de vaga PCD traz "Pessoa com deficiência" antes da cidade, e esse texto virava o local. "Todo Brasil" e o PCD sem cidade continuam como local e vão ao Jev (local desconhecido); o título com UF ("Psicólogo Osasco-SP") ainda decide.
- **Domínio `pandape.com.br`** (item 6.6-11, A3): `ATS_PATTERNS` aceita `{slug}.pandape.com.br`, além de `{slug}.pandape.infojobs.com.br`, e `pandape.com.br` entrou em `ATS_HOSTS_LEITOR`.
  - A fonte aprendida com essa chave (ex.: `hapvidandi.pandape.com.br`, `nsgroup.pandape.com.br`) vai direto ao leitor, sem sondagem, e fica protegida do `evitar` do ranking, tanto no motor (`_ranking_protegido`) quanto no gerador (`ranquear_fontes.protegidos`).
  - Conferido ao vivo (1 requisição, `massa-sim\item11\pandape_com_br_ao_vivo.json`): `hapvidandi.pandape.com.br` responde 301 para `hapvidandi.pandape.infojobs.com.br/`, com os mesmos 20 cards. O leitor continua usando o host infojobs.
  - `SLUG_STOP` barra `www` e, desde a rodada 2, os subdomínios institucionais `blog`, `ajuda`, `suporte`, `www2` e `site` (`help`, `app` e `api` já estavam). Assim `blog.pandape.com.br` não vira fonte. Testes: `massa-sim\item11\teste_faseA.py` e `massa-sim\item11\qa\teste_qa.py`.

### Como reagir ao alerta `ats_formato_mudou`

Os três leitores dependem de formatos não documentados. Quando a resposta não tem a forma esperada, o motor levanta `FormatoMudou`. Isso acontece quando:
- o InHire responde com status diferente de 200/404, com JSON inválido, sem `jobsPage` ou com todos os itens sem `displayName`/`jobId`;
- o Lever responde com algo que não é uma lista JSON ou com itens sem `text`;
- a página do portal Solides não tem `initialData.data` ou traz todos os itens sem `title`/`id`.

O motor então:
- rejeita a fonte com `ats_formato_mudou` na sondagem, ou registra E6 `FORMATO_MUDOU` na coleta. É um motivo **transitório**: não pune o host na memória de fontes;
- grava o alerta em `run.alertas_formato` (`ats`, `fonte`, `url`, `status`, `porque`, `chaves` encontradas);
- destaca o alerta no relatório (banner no topo, tag no cartão e aviso no título do run);
- conta o alerta no teste em massa ("alertas de formato: inhire 3" no resumo e no `relatorio-massa.html`).

O que fazer:
1. Abra a URL do alerta no navegador, ou repita a requisição com o mesmo cabeçalho (`X-Tenant` no InHire), e compare com as `chaves` registradas.
2. Se só mudou o nome de um campo ou do envelope, ajuste o leitor (`inhire_collect`, `lever_collect` ou `solides_data`/`solides_jobs`) e rode `massa-sim\item9\teste_parse.py`, com uma amostra nova em `massa-sim\item9\amostras`. A pasta `massa-sim/` não é versionada: o teste existe só na máquina de quem o rodou.
3. Se o endpoint sumiu, passou a pedir login ou o robots passou a proibir, tire o ATS de `ATS_SUPPORTED` (InHire/Lever) ou o host de `AGG_URL` e rode `minerar_listas.py --so ...` (Solides). As páginas passam a dar `ats_sem_leitor`, e não aceito sem vagas.
4. Se o status for 5xx/429 isolado num único run, é instabilidade: o alerta não pune o host e some no run seguinte.

## Ranking de fontes (HANDOFF 6.6-10)

No lote v8.9 (313 runs), 280 hosts foram sondados 3 vezes ou mais sem dar **nenhuma** vaga relevante: 2.430 sondagens (7,8 por run) gastas em lixo genérico (jooble, senac, sites de notícia...). Do outro lado, algumas fontes de ATS deram compatível numa área e não apareciam sempre na busca. O ranking guarda as duas coisas num arquivo versionado, com validade.

- **`ranking_fontes.json`** (versionado), gerado por `ranquear_fontes.py`:
  - `evitar` (global, decisão 2A): host com ≥ 3 sondagens (E5 iniciado), somadas em todas as áreas, e 0 relevantes. Guarda `sondagens`, `ultima_sondagem` e `vence`. Hoje: **280 hosts**.
  - `prioridade` (por área, decisão 1C): host com ≥ 1 run com compatível, compatíveis/aparições ≥ 1,0 e leitor ATS com slug (`ats`, `slug`, `entrada` = `ats_entrada`). Guarda `ultima_compat` e `vence`. Hoje: **17 entradas em 16 áreas**.
  - **Protegidos** (nunca entram em `evitar`), comparados por sufixo de host (`h == x` ou `h` termina em `.x`):
    - `PROTEGIDOS_HOSTS` de `descoberta.py`, a mesma tupla no motor e no gerador: `bne.com.br`, `trabalhabrasil.com.br`, `melhoresempregos.com`, `empregos.com.br` e `solides.com.br`. Assim `candidato.`, `vagas.` e `empresa.empregos.com.br` ficam de fora.
    - Os hosts de `AGG_URL` e de `ATS_HOSTS_LEITOR`, que inclui `*.gupy.io` e, desde o item 6.6-11, `*.pandape.com.br`.
    - Os ATS com leitor (Solides, InHire, Lever) em qualquer linha.

    Hoje são 83 chaves vistas nos runs, 72 delas sondadas. O motor filtra de novo ao carregar (`_ranking_protegido`).
  - Ficam de fora as linhas de BNE/Trabalha Brasil dos runs afetados pela manutenção (sentinela da v8.10).
  - `_agregados`: os totais brutos usados no merge (ver abaixo). O motor não usa esse bloco.
- **Validade (decisão 3C):** 30 dias a partir da última sondagem (`evitar`) ou da última entrega (`prioridade`).
  - Entrada vencida é ignorada pelo motor (vira `ranking_vencidas` no funil), e o host volta a ser sondado normalmente. `vence` ilegível conta como vencido.
  - Arquivo ausente = sem ranking. JSON inválido, ou válido com formato errado (`evitar`, `prioridade` ou uma área que não seja objeto), gera 1 aviso e o motor segue sem ranking: o run não aborta.
- **Gerar / regenerar:** `python ranquear_fontes.py --lotes massa-v88[,outra-massa] [--avaliar] [--areas] [--dry]`.
  - Por padrão faz **merge** com o `ranking_fontes.json` atual (`--anterior`; `--sem-anterior` recalcula do zero).
  - O bloco `_agregados` guarda os totais brutos, inclusive abaixo do corte:
    - por chave: aparições, sondagens, relevantes, compatíveis, áreas, motivos e última;
    - por área × chave: aparições, runs com compatível, compatíveis, ATS/slug e última;
    - a lista de runs já contados, por `(pasta, criado_em, id, rodada)`. O `criado_em` vem do `lote.json` (`None` se não houver) e não muda quando o lote é retomado. Assim, um lote recriado na mesma pasta ou uma pasta de mesmo nome em outro lugar soma, e a retomada não duplica. `_meta.lotes` usa a mesma chave `(pasta, criado_em)`.
  - Só os runs novos somam. Um lote retomado soma só os runs novos, e os cortes valem só na saída. Por isso, o merge de A depois B dá o mesmo resultado que recalcular A+B do zero.
  - Sondagem nova sem relevante soma e renova `vence`; 1 relevante tira o host de `evitar`.
  - Candidato só IGNORADO pelo ranking não conta nem renova: o `vence` antigo fica e a entrada expira. É a janela de exploração.
  - Entrada já vencida não é gravada, mas a evidência fica em `_agregados`.
  - Um anterior sem `_agregados` (formato da rodada 1) ou com runs sem `criado_em` (formato da rodada 3) gera erro: rode com `--sem-anterior` e todos os lotes.
  - `--avaliar` imprime o *leave-one-out* (o run avaliado sai da conta). No v8.9:
    - `evitar` pula 2.112 de 4.788 sondagens (44,1%) e perde 10 de 1.550 compatíveis (0,6%);
    - a `prioridade` dá +62 compatíveis em 313 runs (+0,20/run), com 29 sementes.
  - `--areas` imprime o top-5 por área. Opções: `--min-sondagens 3`, `--validade-dias 30`, `--sementes-max 2`.
  - O `teste_massa.py` grava `ranking_sha` (sha1 do arquivo) e as flags no `lote.json`, para saber com qual ranking cada massa rodou. Se o lote for retomado com flags ou `ranking_sha` diferentes, ele acrescenta `{em, flags, ranking_sha}` à lista `retomadas`; o registro original fica.
  - O JSON de cada run (`teste_massa.py` e `descoberta.py`) grava o bloco `ranking` com as flags efetivas (`sem_ranking`, `com_prioridade_area`, `sem_prioridade_area`) e o `ranking_sha` do arquivo em uso (`None` se não existir). Assim, num lote retomado com outra flag, dá para saber com qual configuração cada run rodou.
- **Motor** (`ranking_evitar`, `ranking_sementes`, `e4(sementes=)`):
  - **Evitar:** no E4, um candidato de "plano IA" ou "busca web" cujo host está em `evitar` fica IGNORADO com motivo `ranking_evitar` (relatório: "ignorado pelo ranking (0 relevantes em N sondagens; vence dd/mm)"). Fonte aprendida, lista montada e semente nunca são ignoradas.
  - **O tempo economizado vira velocidade (decisão 4A):** o host evitado **ocupa a posição dele no teto** de 20 candidatos (`ranking.ocupou_teto`), sem ser sondado. Assim, um ADIADO não é promovido para o lugar dele: o run fica mais curto, não mais largo. Se o evitado aparece primeiro num resultado irrelevante e depois num relevante, a URL passa a ser a do relevante, para ele disputar a posição pela pontuação certa.
  - **Sementes (prioridade por área) — DESLIGADAS por padrão** (`USE_PRIORIDADE_AREA = False`; **`--com-prioridade-area`** liga): até `RANKING_SEMENTES_MAX` = 2 por run, na ordem compatíveis/aparição. Entram como candidato de origem "ranking area" (relatório: "semente do ranking"), pela URL do ATS (`entrada`), com prioridade 0 na fila e fora do teto, como a fonte aprendida. Semente que já é fonte aprendida ou lista montada não entra de novo. Com a prioridade ligada, `SEMENTE_JEV_MAX = 10` limita a 10 por fonte as vagas enviadas ao Jev; excedentes vão ao backlog com `nao_classificada="teto_semente"` e não são reenviados na fase 2.
  - **Experimento de título da semente:** `--semente-filtro-titulo estrito` envia na fase 1 apenas vagas cujo título contenha radical da área; `--semente-filtro-titulo genericos` aceita também as palavras completas **assistente**, **auxiliar** e **analista**. Sem a flag, mantém o comportamento anterior. Só atua com sementes ligadas; as vagas filtradas permanecem no backlog e podem entrar na fase 2, mesmo sem palavra da área, respeitando o limite de 10 admissões por fonte.
  - **A/B experimental:** nos 4 perfis iniciais, médias de compatíveis locais simulados: padrão sem sementes 291; sementes sem filtro 289 (−0,69%); estrito 297,5 (+2,23%); genéricos 291,5 (+0,17%). Na etapa seguinte, 10 perfis, duas tocadas com `fitas10` e fila C: padrão **604/598** (média **601**) contra sementes + estrito **610/605** (média **607,5**, +1,08%). Passou o limite total de −1% e o pior perfil com base, vendas Londrina, perdeu 1,65% (limite 10%); logística teve 0 em ambos. Misses 0/700 e 0/722; ruído (soma das diferenças absolutas entre tocadas) 6 e 9. O Jev simulado não mede relevância real, e o ganho é próximo ao ruído observado. Detalhes e repetição de Farmácia após completar a fita estão no HANDOFF. Sementes e filtros continuam desligados por padrão, aguardando decisão.
  - **Funil:** `ignorados_ranking`, `sementes_ranking`, `sementes_ranking_entregaram`, `sementes_vagas_teto`, `ranking_vencidas` (no relatório, `sementes_vagas_teto` mostra os excedentes que não foram ao Jev).
  - **`--sem-ranking`** (em `descoberta.py` e `teste_massa.py`) desliga tudo (massa de controle). **`--com-prioridade-area`** liga as sementes; `--sem-prioridade-area` força desligar e vence se as duas vierem juntas. O `lote.json` grava as flags.
- **A/B (replay da busca do `massa-v88` r1, Jev e planejador simulados, E3a/E5/E6 ao vivo; 10 perfis; `massa-sim\item10\ab2`).** Todos os modos com o filtro de local na Gupy por empresa, menos a "base" (= motor antes do item 10):

  | Modo | Sondados | Sondados no teto | Compatíveis fase 1 | Compatíveis total | Mediana `fim_s` |
  |---|---|---|---|---|---|
  | base (sem ranking, sem filtro Gupy) | 102 | 64 | 100 | 639 | 5,22 |
  | sem ranking (`--sem-ranking`) | 98 | 60 | 100 | 638 | 5,51 |
  | **só evitar (padrão)** | 69 (−30%) | 38 (−37%) | 100 | 634 (−0,6%) | 4,70 |
  | só sementes (teste) | 98 | 59 | 100 | 575 (−10%) | 4,81 |
  | ranking completo (`--com-prioridade-area`) | 79 | 37 | 100 | 597 (−6,4%) | 4,75 |

  Com o arquivo vencido (todas as datas em 2026-01-01), o funil fica igual ao `--sem-ranking` (`ignorados_ranking` = 0, `sementes_ranking` = 0, `ranking_vencidas` = 284). O A/B é *in-sample* (o ranking foi treinado nesses perfis): vale como teste funcional.
  - **A/B final (rodada 3, `massa-sim\item10\ab3`, ranking com 280 hosts):** padrão contra `--sem-ranking`, mesmos 10 perfis.
    - Compatíveis: **636 → 636 (0,0%)**; na fase 1, 100 → 100.
    - Sondados: 96 → 70 (−27%); no teto: 58 → 39 (−33%).
    - Mediana `fim_s`: 4,83 → 4,79 s. Como a E5 roda ao vivo, há ruído de cerca de ±1 s por run.
    - 0 protegidos ignorados.
    - Por perfil (sem → padrão): Vendas Londrina 89 → 92 e Garçom Campinas 80 → 77.
  - **Por que as sementes ficaram desligadas:** o critério era o ranking completo ficar a no máximo −1% do sem ranking, e ficou a −6,4%. Mesmo com o filtro, a empresa entra com até 50 vagas **do estado** (o filtro é por UF), quase todas de outro cargo, e elas ocupam as 100 classificações do Jev (`MAX_JOBS_E7`) antes dos agregadores. Garçom Campinas: `cocobambu.gupy.io` deixa 48 vagas de SP, nenhuma em Campinas (49 descartadas), só 3 a 7 compatíveis, e o total cai de 79 para 56 (Melhores Empregos 36 → 26 compatíveis; 26 vagas sem classificação). Vendas Londrina (o teto do Jev já estava cheio, com 106 a 133 vagas sem classificação): `ambev.gupy.io` deixa 25 vagas do PR, 22 classificadas e 6 compatíveis, e o total cai de 90 para 75. Sem filtro (rodada 1) era 89 → 49. Com C, o primeiro A/B de sementes ainda deu −3,2% (garçom Campinas −11,1%); o limite de 10 melhorou o total para −0,91%, mas administração Fortaleza perdeu 17,5%, acima do máximo de 10%. Portanto, as sementes continuam desligadas; ver o resultado completo em "Fila global do Jev com troca no teto".

## Empregadores do plano de IA desligados (HANDOFF 6.6-11, A1)

- **`USE_EMPRESAS_PLANO = False`** (decisão 1A do Victor, P-019): os `employers` do plano (E2) não viram candidatos no E4, nem como domínio nem como palpite de slug Gupy, e não entram em `funil.dominios_brutos`. Na v8.9 eles deram 0 compatíveis só do plano em 14 perfis e custaram +7,7% de `fim_trabalho_s` (151 contra 110 sondados); 24 dos 66 estavam no `evitar` do ranking.
- **`--com-empresas-plano`** (em `descoberta.py` e `teste_massa.py`) volta ao comportamento anterior. O `teste_massa.py` repassa a flag ao subprocesso do lote e ao `rodar_um`, e a grava nas flags do `lote.json`. Retomar um lote antigo registra a diferença de flags em "retomadas".
- **Desligado, o banco de empregadores não é podado:** sem sondagem não há `dominio_inexistente`, então `prune_employers` não roda e o `plano_base` de `cache_areas.json` fica como está (`alucinacao.removidos_do_banco` = []).
- **O plano não mudou:** schema, prompt e `BASE_KEYS` continuam pedindo `employers`, então o `cache_areas.json` vale nos dois modos. O run registra `empresas_plano` ("desligadas"/"ligadas") e `n_employers_plano`.
- **Replay rápido** (`massa-sim\item11\A1`, `replayA1.py`: v88 r1, Jev simulado, E5/E6 ao vivo; 6 perfis × 1; padrão contra `--com-empresas-plano`):

  | modo | sondados | do plano | compatíveis | sem BNE/TB/ME | compatíveis do plano | mediana `fim_s` | soma `fim_trabalho_s` |
  |---|---|---|---|---|---|---|---|
  | `--com-empresas-plano` | 71 | 16 | 403 | 147 | 0 | 4,23 s | 108,9 s |
  | **padrão (desligado)** | 59 | 0 | 386 | 149 | 0 | 4,42 s | 98,4 s |

  A diferença no total vem dos agregadores (Lanchonete RJ 63 → 55 e Qualidade POA 77 → 67, ruído da coleta ao vivo); sem eles, 147 → 149. A mediana de `fim_s` tem ruído de ±1 s por run (1 repetição); o trabalho total caiu 9,6%. Teste: `massa-sim\item11\teste_A1.py`.

## Cassete (A/B determinístico) (HANDOFF 6.6-12, passo 1)

Dois replays iguais ao vivo diferiam ~15% nas compatíveis (604 × 531 em 16 perfis), porque BNE, Trabalha Brasil e os sites respondem diferente a cada vez. O cassete grava as respostas HTTP de um run e as toca depois, com a mesma demora, para dois modos do motor lerem a mesma "internet". Só serve para teste: sem `--cassete`, nada muda.

- **Motor (`descoberta.py`):** o bloco `requests.request` + leitura do corpo do `http()` virou `_baixar()` (`_baixar_vivo()` é o código de antes). Com `descoberta.CASSETE` (padrão `None`), a requisição passa pelo cassete. `rate_wait`, robots, `pre_send`, rastro e contadores ficam no `http()`, então o motor não sabe que está tocando uma fita. Passam pelo cassete a E3a (Gupy), a E3b do SearXNG (que usa o `http()`; por isso o lote tocando a fita não aquece o SearXNG), a E5, a E6 e os `robots.txt`. O replay do `massa-sim\item12` já usa a busca gravada do v88, e o Jev/OpenAI não usam o `http()`.
- **`cassete.py`:** classe `Cassete(caminho, modo)`, com trava, contadores `hits`, `misses`, `reusadas`, `gravadas` e `requisicoes`, e `salvar()`. Um `.json.gz` por run.
  - Chave: `(método, URL, data, cabeçalhos extras, n-ésima ocorrência no run)`. O `X-Tenant` do InHire entra na chave, porque todos os tenants usam a mesma URL. `Authorization`, token e chave ficam fora da chave e não vão para a fita.
  - Entrada: status, `Location` e `Content-Type`, corpo (gzip + base64), `cut`, `encoding`, `ms` (até os cabeçalhos), `ms_total` (até o fim do corpo) e `to`. Se deu erro, grava a exceção (`timeout`, `conn` com a mensagem, que preserva a detecção de DNS, ou `outra`) e o `ms`.
  - **Tocar:** o timeout do `requests` é por operação (conexão e cada leitura), não pelo total, e ao vivo uma resposta chega mesmo com `ms` > `to` (ex.: cabeçalhos em 6,3 s com timeout de 5,1 s). Por isso só vira `Timeout` (dorme o timeout, determinístico) quando o timeout de agora é menor que o da gravação e `min(ms, to gravado)` não cabe nele. Senão, dorme `ms_total`; se isso passar de prazo + 1 s, corta o corpo como a leitura ao vivo. Uma exceção gravada dorme o `ms` gravado (ou o timeout, pela mesma regra) e é levantada de novo. Uma URL pedida mais vezes que na gravação (re-sondagem em outra ordem) repete a última resposta gravada e conta em `reusadas`. Uma chave ausente levanta `ConnectionError("cassete: miss")`, que o motor trata como erro de conexão, e conta em `misses` (com até 50 exemplos).
  - **Modos:** `gravar` (rede ao vivo, fita nova), `tocar` (só a fita) e `gravar-faltantes` (toca o que a fita tem e grava ao vivo o que falta).
- **`teste_massa.py`:**
  - `--cassete gravar|tocar|gravar-faltantes` e `--cassete-dir` (padrão `<dir>/fitas`). Fita: `<cassete-dir>/<perfil>-r<rodada>.json.gz`.
  - `--sim-latencia <arquivo>` (só com `--sim`): o Jev simulado dorme uma latência sorteada da lista de segundos do arquivo. A semente é `perfil|rodada|vaga`, então a mesma vaga demora o mesmo nos dois modos de um A/B. O arquivo versionado `massa-v88/lat_jev_v88.json` tem 5.000 latências reais do lote v8.9 (mediana 1,60 s, p90 2,85 s).
  - As flags vão para o subprocesso do lote e para as `flags` do `lote.json` (só quando usadas, então lotes antigos não mudam). Com `--cassete`, o subprocesso roda com `PYTHONHASHSEED=0`: a ordem de `set` de strings muda a cada processo (ex.: a "vaga de amostra do sitemap"), e outra URL pedida vira miss. O JSON do run grava o bloco `cassete` (modo, arquivo, requisições, hits, misses, reusadas, gravadas, exemplos de miss), e o `resumo.jsonl`, o resumo dele.
- **Uso no A/B:** grave uma vez, ao vivo, com o modo **base**. Depois toque a mesma fita nos dois modos, cada modo numa pasta (`--dir`) e com a mesma `--rodada`, porque a fita e a semente da latência dependem da rodada.

```powershell
$env:PYTHONIOENCODING='utf-8'
# 1) gravar (ao vivo, modo base): um .json.gz por perfil em massa-sim\ab\fitas
python teste_massa.py --sim --sem-esperas --sem-repeticao --so <ids> --dir massa-sim\ab\grav --cassete gravar --cassete-dir massa-sim\ab\fitas --sim-latencia massa-v88\lat_jev_v88.json
# 1b) completar a fita no proprio modo base (o tocar e mais rapido que o ao vivo e alcanca URLs que a gravacao nao pediu)
python teste_massa.py --sim --sem-esperas --sem-repeticao --so <ids> --dir massa-sim\ab\uniao --cassete gravar-faltantes --cassete-dir massa-sim\ab\fitas --sim-latencia massa-v88\lat_jev_v88.json
# 2) tocar a mesma fita em cada modo (pastas diferentes, mesma rodada)
python teste_massa.py --sim --sem-esperas --sem-repeticao --so <ids> --dir massa-sim\ab\base --cassete tocar --cassete-dir massa-sim\ab\fitas --sim-latencia massa-v88\lat_jev_v88.json
python teste_massa.py --sim --sem-esperas --sem-repeticao --so <ids> --dir massa-sim\ab\novo --cassete tocar --cassete-dir massa-sim\ab\fitas --sim-latencia massa-v88\lat_jev_v88.json <flag do modo novo>
# 3) (opcional) unir fitas: o modo novo pede URLs que a base nao pediu (misses); grava so essas e depois toca os dois modos de novo
python teste_massa.py --sim --sem-esperas --sem-repeticao --so <ids> --dir massa-sim\ab\uniao_novo --cassete gravar-faltantes --cassete-dir massa-sim\ab\fitas --sim-latencia massa-v88\lat_jev_v88.json <flag do modo novo>
```

- **Unir fitas:** o `gravar-faltantes` acrescenta à mesma fita o que faltou (as entradas existentes não mudam). Depois disso, os dois modos tocam sem miss. As respostas novas são de outro momento, então, se a união pesar no A/B, grave a fita com os dois modos na mesma janela de tempo. **Rode o `gravar-faltantes` uma vez também no modo base, logo depois de gravar:** a fita crua tem ~3% de miss mesmo no modo que a gravou, porque o tocar é mais rápido que o ao vivo (sem a disputa de CPU da rede, o motor chega a URLs que a gravação não alcançou antes do prazo, como o `sitemap.xml` depois da home). Esses misses se repetem iguais a cada tocada; a união elimina todos.
- **Memória de fontes:** gravar vai à rede e, sem `--sim`, pode mudar o `cache_fontes.json`. Faça backup antes e restaure depois. O `--sim` já usa caches isolados em `<dir>`.
- **Aceite** (16 perfis do `massa-sim\item12\roda_rp.ps1`: replay da busca do `massa-v88` + `--sim`; `massa-sim\item12\roda_cass.ps1` e `analisar_cass.py`; números no HANDOFF 6.6-12):
  - fita crua (só `gravar`), 2 tocadas: Σ|Δ compatíveis| = 11 em 549,5 (**2,0%**; ao vivo ~15%), 15/16 perfis idênticos; misses 59 de 1.786 requisições (3,3%), iguais nas duas tocadas;
  - fita unida (`gravar` + `gravar-faltantes` no modo base: +58 respostas ao vivo), 2 tocadas: Σ|Δ| = **0 em 555 (0,0%)**, 16/16 idênticos; **misses 0 de 1.804**;
  - `cache_fontes.json` inalterado (hash `68249C83…`) nas 6 passadas.
  - Teste: `massa-sim\item12\qa\teste_cassete.py` (servidor HTTP local).

## Fila global do Jev com troca no teto (HANDOFF 6.6-12, passo 2: C)

Antes, o `E7Stream` mandava cada lote ao Jev em ordem (FIFO por lote) e o teto de 100 classificações da fase 1 (`MAX_JOBS_E7`) era de quem chegava primeiro. Uma fonte grande que chegava cedo (Gupy nacional, página inteira de empresa) ocupava o teto, e as vagas boas que chegavam depois (local ok e título da área) iam para o backlog sem nota.

- **Motor (`descoberta.py`, `JEV_FILA = True`):**
  - O Jev roda num `PrioPool` (o mesmo da sondagem; `JEV_PAR` = 8 workers). A prioridade é `_chave(vaga)` = (banco de talentos, local não ok, sem palavra da área no título, fonte não nova, rank), a mesma ordem que antes valia só dentro do lote. Agora ela vale entre lotes: a melhor vaga pendente é a próxima a ser classificada.
  - **Troca no teto, sem reserva (decisão 3A):** vaga que chega com o teto cheio tira a **pior vaga pendente** (que ainda não começou; no empate de chave, a que chegou por último, a mesma que a fila rodaria por último), se tiver prioridade melhor. A trocada vai para o backlog com `nao_classificada = "teto"` e `trocada_por_prioridade = true`; o `sel` não muda. A troca usa `Future.cancel()` sob a trava do stream; se a pior já começou (`cancel()` = False), tenta a próxima.
  - `pend` (vagas na fila que ainda não começaram) e `trocas` (contador); `_one_pend` tira a vaga de `pend` ao começar. `requeue` (fase 2) e `drain` usam a mesma fila; `drain` descarta as canceladas. A fase 2 (`top_up`, teto `sel + 60`) também troca.
  - O run grava `funil.fase1.jev_fila` e `funil.fase1.trocas_teto` (e `funil.fase2.trocas_teto` quando a fase 2 roda). O relatório mostra a linha "trocas no teto do Jev" no funil.
  - **`--sem-fila-jev`** (em `descoberta.py` e `teste_massa.py`) volta ao comportamento anterior (`ThreadPoolExecutor`, FIFO por lote, teto por ordem de chegada). O `teste_massa` repassa a flag ao subprocesso e a grava nas `flags` do `lote.json` (só quando usada); o `resumo.jsonl` ganha `jev_fila` e `trocas_teto`. A flexibilização (`flex_run`) não mudou.
- **A/B com o cassete** (16 perfis do `massa-sim\item12\roda_rp.ps1`, fita do passo 1 + `gravar-faltantes` em C; 2 tocadas por modo; `massa-sim\item12\analisar_ab.py`, `medidas_c_ab.json`):

  | Medida | base (`--sem-fila-jev`) | **C (padrão)** | Δ | Critério |
  |---|---|---|---|---|
  | Compatíveis (fase 1 + fase 2, média das 2 tocadas) | 556,0 | **592,5** | **+6,6%** | ≥ +8% (entre +3,5% e +8%: reportar) |
  | Pior perfil | — | — | 0 (nenhum cai) | queda ≤ 2 |
  | Acertos (meta na fase 1) | 12 | 12 | 0 | C ≥ base |
  | t10 mediano (12 perfis com ≥ 10) | 11,50 s | 10,32 s | −1,18 s | ≤ +0,3 s |
  | `fim_s` mediano | 14,46 s | 13,13 s | −1,33 s | ≤ +0,5 s |
  | Vagas de local não ok classificadas | 606 | 575,5 | −5,0% | queda ≤ 25% |
  | Vagas na flex passo 3 | 355 | 339 | −4,5% | queda ≤ 25% |
  | Trocas no teto | 0 | 178 | | |
  | Misses do cassete | 0 de 1.813 | 4 de 1.816 (0,22%) | | ≤ 2% |
  | Ruído Σ\|r1 − r2\| | 0 | 1 | | C ≤ base |

  Ganharam: varejo São Paulo 53 → 65, produção industrial SP 58 → 67,5, administração Fortaleza 28 → 37, RH Rio 62 → 67, compras Goiânia 66 → 67; os outros 11 ficaram iguais. O ruído de 1 (produção industrial 67 × 68) vem da troca no teto: `cancel()` depende de a vaga já ter começado, o que varia com a ordem das threads.
- Testes: `massa-sim\item12\qa\teste_fila.py` (fila, limite de 10 por semente, excedentes fora da fase 2 e modo desligado) e `teste_qa_fila.py` (QA adversarial; os mutantes `sem_cancel` e `sem_backlog` precisam falhar).
- **A/B inicial das sementes com C, sem limite por fonte (passo 4; histórico): não passou.** Com o cassete nos 10 perfis do item 10, no mesmo cenário (memória vazia, `plano_reserva`, busca do v88 por texto de consulta; `massa-sim\item12\replay_qa_cass.py`, `cadeia_s.ps1` + `cadeia_s_toca.ps1`, fita `fitas10` = gravar + `gravar-faltantes` nos dois modos; `medidas_sementes_ab.json`), padrão contra `--com-prioridade-area`, ambos com C, 2 tocadas por modo:

  | Medida | padrão (sem sementes) | `--com-prioridade-area` | Δ | Critério 5.4 |
  |---|---|---|---|---|
  | Compatíveis (média das 2 tocadas) | 682,5 | 661,0 | **−3,2%** | ≥ −1% |
  | Pior perfil | 81 | 72 | **−11,1%** (garçom Campinas) | perda ≤ 10% |
  | Fase 1 / acertos | 100 / 10 | 100 / 10 | 0 | |
  | t10 / `fim_s` medianos | 10,00 s | 9,97 s | −0,03 s | |
  | Trocas no teto | 135,5 | 194,0 | | |
  | Misses | 0 de 998 | 0 de 1.015 | | |
  | Ruído Σ\|r1 − r2\| | 1 | 0 | | |

  Por perfil (padrão → com): garçom Campinas 81 → 72, vendas Londrina 89 → 80, administração Fortaleza 49 → 45, enfermagem Recife 78,5 → 78, farmácia Salvador 95 → 96; os outros 5 iguais. 9 perfis receberam semente (seg. da informação, 2). As que pesaram: `cocobambu.gupy.io` (garçom: 47 vagas de SP, 31 classificadas, 7 relevantes, 30 vagas locais de agregador sem nota) e `ambev.gupy.io` (vendas: 24 vagas do PR, 15 classificadas, 6 relevantes). **A troca de C não protege os agregadores dessas vagas:** a vaga da semente é do estado, então tem `local_ok = True` (só `city_match = False`) e disputa o teto com a mesma prioridade das vagas da cidade. A ação P-026, 2A — limite por semente — foi implementada e medida abaixo.
- **Passo 4b: `city_match` na `_chave` (decisão 3A do Victor): testado e REVERTIDO (P-026, 1B); as sementes continuam desligadas.** Motivo da reversão: +0,7% no total dos 26 perfis, mas varejo São Paulo −14% (65 → 56). E C + cidade também não salvou as sementes (−2,9%). O motor voltou à `_chave` do commit `2e489a7`. Abaixo, o registro do experimento. A ideia era a vaga da cidade passar à frente da vaga com local ok só por ser do estado. **Posição testada:** depois de "palavra da área no título", não antes. Nas vagas de local ok classificadas, a relevância é de ~0–18% sem palavra da área contra 61–84% com ela, enquanto cidade × estado dá resultado misto (padrão 10 perfis: estado 0,83 × cidade 0,72; 16 perfis: 0,56 × 0,60). Fitas `fitas10` (10 perfis) e `fitas` (16), 0 misses nos 10 perfis (não precisou de `gravar-faltantes`), 2 tocadas por modo, `cache_fontes.json` intacto; `massa-sim\item12\cadeia_cid_base.ps1` (motor do `2e489a7`) e `cadeia_cid.ps1` (motor com a cidade).

  A/B 5.4 de novo, agora com C + `city_match` (`medidas_cidade_sementes_ab.json`): **não passou.**

  | Medida | padrão | `--com-prioridade-area` | Δ | Critério 5.4 |
  |---|---|---|---|---|
  | Compatíveis | 684,0 | 664,5 | **−2,9%** | ≥ −1% |
  | Pior perfil | garçom Campinas 81 | 72,5 | **−10,5%** (vendas Londrina 91 → 82, −9) | perda ≤ 10% |
  | t10 mediano | 10,33 s | 9,90 s | −0,43 s | |
  | Trocas no teto | 221,5 | 278,5 | | |
  | Ruído Σ\|r1 − r2\| | 2 | 5 | | |

  **Por que a cidade não resolve as sementes:** em garçom, as 47 vagas de `cocobambu.gupy.io` chegam em 2,6 s; 38 não têm palavra da área e são do estado (`local_ok` True, `city_match` False). Elas são classificadas entre 2,6 e 7,4 s, antes de os agregadores chegarem (11–12 s), e por isso não há nada pendente para trocar. É o caso de "reserva", que a decisão 3A excluiu.

  No total, o `city_match` não piorou o padrão (padrão do `2e489a7` × padrão com a cidade, ambos sem sementes; `medidas_cidade_padrao10.json` e `medidas_cidade_padrao16.json`):

  | Medida | 10 perfis: `2e489a7` | 10 perfis: com cidade | 16 perfis: `2e489a7` | 16 perfis: com cidade |
  |---|---|---|---|---|
  | Compatíveis | 682,0 | 684,0 (**+0,3%**) | 587,0 | 594,0 (**+1,2%**) |
  | Pior perfil | | 0 | | varejo São Paulo 65 → 56 (−13,8%) |
  | Acertos | 10 | 10 | 12 | 12 |
  | t10 mediano | 9,99 s | 10,33 s (+0,34) | 10,50 s | 10,48 s (−0,02) |
  | `fim_s` mediano | 9,99 s | 10,33 s | 13,55 s | 13,92 s (+0,37) |
  | Trocas no teto | 144,0 | 221,5 | 178,0 | 240,0 |
  | Misses | 0 | 0 | 2 (0,11%) | 4 (0,22%) |
  | Ruído | 0 | 2 | 0 | 0 |

  Nos 26 perfis, 1.269 → 1.278 (+0,7%), mas a soma esconde trocas grandes entre perfis, e por isso o Victor decidiu reverter (P-026, 1B):
  - **RH Rio 61 → 77:** saem vagas sem palavra da área e fora da cidade (21 classificadas, 1 relevante) e entram as sem palavra da área e da cidade (33 classificadas, 19 relevantes).
  - **Varejo São Paulo 65 → 56:** a base classificava 33 vagas com palavra da área fora da cidade (23 relevantes). A chave nova classificou só 10 delas (0 relevantes) e 90 da cidade (56 relevantes). Como o "compatível" conta `local_ok` (estado), as vagas do estado também contam.
  - vendas Londrina +2, administração Fortaleza +1, produção industrial SP −1; os outros, iguais.

- **A/B das sementes com limite 10 e C (P-026, 2A; `medidas_sementes_jev10_ab.json`):** padrão contra `--com-prioridade-area`, 10 perfis de `fitas10`, duas tocadas por modo, cassete completado com `gravar-faltantes` antes das tocadas, versão com o contador corrigido (a cota da semente só é consumida quando a vaga é admitida ao teto global ou a troca dá certo). O total foi **603,5 → 598 (−0,91%)**, dentro do limite de −1%; misses 0 nos dois modos. Nenhuma fonte de semente passou de 10 vagas ao Jev. **Não passou no critério por perfil:** administração Fortaleza caiu de 48,5 para 40 (**−17,5%**; limite: no máximo −10%). Causa: a semente `grupocasteloborgesvagas.pandape.infojobs.com.br` chega em ~4 s com 13 vagas, 10 são classificadas e só 1 é compatível; elas gastam o teto global (100) antes da BNE (~18 s), cujas vagas (4 a 12 compatíveis no modo padrão) viram backlog. Decisão do Victor (P-043, 1A): manter o limite como código sob a flag e **deixar as sementes desligadas** (`USE_PRIORIDADE_AREA = False`).

  | Perfil | Padrão (média) | Com sementes (média) | Δ |
  |---|---:|---:|---:|
  | Administração Fortaleza | 48,5 | 40 | −17,5% |
  | Direito Campinas | 67 | 67 | 0,0% |
  | Enfermagem Recife | 78 | 78 | 0,0% |
  | Farmácia Salvador | 94 | 94 | 0,0% |
  | Garçom Campinas | 81 | 84 | +3,7% |
  | Logística Rondonópolis | 0 | 0 | sem base para percentual |
  | Química Recife | 24 | 24 | 0,0% |
  | Segurança da Informação Rio | 44 | 44 | 0,0% |
  | Varejo Goiânia | 76 | 80 | +5,3% |
  | Vendas Londrina | 91 | 87 | −4,4% |

  Totais das tocadas: padrão **606, 601**; com limite **598, 598**.

- **Cadastro de empresas fora da Gupy (item 11, Fase B) — DESLIGADO por padrão** (`USE_CADASTRO = False`; **`--com-cadastro`** liga, `--cadastro-n` muda N, padrão 2). `rastreio_empresas.py` (rodado à mão: `python rastreio_empresas.py --k 1000`, incremental) lê o sitemap da Pandapé e os slugs Greenhouse/Lever de `empresas_sementes.json`, respeita o robots, 1 req/s, e grava `empresas_ats.json` (fora do git, escrita atômica) com as vagas por área × UF. Com a flag, a busca injeta até N empresas com evidência na área × UF (origem "cadastro", prioridade 0, pela URL do ATS), 10 vagas por empresa, enviadas ao Jev com `SEMENTE_JEV_MAX = 10` e o filtro de título estrito; O arquivo com mais de 7 dias é ignorado. O filtro estrito padrão vale só para as fontes do cadastro (as sementes seguem `--semente-filtro-titulo`). Os radicais de área do rastreio usam o nome da área e só termos distintivos (`DF_MAX`); `rastreio_empresas.py --recalcular` refaz o resumo sem rede. Sem a flag o comportamento não muda. O run grava `funil["cadastro"]`.
  **A/B com cassete (`medidas_cadastro_ab.json`; 10 perfis, 2 tocadas, Jev simulado): não passou.** Compatíveis 606 → 597 (−1,5%; limite −1%); sem agregadores 142 → 156; mediana `fim_s` 17,14 → 17,15 s; vagas do cadastro ≤ 17 por run, 1 de 107 de local não ok; bne em Goiânia 12 → 4 e melhoresempregos em Londrina 19 → 5 (os agregadores perdem classificações). Pior perfil: varejo Goiânia −12. Rastreio K = 1000: 1.013 empresas, ~52 min. Decisão: flag desligada, item fechado como "memória apenas" (ver HANDOFF 6.6-11).

## Mudanças da v8.8: fase 1 = 1ª entrega (meta ou 40 s)

Rerun real v8.7 (10 perfis, `massa-v87/`): 7/10 bateram a meta, mas `fim_s` passou de 40 s em 4 runs (Recife 47,5; Anápolis 52,4; adm Florianópolis 41,4; Manaus 40,7), embora a 10ª compatível tenha chegado entre 13,9 e 37,0 s. O rabo era trabalho que continuava depois da meta (sondagens tardias, re-sondagens, coletas e Jev).

`fim_s` passa a significar a **1ª entrega ao usuário**: a fase 1 fecha quando a meta de compatíveis é batida (`fechou_por: meta`, no fim da classificação que fez a 10ª), em `FASE1_MAX_S = 40` s (`prazo`) ou quando todo o trabalho acaba (`concluida`), o que vier primeiro. **Nada é cancelado**: o que está em voo termina, entra no total e conta na decisão da fase 2 (que só roda se, com esse trabalho, a meta ainda não foi batida). `funil.fase1` ganhou `fechou_por`, `compativeis_fim_trabalho` e `fim_trabalho_s`; o relatório mostra os dois números.

Nos dados do rerun: os 7 acertos fechariam entre 13,9 e 37,0 s (Recife: 16,5 s com 10; as outras 47 chegam até ~47,5 s; total 57) e adm Florianópolis fecharia em 40 s com 2. Validado no `--sim` (Jev simulado) nos três caminhos: meta (`fim_s` = `e7_end_s` da 10ª, total preservado), prazo (contagem = compatíveis classificadas até o corte) e concluída.
