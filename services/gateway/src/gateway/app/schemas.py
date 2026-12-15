# Schemas = "contratos" de entrada e saída da API.
# O Pydantic valida o JSON recebido contra essas classes; se não bater, o FastAPI
# responde 422 (Unprocessable Entity) automaticamente, sem chegar no nosso código.

# BaseModel: classe base de todo schema Pydantic.
# ConfigDict: configurações do modelo (ex.: proibir campos extras).
# Field: metadados/regras de um campo (tamanho, regex, descrição, exemplo).
# field_validator: permite escrever uma validação customizada para um campo.
from pydantic import BaseModel, ConfigDict, Field, field_validator

# Herda de BaseModel, além de receber os campos declarados,
# a classe HealthResponse recebe toda a infraestrutura do pydantic,
# como validação de tipos, conversão de tipos, geração de documentação, etc.
class HealthResponse(BaseModel):
    """Resposta do GET /health: diz se o serviço está de pé."""

    # Campo único "status" (atributo), do tipo texto, com valor padrão "ok".
    status: str = "ok"


class WebhookRequest(BaseModel):
    """Corpo do POST /webhook: o que o "WhatsApp" envia quando chega mensagem."""

    # extra="forbid": se o JSON trouxer um campo que não está declarado aqui,
    # a requisição é rejeitada com 422. Ajuda a pegar erros de contrato cedo.
    model_config = ConfigDict(extra="forbid")

    # ID único da mensagem, gerado pelo remetente. Será usado na Fase 6 para
    # idempotência (não processar a mesma mensagem duas vezes).
    # "..." como default significa "campo obrigatório".
    message_id: str = Field(
        ...,
        min_length=1,  # não aceita string vazia
        max_length=128,  # limite para evitar payloads absurdos
        description="ID único da mensagem (usado para idempotência)",
        examples=["wamid.0001"],  # aparece como exemplo no Swagger (/docs)
    )

    # Telefone de quem enviou. pattern é uma expressão regular:
    #   ^      -> início do texto
    #   \+?    -> um "+" opcional (ex.: +55...)
    #   \d{10,15} -> de 10 a 15 dígitos
    #   $      -> fim do texto
    # O "r" antes das aspas cria uma raw string, para o "\" não ser tratado como escape.
    from_number: str = Field(
        ...,
        pattern=r"^\+?\d{10,15}$",
        description="Telefone do remetente, só dígitos, com '+' opcional",
        examples=["5511999990001"],
    )

    # Texto da mensagem. Entre 1 e 4000 caracteres.
    text: str = Field(
        ...,
        min_length=1,
        max_length=4000,
        description="Mensagem recebida",
        examples=["qual meu score?"],
    )

    # Validador customizado que roda para o campo "text".
    # mode="after" (o padrão) => roda depois das checagens do Field acima.
    @field_validator("text")
    # @classmethod: o validador recebe a classe (cls), não uma instância.
    @classmethod
    # Método que recebe a classe e o valor do campo, e retorna o valor "limpo" ou lança ValueError.
    def strip_and_validate_text(cls, value: str) -> str:
        # Remove espaços/quebras de linha do começo e do fim.
        cleaned = value.strip()
        # Se sobrou nada (ex.: "   "), a mensagem é inválida.
        if not cleaned:
            # ValueError dentro de um validador vira erro 422 na resposta.
            raise ValueError("O campo 'text' não pode conter apenas espaços.")
        # O valor retornado é o que fica salvo no modelo (já "limpo").
        return cleaned


class WebhookResponse(BaseModel):
    """Resposta do POST /webhook: o texto que o bot devolve ao usuário."""

    # Texto da resposta do bot.
    reply: str
