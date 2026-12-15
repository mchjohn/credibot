# Testes da API do gateway. Rodar com: uv run pytest

# TestClient: um "cliente HTTP falso" que chama o app FastAPI direto na memória,
# sem subir servidor nem abrir porta. Usa o httpx por baixo.
from fastapi.testclient import TestClient

# O app que queremos testar.
from gateway.app.main import app

# Cria um cliente compartilhado por todos os testes deste arquivo.
client = TestClient(app)

# Payload válido reaproveitado nos testes. Cada teste faz uma cópia e altera
# só o que interessa, assim fica claro o que cada um está testando.
VALID_PAYLOAD = {
    "message_id": "wamid.0001",
    "from_number": "5511999990001",
    "text": "qual meu score?",
}


# pytest descobre automaticamente funções que começam com "test_".
def test_health_returns_ok():
    # Faz GET /health.
    response = client.get("/health")
    # assert: se a condição for falsa, o teste falha e mostra os valores.
    assert response.status_code == 200
    # .json() converte o corpo da resposta em dicionário Python.
    assert response.json() == {"status": "ok"}


def test_webhook_echoes_text():
    # json=... serializa o dicionário e envia como corpo com Content-Type: application/json.
    response = client.post("/webhook", json=VALID_PAYLOAD)
    assert response.status_code == 200
    assert response.json() == {"reply": "Você disse: qual meu score?"}


def test_webhook_strips_whitespace_from_text():
    # {**VALID_PAYLOAD, "text": ...} copia o dicionário e sobrescreve só "text".
    payload = {**VALID_PAYLOAD, "text": "   oi   "}
    response = client.post("/webhook", json=payload)
    assert response.status_code == 200
    # O validador do schema removeu os espaços das pontas.
    assert response.json() == {"reply": "Você disse: oi"}


def test_webhook_missing_text_returns_422():
    # Monta um payload sem a chave "text".
    payload = {k: v for k, v in VALID_PAYLOAD.items() if k != "text"}
    response = client.post("/webhook", json=payload)
    # 422 = o JSON chegou, mas não respeita o contrato.
    assert response.status_code == 422


def test_webhook_blank_text_returns_422():
    payload = {**VALID_PAYLOAD, "text": "   "}
    response = client.post("/webhook", json=payload)
    assert response.status_code == 422


def test_webhook_invalid_phone_returns_422():
    payload = {**VALID_PAYLOAD, "from_number": "abc"}
    response = client.post("/webhook", json=payload)
    assert response.status_code == 422


def test_webhook_extra_field_returns_422():
    # extra="forbid" no schema rejeita campos desconhecidos.
    payload = {**VALID_PAYLOAD, "unexpected": "x"}
    response = client.post("/webhook", json=payload)
    assert response.status_code == 422
