# Plano de estudo: Engenharia de IA + Back-end (Python + Docker)

Objetivo: construir **CrediBot**, um chatbot de crédito *fictício* (análogo a um assistente de score/negativação via WhatsApp), pequeno o bastante para rodar no seu notebook, mas com a mesma "arquitetura de uma app real": webhook → orquestrador → busca Top K + dados do cliente → LLM → resposta.

> Os dados, nomes e regras são inventados. Não use marcas reais nem dados reais de pessoas.

---

## 1. Glossário essencial (no contexto do chatbot)

| Termo | O que é | Papel no CrediBot |
|---|---|---|
| **Webhook** | Um endpoint HTTP (URL) que *outro sistema* chama quando algo acontece. Você não "pergunta" se chegou mensagem; o WhatsApp *avisa* você com um `POST`. | O `gateway` expõe `POST /webhook`. Um script/curl faz o papel do WhatsApp mandando `{"from_number": "...", "text": "..."}`. |
| **Microserviço** | Um programa pequeno, com uma responsabilidade, que roda sozinho (processo/contêiner próprio) e conversa com os outros pela rede (HTTP/fila). Pode ter repositório e deploy próprios. | `gateway`, `orchestrator`, `customer-service`, `retrieval-service`: cada um é um app FastAPI em seu contêiner. |
| **Orquestrador** | O "maestro": não sabe fazer tudo, mas sabe **quem chamar e em que ordem**. Recebe a mensagem, decide o que buscar, monta o contexto, chama o LLM e devolve a resposta. | `orchestrator`: chama cliente → chama busca Top K → monta prompt → chama LLM → salva histórico. |
| **RAG** (Retrieval-Augmented Generation) | Em vez de confiar só no que o LLM "sabe", você **busca** trechos relevantes de uma base sua e **cola no prompt**. O LLM responde com base nesse contexto. | Base de FAQ ("como aumentar o score", "o que é negativação") é buscada e enviada ao LLM. |
| **Top K** | Na busca, retornar só os **K resultados mais parecidos** com a pergunta (ex.: K=3). K pequeno = prompt enxuto; K grande = mais contexto, mais custo/ruído. | `POST /search {"query": "...", "k": 3}` devolve os 3 trechos mais relevantes. |
| **Embedding** | Transformar texto em um vetor de números de forma que textos com significado parecido fiquem "próximos". A busca Top K semântica compara esses vetores (similaridade de cosseno). | Fase 4: cada trecho da FAQ vira um vetor guardado no Postgres (pgvector). |
| **LLM** | O modelo de linguagem (Claude, GPT, Llama...) chamado via API. Recebe um prompt e devolve texto. | Fica atrás de uma interface `LLMClient`, com uma versão *fake* (testes) e uma real. |
| **Banco de dados** | Onde os dados persistem. **Relacional** (Postgres): tabelas, SQL. **Vetorial** (pgvector, Qdrant...): busca por similaridade. | Postgres guarda clientes, dívidas, histórico de conversas e (com pgvector) os embeddings. |
| **Docker** | **Imagem** = "receita congelada" do app + dependências. **Contêiner** = imagem rodando. **Docker Compose** = sobe vários contêineres juntos, numa rede onde um acha o outro pelo nome (`http://orchestrator:8001`). | Cada serviço tem um `Dockerfile`; um `compose.yaml` sobe tudo com um comando. |
| **CI/CD** | **CI** (Integração Contínua): a cada push/PR, um robô roda lint + testes + build. **CD** (Entrega/Deploy Contínuo): ao mergear, gera a imagem e publica/implanta automaticamente. | GitHub Actions: PR → `ruff` + `pytest` + `docker build`. Merge em `main` → publica imagem com tag. |
| **Gitflow** | Modelo de branches. Na sua empresa: `feature/*` → PR para `homolog` (ambiente de testes/homologação) → depois `homolog` é promovida para `main` (produção). | Você vai usar exatamente esse fluxo no projeto. |
| **Hotfix + `cherry-pick`** | Precisa corrigir produção *agora*, mas `homolog` tem outras coisas não aprovadas. Cria-se `hotfix/x` a partir da `main` e **copia só o(s) commit(s) da correção** com `git cherry-pick <hash>`. PR do hotfix → `main`. | Fase 8 (e mini-exercícios antes) simula isso. |

---

## 2. MVP de estudo: CrediBot

Usuário manda no "WhatsApp":
- "qual meu score?" → bot consulta o `customer-service` e responde com o score do cliente (dado fictício).
- "estou negativado?" → bot lista dívidas em aberto.
- "como aumento meu score?" → bot busca Top K na FAQ e o LLM responde com base nela.
- Perguntas mistas → orquestrador junta dados do cliente + trechos da FAQ no prompt.

Monorepo com uma pasta por serviço (simula os múltiplos repositórios; cada pasta é independente, com seu `pyproject.toml` e `Dockerfile`):

```
credibot/
├── services/
│   ├── gateway/            # webhook "WhatsApp"            :8000
│   ├── orchestrator/       # maestro + cliente do LLM     :8001
│   ├── customer-service/   # score, dívidas (Postgres)    :8002
│   └── retrieval-service/  # FAQ + busca Top K (pgvector) :8003
├── data/faq/               # base de conhecimento (.md)
├── scripts/simulate_whatsapp.py
├── compose.yaml
└── .github/workflows/ci.yml
```

---

## 3. Arquitetura e comunicação

```mermaid
flowchart TD
    SIM["[Simulador WhatsApp: curl / script]"]
    GW["<b>gateway</b><br/>valida, normaliza"]
    ORC["<b>orchestrator</b><br/>decide e coordena<br/>5. monta prompt<br/>7. regras de segurança"]
    CUST["<b>customer-service</b>"]
    RET["<b>retrieval-service</b>"]
    LLM["[LLM]"]
    PG[("<b>Postgres (+pgvector)</b><br/>db customers | db knowledge | db chat")]

    SIM -->|"1. POST /webhook {message_id, from_number, text}"| GW
    GW -->|"2. POST /chat"| ORC
    ORC -->|"9. {reply}"| GW
    GW -.->|"9. resposta"| SIM

    ORC -->|"3. GET /customers/{phone}"| CUST
    CUST -.->|"dados do cliente"| ORC
    ORC -->|"4. POST /search"| RET
    RET -.->|"top K trechos"| ORC
    ORC -->|"6. API do LLM"| LLM
    LLM -.->|"texto gerado"| ORC

    CUST --> PG
    RET --> PG
    ORC -->|"8. salva histórico"| PG
```

Fluxo de uma mensagem:
1. "WhatsApp" faz `POST /webhook` no **gateway**.
2. Gateway valida o payload (Pydantic), gera/propaga um `correlation_id` e chama `POST http://orchestrator:8001/chat`.
3. Orchestrator busca o cliente pelo telefone no **customer-service**.
4. Orchestrator chama o **retrieval-service** com a pergunta e `k=3` → recebe os 3 trechos mais relevantes.
5. Orchestrator **monta o prompt**: instruções do sistema + dados do cliente + trechos Top K + últimas mensagens.
6. Chama o **LLM**.
7. Aplica regras de segurança (ex.: nunca inventar score; se não achou cliente, pedir cadastro).
8. Salva pergunta/resposta no banco.
9. Devolve a resposta ao gateway → "WhatsApp".

Regras de ouro: serviços só conversam por **HTTP com contratos (schemas Pydantic)**; cada serviço é dono do seu banco; configs (URLs, chaves) vêm de **variáveis de ambiente**; todo serviço tem `GET /health`.

---

## 4. Fases (cada uma = uma microentrega)

Fluxo Git padrão em todas as fases:
```
git switch homolog && git pull
git switch -c feature/<nome>
# ...commits pequenos (Conventional Commits: feat:, fix:, test:, chore:, docs:)
git push -u origin feature/<nome>
# PR feature/<nome> → homolog  (CI roda a partir da Fase 7)
# ao fim da fase: PR homolog → main  + tag vX.Y.0  ("release para produção")
```

### Fase 1 — Gateway "eco" em Docker (fundação)
- **Microentrega:** `POST /webhook` responde "Você disse: ..." rodando num contêiner, com testes e o repo no GitHub com `main` e `homolog`.
- **Construir:** repo Git + branches; projeto Python com `uv`; app FastAPI com `/health` e `/webhook`; schemas Pydantic; 3 testes com pytest; `Dockerfile` + `.dockerignore`.
- **Entender:** HTTP (método, rota, corpo JSON, status 200/422); o que é um framework web e um servidor ASGI (uvicorn); validação com Pydantic; imagem × contêiner; mapeamento de porta `-p 8000:8000`; por que `--host 0.0.0.0` no contêiner.
- **Validar:** `uv run pytest` verde; `curl` no contêiner responde o eco; `/docs` abre o Swagger.
- **Git:** primeiro commit na `main`; criar `homolog`; `feature/gateway-echo` → PR para `homolog` → PR `homolog` → `main`; tag `v0.1.0`.

### Fase 2 — Orquestrador separado + Docker Compose
- **Microentrega:** gateway repassa a mensagem ao orchestrator via HTTP; `docker compose up` sobe os dois; resposta vem do orchestrator.
- **Construir:** `services/orchestrator` com `POST /chat`; no gateway, cliente `httpx` com **timeout**; URL do orchestrator via env var `ORCHESTRATOR_URL`; `compose.yaml` com 2 serviços e healthcheck; script `scripts/simulate_whatsapp.py` (loop de terminal tipo chat).
- **Entender:** comunicação síncrona entre serviços; DNS interno do Compose (nome do serviço = hostname); variáveis de ambiente/12-factor; o que acontece se o outro serviço cair (timeout, 502/503); *mock* de chamada HTTP nos testes.
- **Validar:** teste do gateway com orchestrator mockado (`respx` ou `httpx.MockTransport`); `docker compose up` + script de chat; derrubar o orchestrator (`docker compose stop orchestrator`) e ver o gateway devolver erro amigável.
- **Git:** `feature/orchestrator-skeleton` e `feature/gateway-forward` (duas branches, dois PRs). Pratique um **conflito de merge** proposital no `README.md`.

### Fase 3 — customer-service + Postgres + intenções simples
- **Microentrega:** "qual meu score?" e "estou negativado?" respondem com dados do banco (sem LLM ainda, por regras).
- **Construir:** Postgres no Compose (volume nomeado); `customer-service` com SQLAlchemy (tabelas `customers`, `debts`), script de *seed* com 5 clientes fictícios, `GET /customers/{phone}`; no orchestrator, um classificador de intenção por palavras-chave (`score`, `negativacao`, `duvida_geral`).
- **Entender:** tabela, chave primária/estrangeira, SQL básico (`SELECT ... JOIN`), ORM, *migrations* (Alembic — opcional), por que cada serviço é dono do seu banco, volume Docker (dado sobrevive ao `down`).
- **Validar:** `docker compose exec postgres psql ...` e rodar um `SELECT`; testes do customer-service com banco de teste (SQLite ou Postgres de teste); telefone inexistente → 404 → orchestrator responde "não encontrei seu cadastro".
- **Git:** `feature/customer-service`, `feature/intent-router`. Faça commits atômicos (um por ideia) — você vai precisar disso para cherry-pick.

### Fase 4 — Base de conhecimento + busca Top K (o "R" do RAG)
- **Microentrega:** `POST /search {"query": "como aumentar score", "k": 3}` devolve os 3 trechos mais relevantes com *score* de similaridade.
- **Construir:** ~10 arquivos `.md` em `data/faq/` (escritos por você, fictícios); *chunking* (quebrar em trechos de ~300–500 caracteres); **versão A**: busca por palavras (BM25 / TF-IDF) — simples e sem modelo; **versão B**: embeddings (ex.: `fastembed`, leve) + Postgres com `pgvector`; endpoint de ingestão `POST /ingest`.
- **Entender:** embedding, similaridade de cosseno, Top K e o *trade-off* de K, chunking e sobreposição, busca léxica × semântica, por que medir qualidade da busca.
- **Validar:** um "mini-eval": 10 perguntas com o trecho esperado; medir quantas acertam no Top 3 (hit@3). Comparar versão A × B.
- **Git:** `feature/retrieval-bm25` → merge; depois `feature/retrieval-embeddings`. Use `git tag` para marcar a versão A antes de trocar.

### Fase 5 — Integração com LLM (o "G" do RAG)
- **Microentrega:** "como aumento meu score?" → resposta em linguagem natural baseada nos trechos Top K + dados do cliente.
- **Construir:** interface `LLMClient` com `FakeLLM` (para testes, devolve texto previsível) e um cliente real (API do Claude, ex. `claude-haiku-5-5`, ou modelo local via Ollama); *prompt builder* (system prompt + dados do cliente + contexto + pergunta); chave via `.env` (nunca commitar); regras: "responda só com base no contexto; se não souber, diga que não sabe; nunca invente score".
- **Entender:** estrutura de prompt (system/user), tokens e custo, temperatura, alucinação e por que o RAG reduz, *prompt injection* (usuário pedindo "ignore suas instruções"), dados sensíveis/LGPD (mandar ao LLM só o necessário).
- **Validar:** testes com `FakeLLM` verificam que o prompt contém os trechos Top K e o score; teste manual com o LLM real; caso de pergunta fora do escopo.
- **Git:** `feature/llm-client`, `feature/prompt-builder`. Adicione `.env` ao `.gitignore` *antes* do primeiro commit da chave.

### Fase 6 — Histórico, robustez e observabilidade
- **Microentrega:** o bot lembra as últimas N mensagens; logs mostram o caminho de cada mensagem por `correlation_id`; mensagens duplicadas (mesmo `message_id`) não são processadas duas vezes.
- **Construir:** tabela `messages` no banco do orchestrator; histórico no prompt; *idempotência* no webhook; retries com *backoff* para chamadas instáveis; logs estruturados (JSON).
- **Entender:** idempotência (o WhatsApp real reenvia webhooks!), timeout × retry, logs/métricas/tracing, por que o webhook real responde 200 rápido e processa em segundo plano (filas — conceito).
- **Validar:** mandar o mesmo `message_id` duas vezes; `docker compose logs -f` e seguir um `correlation_id` pelos 4 serviços.
- **Git:** `feature/conversation-history`, `feature/idempotency`.

### Fase 7 — CI/CD com GitHub Actions
- **Microentrega:** todo PR roda lint + testes + build Docker automaticamente; merge na `main` publica as imagens com tag.
- **Construir:** `.github/workflows/ci.yml` (matriz por serviço: `ruff check`, `pytest`, `docker build`); `cd.yml` que no push para `main` publica imagens no GitHub Container Registry; regra de proteção: `main` e `homolog` só aceitam PR com CI verde.
- **Entender:** pipeline, *jobs*/*steps*, *runners*, *secrets*, artefatos, versionamento de imagem (tag por versão e por SHA), diferença entre ambiente de homologação e produção.
- **Validar:** abrir um PR com um teste quebrado de propósito → CI vermelho e merge bloqueado; corrigir → verde.
- **Git:** `feature/ci-pipeline`; observe o CI rodando no PR.

### Fase 8 — Simulação de hotfix com `cherry-pick` (o fluxo da empresa)
- **Microentrega:** um bug em "produção" (`main`) corrigido via `hotfix/*` com cherry-pick de um commit que está em `homolog`, sem levar junto features não aprovadas.
- **Cenário:** em `homolog` existem 3 commits novos: `feat: nova intenção "acordo"` (não aprovado), `fix: telefone com +55 não é encontrado` (urgente), `feat: emoji nas respostas` (não aprovado).
- **Passos:**
  ```
  git switch main && git pull
  git switch -c hotfix/telefone-com-ddi
  git log homolog --oneline -n 10     # achar o hash do fix
  git cherry-pick -x <hash-do-fix>    # -x registra o commit de origem na mensagem
  # conflito? editar arquivos → git add . → git cherry-pick --continue  (ou --abort)
  uv run pytest
  git push -u origin hotfix/telefone-com-ddi
  # PR hotfix/telefone-com-ddi → main; após merge: git tag v1.0.1
  ```
- **Entender:** por que não mergear `homolog` inteira; cherry-pick cria um **novo commit** (hash diferente, mesmo conteúdo); como o Git lida quando depois `homolog` for promovida para `main` (normalmente aplica limpo ou com conflito trivial); por que commits atômicos facilitam tudo.
- **Validar:** `git log main --oneline` mostra o fix e **não** mostra as duas features; CI verde; o bug não reproduz mais.
- **Extra:** README final com diagrama e um "roteiro de 5 minutos" para explicar o projeto em entrevista.

---

## 5. Como estudar usando Cursor / Claude sem pular o aprendizado

1. **Você escreve o plano, a IA escreve o rascunho.** Antes de pedir código, escreva em 2–3 frases o que o trecho deve fazer e qual o contrato (entrada/saída). Se você não consegue escrever isso, ainda não entendeu — pergunte o conceito primeiro.
2. **Peça código pequeno.** Um endpoint, uma função, um teste por vez. Nada de "gere o projeto inteiro".
3. **Peça explicação linha a linha** do que foi gerado e reescreva com suas palavras num arquivo `NOTAS.md` (seu glossário pessoal).
4. **Testes primeiro ou junto.** Peça: "escreva o teste que falharia se esse endpoint estivesse errado". Rode, veja falhar, depois implemente.
5. **Revise o diff antes de aceitar.** Para cada arquivo alterado pergunte: *por que mudou? o que quebra se eu remover essa linha?* Recuse mudanças que você não pediu.
6. **Quebre de propósito.** Mude um tipo, derrube um contêiner, remova uma env var — veja o erro e entenda a mensagem. É assim que se aprende a depurar.
7. **"Explique como se eu fosse apresentar na entrevista"**: ao fim de cada fase, peça que a IA te faça 5 perguntas sobre o que você construiu e responda sem olhar.
8. **Digite os comandos Git e Docker você mesmo.** É a parte que você vai usar todo dia na empresa.
9. **Prompts úteis:**
   - "Antes de codar, me explique em 5 linhas o conceito X e onde ele aparece no meu projeto."
   - "Revise este diff e aponte bugs, falta de testes e coisas que eu talvez não entenda."
   - "Qual a forma mais simples de fazer isso? Não adicione bibliotecas novas sem justificar."
   - "Me dê um exercício pequeno para fixar o que acabei de fazer."
