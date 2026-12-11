# Revisão dos termos por área (HANDOFF 6.6-7)

Resumo: 203 termos-núcleo em 67 áreas; ok 147, raro 50, so_fora 6; 9 equivalentes a outro termo da área na Gupy (≡).

Gerado em 11/12/2026 11:20 de `termos\candidatos.json` (lote `massa-v88`, títulos com fit ≥ 0.7) e `termos\validacao_gupy.json` (Gupy ao vivo em 2026-12-11).

- **termo**: forma consultada na Gupy (sem acento/preposição; a API ignora os dois e o gênero). **cobre**: termos mais longos que este já traz (a Gupy exige todas as palavras).
- **veredito**: ok (≥ 20 na Gupy BR), raro (1–19), so_fora (0 na Gupy, mas o lote achou relevantes em BNE/Trabalha Brasil/outros: vale para os agregadores), descartar (0 e só Gupy). `≡ X`: mesmas contagens que X na Gupy (a busca casa por radical: auditor = auditoria, agronomo = agronomia e pega até "AGRONOMICA"); basta um dos dois lá, o outro só serve aos agregadores.
- **UFs**: SP, MG, PE, BA, PR, GO, PA, AM (total por UF; `?` = não consultado). **lote**: vagas relevantes distintas no lote (G = Gupy, A = agregadores e outros). **prec.**: relevantes / classificadas com o mesmo termo na área.
- Marque em cada linha: manter / tirar / trocar por (e acrescente o que faltar).

## Administração
Chaves do banco: `administracao|estagio|BR`, `administracao|junior|BR`, `administracao|pleno|BR`, `administracao|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **administracao** | ok | 213 | 41 | 69 | 12 | 1 | 12 | 10 | 13 | 6 | 4 | 38 (37/1) | 0.88 |  | analista administracao pessoal, analista administracao vendas, assistente administracao pessoal, administracao empresas +13 | Pessoa Estagiária de Administração - Centro/RJ |
| **administrativo** | ok | 2570 | 97 | 967 | 210 | 54 | 147 | 165 | 83 | 36 | 25 | 6 (5/1) | 0.86 |  | assistente administrativo, ambevi administrativo | Estágio Nível Superior (gestão/administrativo) - Gerência As |

Termos atuais que trouxeram relevantes da Gupy no lote: administracao (72), estagio administrativo (6) (de 29 consultados).

## Agronomia
Chaves do banco: `agronomia|estagio|BR`, `agronomia|junior|BR`, `agronomia|pleno|BR`, `agronomia|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **engenheiro agronomo** | raro | 4 | 0 | 0 | 0 | 0 | 0 | 1 | 1 | 0 | 0 | 36 (2/34) | 0.95 | Trabalho Agropecuário |  | ENGENHEIRO AGRÔNOMO |
| **agronomia** | ok | 40 | 6 | 5 | 2 | 0 | 1 | 4 | 1 | 0 | 0 | 9 (8/1) | 0.69 |  | inovacao agronomia, engenheiro agronomia | Estágio Agronomia - Rio Grande do Sul |
| **agronomo** | ok ≡ agronomia | 40 | 6 | 5 | 2 | 0 | 1 | 4 | 1 | 0 | 0 | 8 (0/8) | 0.89 |  | engenheiro agronomo desenvolvimento, engenheiro agronomo beneficiamento, vendedor agronomo | Trainee de Vendas (Agrônomo) - (Vaga exclusiva para PCD) |

Termos atuais que trouxeram relevantes da Gupy no lote: agronomia (13) (de 28 consultados).

## Atendimento ao Cliente
Chaves do banco: `atendimento ao cliente|junior|BR`, `atendimento ao cliente|pleno|BR`, `atendimento ao cliente|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **assistente atendimento** | ok | 248 | — | 92 | 14 | 3 | 6 | 22 | 1 | 2 | 4 | 18 (18/0) | 0.90 |  | assistente atendimento cliente, assistente atendimento clientes, assistente atendimento part | Sicredi Sudoeste Araxingu / Assistente de Atendimento - Sape |
| **atendente experiencia cliente** | raro | 17 | — | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 17 (17/0) | 1.00 |  |  | Atendente Experiencia Cliente / Fortaleza/CE / Home Office |
| **atendimento cliente** | ok | 121 | — | 60 | 12 | 0 | 3 | 3 | 11 | 0 | 0 | 7 (7/0) | 0.47 |  | operador atendimento cliente, especialista atendimento cliente, supervisor atendimento cliente, agente atendimento cliente +5 | Banco de Talentos - Área de Atendimento ao Cliente |
| **atendente** | ok | 7256 | — | 3286 | 403 | 116 | 118 | 482 | 160 | 42 | 12 | 4 (2/2) | 0.67 | Lanchonete e Alimentação | atendente suporte, atendente servico suporte, atendente loja, atendente suporte cliente +2 | Atendente Jr. |

Termos atuais que trouxeram relevantes da Gupy no lote: atendimento ao cliente (50), atendente (24), atendente suporte (9), cliente (3) (de 26 consultados).

## Auditoria
Chaves do banco: `auditoria|estagio|BR`, `auditoria|junior|BR`, `auditoria|pleno|BR`, `auditoria|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **auditor** | ok | 213 | 28 | 84 | 20 | 2 | 9 | 17 | 5 | 3 | 6 | 37 (17/20) | 0.71 |  | auditor interno, auditor saude, auditor cubagem, auditor contas medicas +4 | Auditor(a) - Biotecnologia - CIF - Avaré |
| **auditoria** | ok ≡ auditor | 213 | 28 | 84 | 20 | 2 | 9 | 17 | 5 | 3 | 6 | 26 (24/2) | 0.93 |  | assistente auditoria, analista auditoria, analista auditoria interna, especialista auditoria interna +14 | Pessoa Estagiária de Auditoria (Cursando Nível Médio) |

Termos atuais que trouxeram relevantes da Gupy no lote: auditoria (88) (de 23 consultados).

## Biomedicina
Chaves do banco: `biomedicina|junior|BR`, `biomedicina|pleno|BR`, `biomedicina|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **biomedico** | ok | 103 | — | 36 | 11 | 1 | 4 | 4 | 2 | 0 | 1 | 37 (2/35) | 0.65 | Medicina | biomedico esteta | Biomédico |
| **biomedicina** | ok | 26 | — | 5 | 3 | 0 | 1 | 1 | 0 | 0 | 1 | 7 (7/0) | 0.35 |  | docentes biomedicina | PROFESSOR - BIOMEDICINA - MACAPA/AP |

Termos atuais que trouxeram relevantes da Gupy no lote: biomedicina (8) (de 16 consultados).

## Ciência de Dados
Chaves do banco: `ciencia de dados|estagio|BR`, `ciencia de dados|junior|BR`, `ciencia de dados|pleno|BR`, `ciencia de dados|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **cientista dados** | ok | 37 | 0 | 14 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 6 (6/0) | 0.26 |  | cientista dados especialista, casa cientista dados, cientista dados itau | Cientista de Dados |
| **analista dados** | ok | 144 | 0 | 58 | 13 | 0 | 2 | 7 | 4 | 2 | 0 | 5 (0/5) | 0.83 |  | analista ciencia dados | 8534 - Analista de Dados Junior |
| **coletor dados** | so_fora | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 5 (0/5) | 0.17 |  |  | Coletor de dados |
| **especialista ciencia dados** | raro | 5 | 0 | 4 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 4 (4/0) | 1.00 |  |  | Especialista em Ciência de Dados I |
| **ciencia dados** | raro | 14 | 1 | 11 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 2 (2/0) | 1.00 |  | gerente ciencia dados, coordenador ciencia dados | Estagiário de Ciência de Dados |

Termos atuais que trouxeram relevantes da Gupy no lote: ciencia dados (11), cientista (9), analista machine (1) (de 31 consultados).

## Compras
Chaves do banco: `compras|estagio|BR`, `compras|junior|BR`, `compras|pleno|BR`, `compras|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **compras** | ok | 221 | 18 | 116 | 11 | 9 | 2 | 15 | 0 | 3 | 1 | 18 (15/3) | 0.75 |  | analista compras, assistente compras, especialista compras, coordenador compras +14 | Estágio em Compras |
| **comprador** | ok | 126 | 0 | 67 | 10 | 1 | 1 | 6 | 1 | 2 | 3 | 15 (14/1) | 0.58 |  | comprador internacional, comprador servicos | COMPRADOR JR- MOGI DAS CURZES |

Termos atuais que trouxeram relevantes da Gupy no lote: compras (49), comprador (17), comprador servicos (1) (de 19 consultados).

## Construção Civil
Chaves do banco: `construcao civil|junior|BR`, `construcao civil|pleno|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **engenheiro civil** | ok | 38 | — | 20 | 4 | 0 | 1 | 2 | 4 | 0 | 1 | 79 (0/79) | 0.95 | Engenharia Civil | engenheiro civil estruturas, engenheiro civil obras | Engenheiro civil |
| **construcao civil** | ok | 34 | — | 17 | 2 | 0 | 1 | 1 | 0 | 0 | 0 | 14 (14/0) | 0.54 |  | profissionais construcao civil, assistente construcao civil, agente construcao civil | Engenheiro / Custos - Construção Civil |
| **obras infraestrutura** | ok | 21 | — | 11 | 5 | 0 | 0 | 0 | 0 | 0 | 0 | 5 (5/0) | 1.00 |  |  | Engenheiro de Produção - Obras de Infraestrutura - Grande Sã |
| **engenheiro planejamento** | ok | 21 | — | 9 | 1 | 0 | 1 | 0 | 0 | 2 | 1 | 3 (3/0) | 0.60 |  |  | Engenheiro Planejamento e Controle |
| **ajudante obras** | raro | 7 | — | 2 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 2 (0/2) | 0.29 |  |  | Ajudante de obras |
| **engenheiro obras** | ok | 22 | — | 16 | 0 | 0 | 1 | 1 | 0 | 0 | 0 | 2 (2/0) | 0.40 | Engenharia Civil |  | ENGENHEIRO OBRAS / Banco de Talentos SP |
| **engenheiro orcamentista** | raro | 5 | — | 2 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 2 (1/1) | 0.67 |  |  | Engenheiro(a) Orçamentista |

Termos atuais que trouxeram relevantes da Gupy no lote: construcao civil (19), engenheiro obras (9), engenheiro planejamento (4), engenheiro orcamento (1), engenheiro projetos (1) (de 17 consultados).

## Contabilidade
Chaves do banco: `contabilidade|estagio|BR`, `contabilidade|junior|BR`, `contabilidade|pleno|BR`, `contabilidade|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **analista contabil** | ok | 213 | 0 | 116 | 19 | 1 | 4 | 12 | 11 | 0 | 0 | 32 (32/0) | 0.59 |  |  | ANALISTA CONTÁBIL / CUSTOS E CMV |
| **contabilidade** | ok | 383 | 27 | 190 | 34 | 2 | 8 | 22 | 17 | 0 | 1 | 18 (17/1) | 0.86 |  | analista contabilidade, gerente contabilidade, professor contabilidade, supervisor contabilidade | Estagiário(a) Contabilidade |
| **contabil** | ok ≡ contabilidade | 383 | 27 | 190 | 34 | 2 | 8 | 22 | 17 | 0 | 1 | 9 (9/0) | 0.75 | Economia | especialista contabil, assistente contabil, assisntente contabil, consultor contabil +2 | Estagiário(a) Contábil - Alphaville I São Paulo |
| **contador** | raro | 11 | 0 | 3 | 1 | 0 | 1 | 1 | 0 | 0 | 0 | 7 (4/3) | 0.88 |  | contador especialista processos | Contador (interino) |
| **analista fiscal** | ok | 195 | 0 | 103 | 20 | 0 | 0 | 10 | 13 | 2 | 0 | 5 (0/5) | 1.00 | Finanças |  | Analista Fiscal Júnior |
| **contabilista** | ok ≡ contabilidade | 383 | 27 | 190 | 34 | 2 | 8 | 22 | 17 | 0 | 1 | 2 (1/1) | 1.00 |  |  | Contabilista - Maceió |

Termos atuais que trouxeram relevantes da Gupy no lote: contabilidade (74) (de 26 consultados).

## Cozinha
Chaves do banco: `cozinha|junior|BR`, `cozinha|pleno|BR`, `cozinha|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **auxiliar cozinha** | ok | 268 | — | 125 | 21 | 2 | 7 | 13 | 7 | 1 | 7 | 30 (17/13) | 0.48 | Lanchonete e Alimentação | auxiliar cozinha refeitorio | Auxiliar de Cozinha - Coco Bambu Florianópolis |
| **cozinheiro** | ok | 172 | — | 88 | 11 | 3 | 10 | 5 | 2 | 1 | 0 | 21 (15/6) | 1.00 | Lanchonete e Alimentação | cozinheiro equipe fixa, cozinheiro hospitalar, cozinheiro maritimo | Cozinheiro |
| **chefe cozinha** | raro | 8 | — | 3 | 0 | 1 | 0 | 1 | 0 | 0 | 0 | 13 (0/13) | 1.00 |  |  | Chefe de Cozinha - CB Santo André |
| **ajudante cozinha** | ok | 87 | — | 62 | 7 | 1 | 3 | 0 | 3 | 2 | 0 | 11 (11/0) | 0.52 |  |  | Ajudante de Cozinha / Itajaí/SC |
| **meio oficial cozinha** | ok | 27 | — | 22 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 6 (6/0) | 0.60 |  |  | Meio Oficial de Cozinha - Indianópolis - Zona Sul (589099) |
| **cozinha** | ok | 442 | — | 253 | 36 | 5 | 10 | 14 | 10 | 3 | 7 | 4 (4/0) | 0.50 |  | oficial cozinha, assistente cozinha, subchef cozinha, subchefe cozinha +1 | Jovem Aprendiz (Produção - Cozinha) |

Termos atuais que trouxeram relevantes da Gupy no lote: cozinha (51), cozinheiro (17) (de 28 consultados).

## Desenvolvimento de Software
Chaves do banco: `desenvolvimento de software|estagio|BR`, `desenvolvimento de software|junior|BR`, `desenvolvimento de software|pleno|BR`, `desenvolvimento de software|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **desenvolvedor** | ok | 388 | 1 | 148 | 16 | 5 | 1 | 17 | 3 | 5 | 1 | 21 (2/19) | 0.66 |  | analista desenvolvedor, desenvolvedor java, desenvolvedor python, desenvolvedor sistemas +8 | Desenvolvedor (a) |
| **engenheiro software** | ok | 46 | 0 | 26 | 0 | 1 | 0 | 1 | 0 | 0 | 0 | 7 (6/1) | 0.37 |  |  | Engenheiro(a) de Software Júnior (Python/Node.js/IA/automaçã |
| **desenvolvimento software** | raro | 18 | 7 | 6 | 3 | 1 | 0 | 1 | 2 | 0 | 0 | 6 (6/0) | 0.60 |  | coordenador desenvolvimento software, coordenadora desenvolvimento software, especialista desenvolvimento software, gerente desenvolvimento software | PDI SW - Estágio em Desenvolvimento de Software |
| **programador** | ok | 478 | 119 | 202 | 32 | 8 | 8 | 10 | 8 | 5 | 7 | 5 (0/5) | 1.00 |  | programador sistemas | Programador |

Termos atuais que trouxeram relevantes da Gupy no lote: desenvolvedor (12), desenvolvimento software (11), engenheiro software (6), programador (2), estagio desenvolvedor (1) (de 33 consultados).

## Design UX/UI
Chaves do banco: `design ux/ui|estagio|BR`, `design ux/ui|junior|BR`, `design ux/ui|pleno|BR`, `design ux/ui|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **designer** | ok | 198 | 12 | 73 | 7 | 3 | 2 | 7 | 1 | 0 | 1 | 7 (7/0) | 0.41 |  | designer ux ui, ux designer, product designer, designer commerce +5 | Designer |
| **product design** | raro | 18 | 1 | 5 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 2 (2/0) | 1.00 |  | head product design | Estágio em Product Design - Vaga afirmativa para pessoas neg |

Termos atuais que trouxeram relevantes da Gupy no lote: design ux ui (3), designer ux (2), designer visual (1), estagio ux (1) (de 26 consultados).

## Direito
Chaves do banco: `direito|estagio|BR`, `direito|junior|BR`, `direito|pleno|BR`, `direito|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **direito** | ok | 179 | 84 | 63 | 10 | 13 | 8 | 6 | 1 | 3 | 4 | 70 (70/0) | 0.76 |  | direito ambiental, direito societario, coordenacao curso direito, direito constitucional +9 | Estagiário - Direito/RH |
| **advogado** | ok | 319 | 5 | 194 | 19 | 15 | 6 | 1 | 2 | 0 | 1 | 26 (20/6) | 0.59 |  | advogado trabalhista, advogado civel, advogado contencioso civel, advogado associado +9 | Advogado(a) Júnior / Cível - Segmento hospitalar |

Termos atuais que trouxeram relevantes da Gupy no lote: direito (88), advogado civel (8), advogado tributario (5), advogado trabalhista (3) (de 27 consultados).

## Economia
Chaves do banco: `economia|estagio|BR`, `economia|junior|BR`, `economia|pleno|BR`, `economia|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **financeiro** | ok | 631 | 54 | 289 | 45 | 7 | 17 | 45 | 20 | 7 | 2 | 14 (14/0) | 0.88 | Finanças | administrativo financeiro, analista economico financeiro, analista financeiro, consultor financeiro +3 | Estágio Financeiro - Feira de Santana (BA) |
| **economia** | ok | 112 | 3 | 10 | 0 | 1 | 0 | 0 | 0 | 0 | 1 | 4 (4/0) | 1.00 |  | economia monetaria, especialista economia oem | Estágio de Economia |

Termos atuais que trouxeram relevantes da Gupy no lote: estagio financeiro (21), economia (10), estagio economista (1) (de 21 consultados).

## Educação Física
Chaves do banco: `educacao fisica|estagio|BR`, `educacao fisica|junior|BR`, `educacao fisica|pleno|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **educacao fisica** | ok | 100 | 34 | 24 | 3 | 2 | 2 | 14 | 2 | 1 | 0 | 41 (41/0) | 0.89 |  | professor educacao fisica, educacao fisica fundamental, instrutora educacao fisica, professores educacao fisica +2 | ESTAGIÁRIO DE EDUCAÇÃO FÍSICA - POSITIVO JUNIOR |
| **educador fisico** | ok ≡ educacao fisica | 100 | 34 | 24 | 3 | 2 | 2 | 14 | 2 | 1 | 0 | 3 (3/0) | 0.75 |  |  | 2298062 - EDUCADOR (A) FISICO |

Termos atuais que trouxeram relevantes da Gupy no lote: educacao fisica (75) (de 22 consultados).

## Eletricista
Chaves do banco: `eletricista|junior|BR`, `eletricista|pleno|BR`, `eletricista|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **eletricista** | ok | 409 | — | 135 | 41 | 4 | 23 | 11 | 14 | 26 | 1 | 67 (49/18) | 0.81 |  | eletricista manutencao, eletricista automotivo, eletricista autos, eletricista manutencao industrial +27 | Eletricista / Manutenção / DF Star |

Termos atuais que trouxeram relevantes da Gupy no lote: eletricista (97), eletricista manutencao (2) (de 20 consultados).

## Enfermagem
Chaves do banco: `enfermagem|estagio|BR`, `enfermagem|junior|BR`, `enfermagem|pleno|BR`, `enfermagem|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **enfermagem** | ok | 1900 | 49 | 829 | 165 | 38 | 94 | 79 | 20 | 62 | 39 | 37 (37/0) | 0.93 |  | coordenador enfermagem | Estagiário de Enfermagem - Educação Continuada - Evangélico  |
| **enfermeiro** | ok | 1064 | 0 | 448 | 53 | 33 | 70 | 30 | 8 | 45 | 26 | 20 (7/13) | 0.83 |  | enfermeiro ambulatorial, enfermeiro hospitalar, enfermeiro centro cirurgico, enfermeiro emergencia pediatrica +13 | Enfermeiro (a) / Centro Cirúrgico / Hospital Memorial Star |

Termos atuais que trouxeram relevantes da Gupy no lote: enfermagem (39), enfermeiro pediatrico (3) (de 39 consultados).

## Engenharia Aeroespacial
Chaves do banco: `engenharia aeroespacial|estagio|BR`, `engenharia aeroespacial|junior|BR`, `engenharia aeroespacial|pleno|BR`, `engenharia aeroespacial|senior|BR`

_Nenhum termo com suporte mínimo no lote (lacuna: CBO ou termos atuais)._

Termos atuais que trouxeram relevantes da Gupy no lote: nenhum (de 31 consultados).

## Engenharia Civil
Chaves do banco: `engenharia civil|estagio|BR`, `engenharia civil|junior|BR`, `engenharia civil|pleno|BR`, `engenharia civil|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **engenharia civil** | ok | 135 | 88 | 80 | 6 | 1 | 4 | 3 | 5 | 0 | 0 | 60 (54/6) | 0.69 | Construção Civil | assistente engenharia civil, engenharia civil obra | Estagiário(a) Arquitetura ou Engenharia Civil: Projetos e Re |
| **engenheiro civil** | ok | 38 | 0 | 20 | 4 | 0 | 1 | 2 | 4 | 0 | 1 | 5 (0/5) | 0.26 | Construção Civil |  | Engenheiro Civil |

Termos atuais que trouxeram relevantes da Gupy no lote: engenharia civil (57), estagio obras (1), engenheiro obras (1) (de 28 consultados).

## Engenharia de Produção
Chaves do banco: `engenharia de producao|estagio|BR`, `engenharia de producao|junior|BR`, `engenharia de producao|pleno|BR`, `engenharia de producao|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **engenheiro producao** | raro | 19 | 0 | 16 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 25 (0/25) | 0.61 |  | engenheiro producao restaurante | Engenheiro de produção |
| **engenharia producao** | raro | 18 | 11 | 10 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 8 (8/0) | 0.62 |  | coordenador engenharia producao | ESTAGIÁRIO ENGENHARIA DE PRODUÇÃO |

Termos atuais que trouxeram relevantes da Gupy no lote: engenharia producao (10) (de 26 consultados).

## Engenharia Elétrica
Chaves do banco: `engenharia eletrica|estagio|BR`, `engenharia eletrica|junior|BR`, `engenharia eletrica|pleno|BR`, `engenharia eletrica|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **engenharia eletrica** | ok | 22 | 9 | 8 | 1 | 1 | 3 | 0 | 1 | 0 | 0 | 12 (12/0) | 0.67 |  |  | Estagiário de Engenharia Elétrica ou Engenharia de Controle  |
| **engenheiro eletrico** | raro | 8 | 0 | 4 | 0 | 0 | 1 | 0 | 0 | 0 | 0 | 9 (0/9) | 0.35 |  |  | Engenheiro elétrico |
| **engenheiro eletricista** | raro | 19 | 0 | 8 | 0 | 0 | 0 | 0 | 0 | 3 | 0 | 3 (2/1) | 0.10 | Eletricista |  | Engenheiro eletricista |
| **eletrica** | ok | 207 | 11 | 61 | 15 | 4 | 10 | 6 | 4 | 0 | 3 | 2 (2/0) | 0.67 |  |  | Estagiário Engenharia (Elétrica, Mecânica ou Civil) |

Termos atuais que trouxeram relevantes da Gupy no lote: engenharia eletrica (15), engenheiro eletricista (2) (de 26 consultados).

## Engenharia Mecânica
Chaves do banco: `engenharia mecanica|estagio|BR`, `engenharia mecanica|junior|BR`, `engenharia mecanica|pleno|BR`, `engenharia mecanica|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **engenharia mecanica** | raro | 16 | 11 | 7 | 1 | 0 | 2 | 1 | 0 | 0 | 0 | 11 (11/0) | 0.92 |  |  | Estágio em Engenharia Mecânica |
| **mecanica** | ok | 915 | 20 | 294 | 124 | 12 | 52 | 56 | 28 | 26 | 13 | 3 (3/0) | 0.75 | Mecânico de Manutenção, Produção Industrial | manutencao mecanica | Estagiário Engenharia (Elétrica, Mecânica ou Civil) |

Termos atuais que trouxeram relevantes da Gupy no lote: engenharia mecanica (14), estagio mecanico (1) (de 30 consultados).

## Farmácia
Chaves do banco: `farmacia|estagio|BR`, `farmacia|junior|BR`, `farmacia|pleno|BR`, `farmacia|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **farmaceutico** | ok | 1319 | 2 | 347 | 84 | 34 | 47 | 84 | 28 | 26 | 9 | 83 (49/34) | 0.76 | Medicina | farmaceutico ferista | FARMACEUTICO (A) / DG - BAHIA |
| **farmacia** | ok | 1812 | 66 | 549 | 121 | 39 | 50 | 124 | 39 | 26 | 8 | 56 (56/0) | 1.00 |  | atendente farmacia, farmacia clinica, remunerado farmacia, farmacia alto custo +3 | Estágio em Farmácia / Rio de Janeiro |

Termos atuais que trouxeram relevantes da Gupy no lote: farmacia (81) (de 30 consultados).

## Finanças
Chaves do banco: `financas|estagio|BR`, `financas|junior|BR`, `financas|pleno|BR`, `financas|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **analista financeiro** | ok | 187 | 0 | 120 | 13 | 1 | 3 | 5 | 4 | 2 | 1 | 17 (4/13) | 0.77 | Economia |  | Analista Financeiro Jr (Contábil) / Ambev CSC Jaguariúna |
| **financas** | ok | 32 | 6 | 25 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 15 (15/0) | 0.94 |  | analista financas corporativas, analista financas estruturadas, analista financas | Estágio em Finanças (Contabilidade) - INGRAM MICRO |
| **financeiro** | ok | 631 | 54 | 289 | 45 | 7 | 17 | 45 | 20 | 7 | 2 | 8 (8/0) | 0.73 | Economia | assistente financeiro, analista credito financeiro, coordenador financeiro, analista planejamento financeiro | Estágio - Financeiro |
| **analista operacoes financeiras** | raro | 4 | 0 | 2 | 1 | 0 | 0 | 1 | 0 | 0 | 0 | 2 (1/1) | 0.67 |  |  | Analista de Operações Financeiras / Ambev BSC Jaguariúna |

Termos atuais que trouxeram relevantes da Gupy no lote: financas (23), analista financeiro (4), analista cobranca (2), financeiro (1), estagio financeiro (1), estagio fiscal (1) (de 30 consultados).

## Fisioterapia
Chaves do banco: `fisioterapia|estagio|BR`, `fisioterapia|junior|BR`, `fisioterapia|pleno|BR`, `fisioterapia|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **fisioterapeuta** | ok | 142 | 0 | 47 | 17 | 3 | 2 | 8 | 2 | 2 | 3 | 31 (10/21) | 0.54 |  | fisioterapeuta vendedor, fisioterapeuta clinico, fisioterapeuta esportivo | Fisioterapeuta - Fisioterapia HFR CTI |
| **fisioterapia** | ok | 34 | 3 | 7 | 3 | 1 | 3 | 3 | 0 | 0 | 0 | 16 (15/1) | 0.76 |  | curso fisioterapia, preceptor fisioterapia | ESTAGIÁRIO(A) DE FISIOTERAPIA |

Termos atuais que trouxeram relevantes da Gupy no lote: fisioterapia (19) (de 38 consultados).

## Fonoaudiologia
Chaves do banco: `fonoaudiologia|junior|BR`, `fonoaudiologia|pleno|BR`, `fonoaudiologia|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **fonoaudiologo** | ok | 92 | — | 44 | 6 | 0 | 9 | 4 | 1 | 0 | 0 | 65 (46/19) | 0.98 |  | fonoaudiologo administrativo, fonoaudiologo cer, fonoaudiologo disfagia, fonoaudiologo educacional +4 | Fonoaudiólogo I - Fonoaudiologia - Porto Alegre |
| **fonoaudiologia** | ok ≡ fonoaudiologo | 92 | — | 44 | 6 | 0 | 9 | 4 | 1 | 0 | 0 | 13 (13/0) | 0.76 |  | docente fonoaudiologia, docentes fonoaudiologia, fonoaudiologia hospitalar, mediador pedagogico fonoaudiologia +2 | PESSOA MEDIADORA PEDAGOGICA PRESENCIAL - FONOAUDIOLOGIA - PA |

Termos atuais que trouxeram relevantes da Gupy no lote: fonoaudiologia (69) (de 23 consultados).

## Frentista
Chaves do banco: `frentista||BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **frentista** | ok | 28 | — | 11 | 1 | 0 | 0 | 2 | 2 | 0 | 2 | 112 (19/93) | 0.97 |  | frentista vendedor pista, frentista operador caixa, frentista apoio, frentista caixa +6 | FRENTISTA |

Termos atuais que trouxeram relevantes da Gupy no lote: frentista (21) (de 11 consultados).

## Garçom e Bar
Chaves do banco: `garcom e bar||BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **garcom** | ok | 97 | — | 48 | 15 | 3 | 1 | 3 | 2 | 1 | 1 | 87 (75/12) | 0.98 |  | auxiliar garcom, garcom assistente, garcom barman, garcom petiskeira park +2 | Garçom (Itanhaém/SP) - Temporário |
| **garconete** | raro | 10 | — | 5 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 20 (0/20) | 0.95 |  |  | Garçonete |
| **auxiliar bar** | raro | 3 | — | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 2 (2/0) | 1.00 |  |  | Auxiliar de Bar - Coco Bambu Jundiaí |

Termos atuais que trouxeram relevantes da Gupy no lote: nenhum (de 10 consultados).

## Gestão de Projetos
Chaves do banco: `gestao de projetos|estagio|BR`, `gestao de projetos|junior|BR`, `gestao de projetos|pleno|BR`, `gestao de projetos|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **gestao projetos** | raro | 18 | 5 | 10 | 1 | 0 | 0 | 0 | 0 | 0 | 1 | 6 (6/0) | 0.86 |  | analista gestao projetos, engenheiro gestao projetos, especialista gestao projetos, estrategia gestao projetos +2 | Estagiário - Transformação Digital (Gestão de Projetos) / Ri |
| **gerente projetos** | ok | 50 | 0 | 32 | 6 | 0 | 0 | 2 | 0 | 0 | 0 | 6 (1/5) | 0.18 |  | gerente projetos automacao, gerente projetos especialista, gerente projetos gmo, gerente projetos salesforce +2 | GERENTE DE PROJETOS I |
| **analista projetos** | ok | 146 | 0 | 75 | 8 | 2 | 0 | 11 | 8 | 0 | 0 | 3 (1/2) | 0.27 | Construção Civil |  | ANALISTA DE PROJETOS JR |

Termos atuais que trouxeram relevantes da Gupy no lote: gestao projetos (10), projetista (4) (de 26 consultados).

## Lanchonete e Alimentação
Chaves do banco: `lanchonete e alimentacao||BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **atendente lanchonete** | raro | 11 | — | 8 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 41 (6/35) | 1.00 |  |  | ATENDENTE DE LANCHONETE |
| **cozinheiro** | ok | 172 | — | 88 | 11 | 3 | 10 | 5 | 2 | 1 | 0 | 36 (13/23) | 0.67 | Cozinha | auxiliar cozinheiro, cozinheiro lider, cozinheiro refeitorio, cozinheiro restaurante | Cozinheiro - Coco Bambu Tijuca |
| **atendente restaurante** | ok | 3614 | — | 1768 | 221 | 59 | 61 | 255 | 92 | 9 | 0 | 16 (0/16) | 1.00 |  |  | ATENDENTE DE RESTAURANTE COM OU SEM EXPERIÊNCIA / ZONA OESTE |
| **atendente** | ok | 7256 | — | 3286 | 403 | 116 | 118 | 482 | 160 | 42 | 12 | 7 (0/7) | 1.00 | Atendimento ao Cliente | atendente balcao, atendente lanchonete 12x36 | ATENDENTE - Recreio dos Bandeirantes |
| **padeiro** | ok | 93 | — | 62 | 2 | 1 | 2 | 2 | 3 | 2 | 0 | 5 (5/0) | 0.38 |  |  | Padeiro(a) - NITEROI(558201) |
| **lanchonetes** | raro | 15 | — | 12 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 5 (0/5) | 1.00 |  |  | Auxiliar de Bares e Lanchonetes |
| **auxiliar cozinha** | ok | 268 | — | 125 | 21 | 2 | 7 | 13 | 7 | 1 | 7 | 4 (0/4) | 1.00 | Cozinha |  | AUXILIAR DE COZINHA / RAG ITAQUAQUECETUBA |
| **gerente lanchonete** | so_fora | 0 | — | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 4 (0/4) | 1.00 |  |  | Gerente de lanchonete |
| **gerente restaurante** | raro | 6 | — | 2 | 0 | 0 | 0 | 0 | 1 | 3 | 0 | 2 (0/2) | 0.67 |  |  | GERENTE DE RESTAURANTE - SHOPPING INTERNACIONAL GUARULHOS |

Termos atuais que trouxeram relevantes da Gupy no lote: nenhum (de 11 consultados).

## Logística
Chaves do banco: `logistica|estagio|BR`, `logistica|junior|BR`, `logistica|pleno|BR`, `logistica|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **logistica** | ok | 1487 | 29 | 529 | 120 | 43 | 47 | 75 | 59 | 22 | 26 | 44 (44/0) | 0.65 |  | analista logistica, auxiliar logistica, supervisor logistica, coordenador logistica +13 | Estágio em ADMINISTRAÇÃO, COMÉRCIO EXTERIOR, LOGÍSTICA, RELA |
| **conferente armazem** | ok | 66 | 0 | 24 | 4 | 1 | 5 | 6 | 3 | 0 | 1 | 7 (7/0) | 0.33 |  |  | AMBEV I Conferente de Armazém - (Barueri/SP) |
| **coordenador operacoes logisticas** | ok | 32 | 0 | 7 | 3 | 0 | 3 | 1 | 1 | 1 | 0 | 4 (4/0) | 1.00 |  |  | Coordenador(a) de Operações Logísticas - Cuiabá/MT |

Termos atuais que trouxeram relevantes da Gupy no lote: logistica (55), analista logistica (2), estagio estoque (1), estagio transporte (1), estagio almoxarifado (1), logistica estoque (1), logistica transporte (1) (de 32 consultados).

## Manutenção Predial e Zeladoria
Chaves do banco: `manutencao predial e zeladoria|junior|BR`, `manutencao predial e zeladoria|pleno|BR`, `manutencao predial e zeladoria|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **oficial manutencao predial** | raro | 18 | — | 9 | 2 | 0 | 1 | 1 | 0 | 0 | 0 | 59 (7/52) | 0.91 |  |  | Oficial de Manutenção Predial - SÃO BERNARDO DO CAMPO |
| **tecnico manutencao predial** | raro | 15 | — | 8 | 4 | 0 | 2 | 0 | 0 | 0 | 0 | 25 (1/24) | 0.71 |  |  | Técnico de manutenção predial |
| **ajudante manutencao predial** | raro | 2 | — | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 13 (0/13) | 0.81 |  |  | Ajudante de Manutenção Predial |
| **tecnico manutencao** | ok | 430 | — | 137 | 52 | 7 | 15 | 35 | 12 | 10 | 5 | 9 (8/1) | 0.53 |  | tecnico manutencao tres | Técnica/Técnico de Manutenção II |
| **manutencao predial** | ok | 105 | — | 59 | 12 | 0 | 7 | 4 | 0 | 2 | 1 | 6 (6/0) | 0.32 |  | lider manutencao predial, eletricista manutencao predial, encarregado manutencao predial | Técnico de Manutenção / Manutenção Predial / Hospital São Be |
| **zelador** | ok | 33 | — | 6 | 1 | 1 | 0 | 4 | 0 | 0 | 0 | 3 (0/3) | 0.19 |  |  | Zelador |

Termos atuais que trouxeram relevantes da Gupy no lote: manutencao predial (16) (de 18 consultados).

## Marketing Digital
Chaves do banco: `marketing digital|estagio|BR`, `marketing digital|junior|BR`, `marketing digital|pleno|BR`, `marketing digital|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **analista marketing digital** | ok | 22 | 0 | 17 | 0 | 0 | 0 | 1 | 0 | 0 | 0 | 18 (17/1) | 0.95 |  |  | Analista de Marketing Digital Pleno |
| **analista marketing** | ok | 221 | 0 | 137 | 10 | 2 | 0 | 9 | 3 | 1 | 1 | 14 (5/9) | 0.64 |  |  | Analista de Marketing e Comunicação |
| **marketing** | ok | 549 | 57 | 284 | 30 | 9 | 5 | 26 | 15 | 1 | 2 | 6 (5/1) | 0.23 |  | especialista marketing, assistente marketing, assessor marketing, assistente growth marketing +15 | Programa de Estágio - Marketing |

Termos atuais que trouxeram relevantes da Gupy no lote: marketing digital (27), analista social media (1) (de 30 consultados).

## Mecânico de Manutenção
Chaves do banco: `mecanico de manutencao|junior|BR`, `mecanico de manutencao|pleno|BR`, `mecanico de manutencao|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **mecanico manutencao** | ok | 218 | — | 75 | 30 | 2 | 10 | 13 | 2 | 3 | 1 | 37 (36/1) | 0.79 |  | tecnico manutencao mecanica, mecanico manutencao empilhadeiras | Mecânico de Manutenção I |
| **mecanico** | ok | 915 | — | 294 | 124 | 12 | 52 | 56 | 28 | 26 | 13 | 8 (8/0) | 0.38 | Engenharia Mecânica, Produção Industrial | mecanico manutencao industrial, mecanico maquinas agricolas, auxiliar mecanico, mecanico industrial +26 | Mecânico |

Termos atuais que trouxeram relevantes da Gupy no lote: mecanico manutencao (72), mecanico industrial (3) (de 17 consultados).

## Medicina
Chaves do banco: `medicina|junior|BR`, `medicina|pleno|BR`, `medicina|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **medico** | ok | 821 | — | 374 | 42 | 9 | 27 | 13 | 8 | 23 | 15 | 34 (12/22) | 0.89 |  | medico clinico geral, medico cardiologista, medico plantonista, clinica medica +6 | 2287130 - MÉDICO DO TRABALHO |
| **medicina** | ok | 119 | — | 35 | 9 | 4 | 5 | 11 | 2 | 3 | 3 | 16 (16/0) | 0.84 |  | docente medicina, professor medicina, consultora academica medicina, coordenador curso medicina +4 | PROFESSOR - MEDICINA - LAURO DE FREITAS/BA |

Termos atuais que trouxeram relevantes da Gupy no lote: medicina (40), medico cardiologista (6) (de 22 consultados).

## Motorista
Chaves do banco: `motorista|junior|BR`, `motorista|pleno|BR`, `motorista|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **motorista** | ok | 983 | — | 328 | 114 | 22 | 31 | 62 | 33 | 28 | 14 | 48 (14/34) | 0.83 |  | motorista caminhao, motorista entregador, motorista carreteiro, ajudante motorista +28 | MOTORISTA |

Termos atuais que trouxeram relevantes da Gupy no lote: motorista (70), motorista carreteiro (2), motorista entregador (1) (de 24 consultados).

## Nutrição
Chaves do banco: `nutricao|estagio|BR`, `nutricao|junior|BR`, `nutricao|pleno|BR`, `nutricao|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **nutricionista** | ok | 99 | 0 | 43 | 6 | 2 | 7 | 5 | 2 | 3 | 0 | 36 (8/28) | 0.95 |  | nutricionista clinico, nutricionista producao, nutricionista gestor, nutricionista consultora +2 | Nutricionista – Unidade de Alimentação e Nutrição (UAN) |
| **nutricao** | ok | 185 | 15 | 62 | 15 | 3 | 18 | 5 | 3 | 5 | 1 | 20 (18/2) | 0.57 |  | docente nutricao, atendente nutricao, coordenador nutricao, nutricao producao +3 | Estagiário em Nutrição / Barra dos Coqueiros- SE |

Termos atuais que trouxeram relevantes da Gupy no lote: nutricao (34) (de 30 consultados).

## Pedagogia
Chaves do banco: `pedagogia|estagio|BR`, `pedagogia|junior|BR`, `pedagogia|pleno|BR`, `pedagogia|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **pedagogia** | ok | 457 | 97 | 142 | 39 | 14 | 14 | 55 | 10 | 5 | 4 | 51 (47/4) | 0.93 |  | curso pedagogia, escolar pedagogia | Estágio Pedagogia |
| **coordenador pedagogico** | ok | 94 | 0 | 23 | 7 | 9 | 0 | 4 | 4 | 3 | 2 | 17 (17/0) | 0.94 |  |  | Coordenador Pedagógico - Anos Finais - Colégio CBV (Jaqueira |
| **pedagogico** | ok ≡ pedagogia | 457 | 97 | 142 | 39 | 14 | 14 | 55 | 10 | 5 | 4 | 12 (12/0) | 0.92 |  | pedagogico inovacao, assistente coordenacao pedagogica, pedagogico monitor fisica, pedagogico monitor quimica +14 | ESTAGIARIO(A) pedagógico - Educação fundamental anos iniciai |
| **pedagogo** | ok ≡ pedagogia | 457 | 97 | 142 | 39 | 14 | 14 | 55 | 10 | 5 | 4 | 10 (0/10) | 0.34 |  |  | Pedagogo |

Termos atuais que trouxeram relevantes da Gupy no lote: pedagogia (114) (de 29 consultados).

## Portaria e Vigilância
Chaves do banco: `portaria e vigilancia||BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **vigilante** | ok | 44 | — | 16 | 7 | 0 | 1 | 7 | 0 | 0 | 2 | 20 (0/20) | 1.00 |  |  | Vigilante |
| **porteiro** | ok | 99 | — | 23 | 23 | 4 | 5 | 2 | 3 | 3 | 3 | 17 (17/0) | 0.94 |  | porteiro brigadista, porteiro ferista, porteiro obras, porteiro social | PORTEIRO - PORTO VELHO/RO |
| **vigia** | raro | 16 | — | 6 | 0 | 0 | 1 | 1 | 0 | 2 | 1 | 8 (1/7) | 0.80 |  |  | Vigia |
| **agente portaria** | raro | 11 | — | 0 | 0 | 0 | 5 | 0 | 0 | 0 | 1 | 4 (4/0) | 1.00 |  |  | Agente de Portaria / Campo Grande / Mato Grosso do Sul |

Termos atuais que trouxeram relevantes da Gupy no lote: nenhum (de 11 consultados).

## Produção Industrial
Chaves do banco: `producao industrial|junior|BR`, `producao industrial|pleno|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **operador producao** | ok | 295 | — | 96 | 45 | 7 | 12 | 10 | 18 | 3 | 3 | 11 (9/2) | 1.00 |  | operador producao acucar, operador producao etanol, operador tecnico producao | Operador de Produção II (Lavador de Máquinas) - JBS Couros |
| **auxiliar producao** | ok | 353 | — | 106 | 45 | 4 | 15 | 22 | 20 | 4 | 10 | 6 (5/1) | 1.00 |  | auxiliar producao industrial | Auxiliar de produção- Desossa traseiro noturno |
| **analista producao** | ok | 22 | — | 10 | 1 | 0 | 1 | 1 | 4 | 0 | 1 | 4 (4/0) | 0.80 |  |  | ANALISTA DE PRODUÇÃO |
| **gestor producao industrial** | raro | 2 | — | 1 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 3 (2/1) | 1.00 |  |  | Gestor de Produção Industrial - Fabricação de Açúcar |
| **aux producao industrial** | raro | 1 | — | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2 (1/1) | 1.00 |  |  | Aux Produção Industrial |
| **caldeireiro industrial** | raro | 4 | — | 3 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 2 (0/2) | 0.67 |  |  | Caldeireiro(a) Industrial Júnior |

Termos atuais que trouxeram relevantes da Gupy no lote: producao industrial (9), analista producao (4) (de 21 consultados).

## Professor de Artes
Chaves do banco: `professor de artes||BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **professor artes** | raro | 11 | — | 1 | 1 | 0 | 0 | 1 | 1 | 0 | 0 | 138 (8/130) | 0.96 |  |  | Vagas 2027 / Professor de Artes / Impulso Educação |
| **artes** | ok | 61 | — | 50 | 2 | 0 | 0 | 1 | 1 | 0 | 0 | 2 (2/0) | 1.00 |  |  | PROFESSOR I A - ARTES E AUDIOVISUAL - VIA CORPVS - ESTÁCIO A |

Termos atuais que trouxeram relevantes da Gupy no lote: professor artes (10) (de 10 consultados).

## Professor de Biologia
Chaves do banco: `professor de biologia||BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **professor biologia** | ok | 21 | — | 3 | 0 | 0 | 0 | 13 | 0 | 0 | 0 | 35 (0/35) | 0.97 |  |  | Professor de biologia |
| **professor ciencias biologicas** | raro | 3 | — | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 16 (0/16) | 1.00 |  |  | Professor de Ciências Biológicas |

Termos atuais que trouxeram relevantes da Gupy no lote: nenhum (de 10 consultados).

## Professor de Espanhol
Chaves do banco: `professor de espanhol||BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **professor espanhol** | raro | 18 | — | 4 | 0 | 0 | 0 | 13 | 0 | 0 | 0 | 12 (12/0) | 1.00 |  |  | Vagas 2027 / Professor de Espanhol / Impulso Educação |

Termos atuais que trouxeram relevantes da Gupy no lote: professor espanhol (18) (de 10 consultados).

## Professor de Filosofia
Chaves do banco: `professor de filosofia||BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **professor filosofia** | raro | 19 | — | 3 | 0 | 0 | 0 | 13 | 0 | 0 | 0 | 48 (0/48) | 1.00 |  |  | Professor de Filosofia |

Termos atuais que trouxeram relevantes da Gupy no lote: nenhum (de 10 consultados).

## Professor de Física
Chaves do banco: `professor de fisica||BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **professor fisica** | ok | 59 | — | 7 | 3 | 0 | 1 | 24 | 2 | 0 | 0 | 65 (20/45) | 0.76 |  | professor bilingue fisica, professor especialista fisica | Professor de Física / Colégio Sigma |

Termos atuais que trouxeram relevantes da Gupy no lote: professor fisica (22) (de 10 consultados).

## Professor de Geografia
Chaves do banco: `professor de geografia||BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **professor geografia** | ok | 23 | — | 6 | 0 | 0 | 0 | 13 | 0 | 0 | 0 | 62 (0/62) | 0.97 |  |  | Professor de Geografia |
| **geografia** | ok | 31 | — | 12 | 0 | 0 | 0 | 13 | 1 | 0 | 0 | 5 (1/4) | 1.00 |  | professor geografia fundamental, professor geografia serie | 03132/2026 - Professor de Educação Básica II - Anos Finais - |

Termos atuais que trouxeram relevantes da Gupy no lote: nenhum (de 10 consultados).

## Professor de História
Chaves do banco: `professor de historia||BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **professor historia** | ok | 22 | — | 7 | 1 | 0 | 0 | 9 | 0 | 0 | 0 | 121 (25/96) | 0.98 |  | professor historia fundamental, professor historia serie | [Banco de Talentos] PROFESSOR(A) DE HISTÓRIA / [Anglo Alante |

Termos atuais que trouxeram relevantes da Gupy no lote: professor historia (19) (de 10 consultados).

## Professor de Inglês
Chaves do banco: `professor de ingles||BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **professor ingles** | ok | 139 | — | 57 | 10 | 2 | 1 | 21 | 5 | 1 | 0 | 119 (61/58) | 0.98 |  | professor ingles ei | Professor de Inglês |
| **professor lingua inglesa** | raro | 13 | — | 0 | 0 | 0 | 0 | 8 | 0 | 0 | 0 | 13 (12/1) | 1.00 |  |  | Professor(a) Língua Inglesa |
| **ingles** | ok | 222 | — | 77 | 14 | 2 | 5 | 26 | 7 | 2 | 0 | 2 (1/1) | 1.00 |  | professor conversacao ingles, professor especialista ingles, professor ingles educacao, professor ingles efai +2 | BANCO RESERVA PROFESSOR SESI 2027 / Inglês - Linhares |

Termos atuais que trouxeram relevantes da Gupy no lote: professor ingles (85) (de 10 consultados).

## Professor de Matemática
Chaves do banco: `professor de matematica||BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **professor matematica** | ok | 38 | — | 10 | 2 | 0 | 0 | 16 | 2 | 0 | 0 | 77 (31/46) | 0.97 |  |  | Professor(a) de Matemática - Fundamental II |
| **matematica** | ok | 64 | — | 21 | 7 | 0 | 0 | 19 | 3 | 0 | 0 | 2 (2/0) | 1.00 |  | mestre matematica, professor auxiliar matematica, professor bilingue matematica, professor especialista matematica +2 | PROFESSOR I A - MATEMÁTICA / EXATAS - VIA CORPVS - ESTÁCIO A |

Termos atuais que trouxeram relevantes da Gupy no lote: professor matematica (37) (de 10 consultados).

## Professor de Português
Chaves do banco: `professor de portugues||BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **professor portugues** | raro | 15 | — | 6 | 1 | 0 | 0 | 1 | 0 | 0 | 0 | 15 (12/3) | 1.00 |  |  | Professor de Português 2027 - Fundamental II |
| **professor lingua portuguesa** | ok | 23 | — | 4 | 0 | 1 | 0 | 11 | 0 | 0 | 0 | 3 (0/3) | 1.00 |  |  | Professor de Língua Portuguesa (TEMPORÁRIO) - Belo Horizonte |
| **portugues** | ok | 36 | — | 13 | 2 | 0 | 0 | 4 | 1 | 0 | 0 | 2 (2/0) | 1.00 |  | professores portugues colegio | Professor(a) / Português, Literatura, Redação / Kobrasol-SC |

Termos atuais que trouxeram relevantes da Gupy no lote: professor portugues (15) (de 9 consultados).

## Professor de Química
Chaves do banco: `professor de quimica||BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **professor quimica** | ok | 27 | — | 7 | 0 | 0 | 0 | 16 | 0 | 0 | 0 | 90 (23/67) | 0.98 | Química |  | Professor de Química |
| **quimico** | ok | 96 | — | 33 | 7 | 0 | 2 | 21 | 1 | 0 | 1 | 2 (0/2) | 1.00 | Química | professor especialista quimica, ajudante quimico, pedagogico monitor quimica, professor bilingue quimica +1 | Químico |

Termos atuais que trouxeram relevantes da Gupy no lote: professor quimica (26) (de 10 consultados).

## Professor de Sociologia
Chaves do banco: `professor de sociologia||BR`

_Nenhum termo com suporte mínimo no lote (lacuna: CBO ou termos atuais)._

Termos atuais que trouxeram relevantes da Gupy no lote: nenhum (de 10 consultados).

## Psicologia
Chaves do banco: `psicologia|estagio|BR`, `psicologia|junior|BR`, `psicologia|pleno|BR`, `psicologia|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **psicologo** | ok | 152 | 26 | 48 | 19 | 4 | 9 | 6 | 1 | 7 | 3 | 49 (11/38) | 0.71 |  | psicologo educacional, psicologo escolar, psicologo aba, psicologo hospitalar +3 | PSICÓLOGO - UBS |
| **psicologia** | ok ≡ psicologo | 152 | 26 | 48 | 19 | 4 | 9 | 6 | 1 | 7 | 3 | 26 (25/1) | 0.67 |  | docente psicologia, professor psicologia, psicologia escolar, analista psicologia +4 | ESTAGIÁRIO DE PSICOLOGIA/ ADM /MKT PARA CAMPINA GRANDE |

Termos atuais que trouxeram relevantes da Gupy no lote: psicologia (62) (de 22 consultados).

## Qualidade
Chaves do banco: `qualidade|estagio|BR`, `qualidade|junior|BR`, `qualidade|pleno|BR`, `qualidade|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **analista qualidade** | ok | 174 | 0 | 89 | 20 | 2 | 2 | 15 | 9 | 0 | 2 | 14 (11/3) | 0.64 |  |  | Analista da Qualidade |
| **inspetor qualidade** | ok | 57 | 0 | 24 | 2 | 1 | 3 | 2 | 2 | 0 | 3 | 9 (9/0) | 0.90 |  |  | Inspetor(a) da Qualidade / Randon, unidade Caxias do Sul/ RS |
| **qualidade** | ok | 516 | 26 | 231 | 51 | 10 | 15 | 31 | 21 | 2 | 11 | 6 (6/0) | 0.40 |  | tecnico qualidade, auxiliar qualidade, analista engenharia qualidade, controle qualidade +35 | Estágio em Qualidade |

Termos atuais que trouxeram relevantes da Gupy no lote: qualidade (80), analista qualidade (1) (de 22 consultados).

## Química
Chaves do banco: `quimica|estagio|BR`, `quimica|junior|BR`, `quimica|pleno|BR`, `quimica|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **professor quimica** | ok | 27 | 0 | 7 | 0 | 0 | 0 | 16 | 0 | 0 | 0 | 20 (20/0) | 0.95 | Professor de Química |  | Professor(a) de Química / Guarulhos |
| **quimica** | ok | 96 | 15 | 33 | 7 | 0 | 2 | 21 | 1 | 0 | 1 | 13 (13/0) | 0.68 | Professor de Química | tecnico quimico, engenharia quimica, professor especialista quimica, analista quimico +11 | Estágio em química - Jandira |
| **tecnico controle qualidade** | raro | 10 | 1 | 7 | 1 | 1 | 0 | 0 | 0 | 0 | 0 | 2 (0/2) | 1.00 | Qualidade |  | Técnico(a) Controle Qualidade |

Termos atuais que trouxeram relevantes da Gupy no lote: quimica (63), quimico qualidade (1) (de 21 consultados).

## Recepção e Secretariado
Chaves do banco: `recepcao e secretariado|junior|BR`, `recepcao e secretariado|pleno|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **recepcionista** | ok | 502 | — | 201 | 42 | 12 | 23 | 29 | 26 | 10 | 16 | 79 (37/42) | 0.98 |  | recepcionista ambulatorial, recepcionista hospitalar, recepcionista bilingue, recepcionista folguista +16 | Recepcionista / Recepção / Expansão Tatuapé |
| **agente recepcao** | ok | 55 | — | 21 | 2 | 0 | 3 | 2 | 2 | 1 | 1 | 11 (11/0) | 1.00 |  |  | Agente de Recepção- Exclusiva para PCD |
| **assistente administrativo** | ok | 776 | 0 | 290 | 50 | 14 | 36 | 50 | 30 | 6 | 9 | 6 (2/4) | 0.25 | Administração |  | ASSISTENTE ADMINISTRATIVO |
| **recepcao** | ok | 169 | — | 85 | 12 | 1 | 6 | 3 | 4 | 1 | 1 | 3 (3/0) | 0.33 |  | chefe recepcao, assistente recepcao, recepcao clinica urgencia, recepcao radisson red | Assistente Administrativo - (Recepção) |
| **secretaria executiva** | raro | 10 | — | 4 | 2 | 0 | 0 | 1 | 1 | 0 | 0 | 2 (0/2) | 1.00 |  |  | Secretária Executiva |
| **secretario escolar** | raro | 6 | — | 0 | 1 | 0 | 0 | 1 | 0 | 1 | 0 | 2 (2/0) | 1.00 |  |  | Secretário Escolar / Elite São José dos Pinhais |

Termos atuais que trouxeram relevantes da Gupy no lote: recepcionista (53), assistente administrativo (4), secretario (3) (de 17 consultados).

## Recursos Humanos
Chaves do banco: `recursos humanos|estagio|BR`, `recursos humanos|junior|BR`, `recursos humanos|pleno|BR`, `recursos humanos|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **recursos humanos** | ok | 200 | 22 | 84 | 17 | 3 | 7 | 12 | 6 | 1 | 3 | 34 (31/3) | 0.87 |  | analista recursos humanos, assistente recursos humanos, coordenador recursos humanos, supervisor recursos humanos +2 | Estagiário(a) de Recursos Humanos / HOTEL LOCALIZADO EM SÃO  |
| **recrutamento** | ok | 94 | 6 | 42 | 4 | 1 | 0 | 7 | 0 | 1 | 1 | 3 (3/0) | 1.00 |  | analista recrutamento | Estágio Recrutamento e Seleção |
| **analista rh** | ok | 61 | 0 | 19 | 6 | 1 | 0 | 3 | 1 | 3 | 1 | 2 (2/0) | 0.67 |  |  | Analista de RH |
| **business partner recursos** | raro | 5 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2 (2/0) | 1.00 |  |  | Business Partner de Recursos Humanos |

Termos atuais que trouxeram relevantes da Gupy no lote: recursos humanos (89), estagio recrutamento (3), analista rh (2), analista recrutamento (1) (de 39 consultados).

## Segurança da Informação
Chaves do banco: `seguranca da informacao|junior|BR`, `seguranca da informacao|pleno|BR`, `seguranca da informacao|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **analista seguranca informacao** | ok | 54 | — | 30 | 0 | 0 | 0 | 3 | 0 | 0 | 0 | 30 (29/1) | 0.59 |  |  | ANALISTA DE SEGURANÇA DA INFORMAÇÃO |
| **especialista seguranca informacao** | raro | 16 | — | 11 | 1 | 0 | 0 | 1 | 0 | 0 | 0 | 14 (14/0) | 0.93 |  |  | Especialista de Segurança da Informação |
| **seguranca informacao** | ok | 96 | — | 50 | 2 | 0 | 0 | 5 | 0 | 0 | 0 | 3 (3/0) | 0.30 |  | consultor seguranca informacao, head seguranca informacao, administrador seguranca informacao, coordenador seguranca informacao +1 | Especialista Red Team - Segurança da Informação |
| **analista seguranca cibernetica** | raro | 2 | — | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2 (1/1) | 1.00 |  |  | Analista de Segurança Cibernética / Foco em EDR, SIEM e Resp |
| **seguranca aplicacoes** | raro | 3 | — | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 2 (2/0) | 1.00 |  |  | Engenheiro(a) de Qualidade e Segurança de Aplicações (QA / A |

Termos atuais que trouxeram relevantes da Gupy no lote: seguranca informacao (53), seguranca (6), analista seguranca (2) (de 19 consultados).

## Segurança do Trabalho
Chaves do banco: `seguranca do trabalho|estagio|BR`, `seguranca do trabalho|junior|BR`, `seguranca do trabalho|pleno|BR`, `seguranca do trabalho|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **tecnico seguranca** | ok | 434 | 9 | 130 | 43 | 11 | 14 | 25 | 12 | 17 | 6 | 64 (64/0) | 0.60 |  |  | Estágio Técnico em Segurança do Trabalho |
| **seguranca** | ok | 802 | 32 | 287 | 61 | 17 | 25 | 41 | 19 | 20 | 12 | 21 (21/0) | 0.78 | Segurança da Informação | engenheiro seguranca, inspetor seguranca, analista seguranca, assistente seguranca +8 | Estagiário Segurança do Trabalho - Eusébio/CE |

Termos atuais que trouxeram relevantes da Gupy no lote: seguranca (96), tecnico seguranca (2), engenheiro seguranca (1) (de 18 consultados).

## Serviços Gerais e Limpeza
Chaves do banco: `servicos gerais e limpeza||BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **auxiliar servicos gerais** | ok | 552 | — | 129 | 99 | 13 | 36 | 25 | 12 | 19 | 7 | 63 (63/0) | 0.94 |  |  | Auxiliar de Serviços Gerais / Limpeza e Roçagem/ Vargem Pequ |
| **auxiliar limpeza** | ok | 339 | — | 183 | 29 | 5 | 7 | 16 | 8 | 7 | 5 | 26 (25/1) | 1.00 |  |  | Auxiliar de Limpeza |
| **limpeza** | ok | 480 | — | 230 | 65 | 5 | 8 | 32 | 9 | 7 | 6 | 4 (4/0) | 0.80 |  | agente limpeza, auxiliar limpeza hospital, encarregado limpeza, servente limpeza | OPERADOR DE LOJA/LIMPEZA |
| **servicos gerais** | ok | 611 | — | 149 | 104 | 14 | 39 | 28 | 15 | 21 | 8 | 3 (3/0) | 0.75 |  | aux servicos gerais | Auxiliar de Limpeza - Serviços Gerais |
| **auxiliar servicos diversos** | ok | 606 | — | 138 | 108 | 13 | 41 | 27 | 12 | 21 | 9 | 2 (2/0) | 1.00 |  |  | Auxiliar de Serviços de Diversos - Exclusiva para Pessoas co |

Termos atuais que trouxeram relevantes da Gupy no lote: servicos gerais limpeza (22) (de 11 consultados).

## Soldagem e Metalurgia
Chaves do banco: `soldagem e metalurgia|junior|BR`, `soldagem e metalurgia|pleno|BR`, `soldagem e metalurgia|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **soldador** | ok | 85 | — | 27 | 12 | 1 | 0 | 3 | 1 | 4 | 1 | 181 (35/146) | 0.73 |  | montador soldador, soldador eletrico, soldador industrial, soldador mig mag +17 | Soldador I |
| **serralheiro** | raro | 14 | — | 6 | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 2 (0/2) | 0.29 |  |  | SERRALHEIRO |

Termos atuais que trouxeram relevantes da Gupy no lote: soldador (61), soldagem (3), soldador tig (2), soldador mig (1) (de 20 consultados).

## Suporte de TI
Chaves do banco: `suporte de ti|estagio|BR`, `suporte de ti|junior|BR`, `suporte de ti|pleno|BR`, `suporte de ti|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **analista suporte ti** | raro | 19 | 0 | 15 | 1 | 0 | 0 | 0 | 0 | 0 | 1 | 13 (13/0) | 1.00 |  |  | Analista de Suporte de TI Pl I - Diadema |
| **suporte** | ok | 495 | 14 | 205 | 48 | 6 | 12 | 27 | 6 | 4 | 4 | 4 (4/0) | 0.80 |  | suporte ti, assistente suporte ti, analista suporte, analista suporte compras +6 | Estagiário de Suporte e Infraestrutura de TI |

Termos atuais que trouxeram relevantes da Gupy no lote: suporte ti (32) (de 33 consultados).

## Técnico de Enfermagem
Chaves do banco: `tecnico de enfermagem|junior|BR`, `tecnico de enfermagem|pleno|BR`, `tecnico de enfermagem|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **tecnico enfermagem** | ok | 1529 | — | 593 | 133 | 33 | 83 | 66 | 17 | 59 | 37 | 58 (39/19) | 0.92 |  | tecnico enfermagem hospitalar, tecnico enfermagem uti, tecnico enfermagem uni, tecnico enfermagem emergencia +10 | [Imunizações] Técnico(a) de Enfermagem / Brasília - DF |

Termos atuais que trouxeram relevantes da Gupy no lote: tecnico enfermagem (67), tecnico enfermagem cirurgico (9), tecnico enfermagem pediatria (6), tecnico enfermagem emergencias (4) (de 26 consultados).

## Trabalho Agropecuário
Chaves do banco: `trabalho agropecuario|junior|BR`, `trabalho agropecuario|pleno|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **tecnico agropecuario** | raro | 2 | — | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 0 | 42 (2/40) | 0.89 |  |  | Técnico(a) Agropecuário |
| **trabalhador agropecuario** | so_fora | 0 | — | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 10 (0/10) | 0.62 |  |  | Trabalhador Agropecuário |
| **produtor agropecuario** | so_fora | 0 | — | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 6 (0/6) | 1.00 |  |  | Produtor Agropecuário |
| **tratorista agricola** | raro | 1 | — | 0 | 0 | 0 | 0 | 0 | 1 | 0 | 0 | 5 (0/5) | 1.00 |  |  | Tratorista Agrícola |
| **tratador animais** | so_fora | 0 | — | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 4 (0/4) | 0.80 |  |  | Tratador de Animais |
| **produtor agricola** | so_fora | 0 | — | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 3 (0/3) | 1.00 |  |  | Produtor Agrícola |
| **consultor tecnico vendas** | ok | 21 | — | 4 | 1 | 0 | 3 | 0 | 3 | 1 | 1 | 3 (3/0) | 1.00 |  |  | CONSULTOR TÉCNICO DE VENDAS AGRÍCOLAS (CTV) - PONTA PORÃ / M |
| **tecnico agricola** | ok | 30 | — | 1 | 1 | 0 | 1 | 1 | 1 | 0 | 0 | 3 (1/2) | 0.75 |  | monitor tecnico agricola, tecnico monitoramento agricola, tecnico operacao agricola | Técnico Agrícola |
| **auxiliar agricola** | raro | 13 | — | 7 | 2 | 0 | 1 | 1 | 1 | 0 | 0 | 2 (0/2) | 0.67 |  |  | Auxiliar agrícola |

Termos atuais que trouxeram relevantes da Gupy no lote: tecnico agricola (18), agropecuario (8), engenheiro agronomo (4) (de 18 consultados).

## Varejo
Chaves do banco: `varejo||BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **promotor vendas** | ok | 705 | — | 140 | 34 | 31 | 31 | 52 | 30 | 8 | 8 | 79 (79/0) | 0.94 | Vendas |  | Promotor(a) Vendas |
| **varejo** | ok | 197 | — | 60 | 19 | 2 | 6 | 16 | 5 | 3 | 2 | 61 (27/34) | 0.97 |  | consultor vendas varejo, vendedor varejo interno, gerente vendas varejo, vendedor varejo +17 | Consultora/Consultor de Vendas II (Varejo) |
| **operador caixa** | ok | 1467 | — | 677 | 49 | 24 | 33 | 71 | 39 | 15 | 21 | 26 (26/0) | 0.87 | Lanchonete e Alimentação |  | Operador(a) de Caixa X |
| **vendedor** | ok | 3651 | — | 1275 | 306 | 65 | 137 | 268 | 93 | 46 | 29 | 13 (13/0) | 0.93 | Lanchonete e Alimentação, Vendas | vendedor loja, vendedor externo, vendedor autos, vendedor life by +7 | Vendedor(a) - Park Shopping Barigui |
| **operador loja** | ok | 3037 | — | 1612 | 147 | 49 | 65 | 77 | 106 | 25 | 15 | 11 (11/0) | 1.00 | Lanchonete e Alimentação |  | Operador(a) de Loja /Caixa Flamboyant (585255) |
| **gerente substituto vendas** | raro | 1 | — | 1 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 3 (1/2) | 1.00 |  |  | GERENTE SUBSTITUTO DE VENDAS VAREJO |
| **caixa** | ok | 1830 | — | 797 | 60 | 30 | 40 | 93 | 44 | 15 | 30 | 2 (2/0) | 1.00 |  | operador loja caixa, assist vendas caixa, fiscal caixa, operador caixa aa +6 | Caixa / Extra Natal / Recife Plaza / DF |
| **formador tecnico frente** | raro | 3 | — | 1 | 0 | 2 | 0 | 0 | 0 | 0 | 0 | 2 (2/0) | 1.00 |  |  | Formador(a) Técnico de Frente de Caixa, Mercearia e Digital  |

Termos atuais que trouxeram relevantes da Gupy no lote: promotor vendas (83), varejo (55), vendedor (39), caixa loja (26), operador caixa (14) (de 11 consultados).

## Vendas
Chaves do banco: `vendas|junior|BR`, `vendas|pleno|BR`, `vendas|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **vendedor externo** | ok | 441 | — | 153 | 41 | 10 | 11 | 41 | 12 | 5 | 3 | 56 (56/0) | 0.93 | Varejo |  | Vendedor(a) Externo - Porta a Porta (João Pessoa/PB) |
| **promotor vendas** | ok | 705 | — | 140 | 34 | 31 | 31 | 52 | 30 | 8 | 8 | 26 (26/0) | 0.81 | Varejo |  | Promotor(a) de Vendas - Cajazeiras/PB |
| **representante vendas** | ok | 50 | — | 15 | 3 | 0 | 2 | 5 | 1 | 2 | 0 | 21 (21/0) | 0.95 |  |  | AMBEV I Vendedor(a) Externo (Moto) / Representante de Vendas |
| **consultor vendas** | ok | 1497 | — | 521 | 127 | 29 | 52 | 92 | 37 | 36 | 16 | 19 (18/1) | 0.68 |  |  | Consultor(a) de Vendas - Campina Grande |
| **vendedor** | ok | 3651 | — | 1275 | 306 | 65 | 137 | 268 | 93 | 46 | 29 | 8 (8/0) | 1.00 | Lanchonete e Alimentação, Varejo | vendedor loja, vendedor interno, vendedor autos, propagandista vendedor +8 | Vendedor/Vendedora (Medianeira/PR) |
| **vendas** | ok | 4405 | — | 1506 | 326 | 97 | 152 | 269 | 134 | 68 | 45 | 6 (6/0) | 0.67 |  | consultor vendas seminovos, supervisor vendas, assistente vendas, consultor vendas varejo +15 | Consultor (a) de Atendimento e Vendas |

Termos atuais que trouxeram relevantes da Gupy no lote: vendas (70), vendedor externo (34), vendedor (23), vendas consultor (4), vendedor atacado (1) (de 28 consultados).

## Veterinária
Chaves do banco: `veterinaria|estagio|BR`, `veterinaria|junior|BR`, `veterinaria|pleno|BR`, `veterinaria|senior|BR`

| termo | veredito | Gupy BR | estágio BR | SP | MG | PE | BA | PR | GO | PA | AM | lote (G/A) | prec. | outras áreas | cobre | exemplo |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **medico veterinario** | ok | 91 | 0 | 44 | 13 | 0 | 0 | 8 | 0 | 0 | 0 | 32 (10/22) | 0.94 |  |  | Médico Veterinário (Clínico geral) - Seres Novo Hamburgo |
| **veterinario** | ok | 130 | 4 | 65 | 16 | 0 | 1 | 9 | 2 | 0 | 0 | 16 (4/12) | 0.70 |  | medicina veterinaria, medico veterinario plantonista, preceptor medicina veterinaria, medico veterinario anestesista +10 | Nube - Estágio na área de Veterinária - OE 281781 |

Termos atuais que trouxeram relevantes da Gupy no lote: veterinaria (19) (de 24 consultados).

