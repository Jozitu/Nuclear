# Regras do Projeto — RFQ Normalizer MVP

## Arquitetura
- `/backend`: Python 3.12 + FastAPI + Pydantic v2 + SQLite (porta 8000).
- `/frontend`: Next.js + TypeScript + Tailwind (porta 3000).
- `/contracts`: Contratos vivos entre back-end e front-end.

## Responsabilidades e Worktrees
- Antigravity: `../rfq-backend` (branch `feat/backend`) — mexe só em `/backend` e `/contracts`.
- Claude: `../rfq-frontend` (branch `feat/frontend`) — mexe só em `/frontend`.
- Nenhum agente edita a pasta do outro.

## Regras de Sincronização (Obrigatório)
1. O LLM nunca faz contas matemáticas ou tributárias; todo cálculo de câmbio, unidade, frete e imposto fica em funções puras Python testadas com `pytest`.
2. Sempre que o back-end alterar rotas ou schemas Pydantic, execute `python backend/scripts/export_openapi.py` para atualizar `contracts/openapi.json` e rode `npm --prefix frontend run sync-api`.
3. Se o front-end precisar de um dado ainda inexistente na API, NÃO invente mock definitivo: registre o campo desejado em `contracts/pending.json` e avise.
4. Use o MCP `codegraph` para consultar assinaturas de rotas/modelos antes de abrir arquivos inteiros.
5. No front-end, valide fluxos reais contra `http://localhost:8000` usando o `chrome-devtools` MCP antes de dar a tarefa por concluída.
