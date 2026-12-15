# Este arquivo transforma a pasta "gateway" em um pacote Python.
# A função main() é o comando "gateway" declarado em [project.scripts] do pyproject.toml,
# então `uv run gateway` sobe o servidor sem precisar lembrar os argumentos do uvicorn.

# os: acesso às variáveis de ambiente (config vem do ambiente, não do código).
import os


def main() -> None:
    # Import dentro da função: só carrega o uvicorn quando o comando é executado.
    import uvicorn

    # Sobe o servidor ASGI apontando para o objeto "app" em gateway/app/main.py.
    uvicorn.run(
        "gateway.app.main:app",
        # 0.0.0.0 = escutar em todas as interfaces de rede. Necessário dentro do
        # contêiner: com 127.0.0.1 só o próprio contêiner conseguiria acessar.
        host=os.getenv("HOST", "0.0.0.0"),
        # Porta lida da env var PORT (padrão 8000). int() porque env vars são texto.
        port=int(os.getenv("PORT", "8000")),
    )
