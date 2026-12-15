# Ponto de entrada da aplicação web do gateway.
# O uvicorn (servidor ASGI) importa o objeto "app" deste módulo e o serve via HTTP:
#   uv run uvicorn gateway.app.main:app --reload

# FastAPI: o framework web. Ele roteia requisições HTTP para funções Python,
# valida entradas com Pydantic e gera a documentação em /docs automaticamente.
from fastapi import FastAPI

# Importa os contratos (schemas) definidos em schemas.py.
from gateway.app.schemas import HealthResponse, WebhookRequest, WebhookResponse

# Cria a aplicação. title/description/version aparecem no Swagger (/docs).
app = FastAPI(
    title="CrediBot Gateway",
    description="Recebe os webhooks do 'WhatsApp' (simulado) e devolve a resposta do bot.",
    version="0.1.0",  # mesma versão do pyproject.toml
)


# Decorador que registra a função abaixo para responder a GET /health.
# Health check: usado por Docker/Compose/Kubernetes para saber se o serviço está vivo.
@app.get("/health", summary="Health check")
# O tipo de retorno (-> HealthResponse) diz ao FastAPI qual schema usar na resposta
# e na documentação.
def health_check() -> HealthResponse:
    # Devolve {"status": "ok"} com status HTTP 200 (padrão).
    return HealthResponse(status="ok")


# Registra a função para POST /webhook. É aqui que o "WhatsApp" avisa que chegou
# mensagem (ele chama a gente; não ficamos perguntando).
@app.post("/webhook", summary="Recebe mensagem do WhatsApp")
# O parâmetro "payload" tipado como WebhookRequest faz o FastAPI:
#   1. ler o corpo JSON da requisição;
#   2. validar com o Pydantic (se falhar => 422, e esta função nem é chamada);
#   3. entregar aqui um objeto WebhookRequest já validado.
def receive_webhook(payload: WebhookRequest) -> WebhookResponse:
    # Fase 1: só ecoa o texto. Na Fase 2 isto vira uma chamada HTTP ao orchestrator.
    return WebhookResponse(reply=f"Você disse: {payload.text}")
