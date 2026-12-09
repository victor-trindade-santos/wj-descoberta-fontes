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

Exemplo de `.env`:

```
TYPESAFE_API_KEY=...
OPENAI_API_KEY=...
```

## Uso

```bash
# 1) plano de plans.json (E2 NÃO medido; é o modo usado no relatório de exemplo)
python descoberta.py

# 2) E2 medido de verdade: o plano é gerado pela OpenAI a partir do perfil
python descoberta.py --planner openai
python descoberta.py --planner openai --planner-model gpt-4.1-mini

# só algumas execuções
python descoberta.py --planner openai --only "aeroespacial#run 1,enfermagem#run 1"

# gerar o relatório interativo (abre o HTML no navegador)
python gerar_relatorio.py
```

Opções de `descoberta.py`: `--planner {file,openai}`, `--planner-model`, `--only`, `--env-file`, `--out` (padrão `results.json`).
Opções de `gerar_relatorio.py`: `--in` (padrão `results.json`), `--out` (padrão `relatorio-descoberta.html`).

Com `--planner openai` o E2 entra no tempo total e no custo; se a chamada falhar, o script usa o plano de `plans.json`,
registra o erro no relatório e segue.

## Critério de sucesso do teste

≥ 3 fontes válidas e ≥ 10 vagas relevantes (fit ≥ 0,7) em ≤ 40 s, com custo < US$ 0,02 por busca.

## Cuidados

- O E3b usa o HTML do DuckDuckGo só como provedor de protótipo; ele pode devolver desafio anti-bot (o script não contorna e
  registra "BLOQUEADO"). Em produção usar uma API de busca (Brave, Tavily).
- Rede corporativa pode bloquear OpenAI/APIs; o script usa `truststore` para aceitar o certificado do sistema.
- Educado com os sites: User-Agent identificado, respeito ao robots.txt e no máximo 1 requisição por segundo por host.
- Teto de gasto do Jev: US$ 0,05 por execução do script.
- A pasta `exemplo/` traz o resultado e o relatório da medição anterior (E2 não medido, DuckDuckGo bloqueado).
  `results.json` e `relatorio-descoberta.html` gerados por você ficam fora do git (`.gitignore`).
