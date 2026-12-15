# Dockerfile = receita para montar a IMAGEM do gateway.
# Build:  docker build -t credibot-gateway .        (rodar dentro de services/gateway)
# Run:    docker run --rm -p 8000:8000 credibot-gateway

# Imagem base: Python 3.13 em Debian "slim" (sem pacotes extras = imagem menor).
FROM python:3.13-slim

# Copia os binários do uv da imagem oficial dele, na mesma versão usada localmente.
# (multi-stage "emprestado": não precisamos instalar o uv via pip.)
COPY --from=ghcr.io/astral-sh/uv:0.13.1 /uv /uvx /bin/

# Pasta de trabalho dentro do contêiner; os comandos seguintes rodam a partir dela.
WORKDIR /app

# UV_COMPILE_BYTECODE: gera os .pyc na build -> o contêiner inicia mais rápido.
# UV_LINK_MODE=copy: copia arquivos em vez de criar links (evita aviso no Docker).
# PYTHONUNBUFFERED: logs saem na hora no `docker logs`, sem ficar em buffer.
ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PYTHONUNBUFFERED=1

# 1º passo: instala SÓ as dependências, copiando apenas os arquivos que as definem.
# Como o Docker faz cache por camada, enquanto pyproject.toml/uv.lock não mudarem
# esta camada é reaproveitada e a build fica muito mais rápida.
#   --locked: falha se o uv.lock estiver desatualizado em relação ao pyproject.toml.
#   --no-dev: não instala pytest e outras dependências de desenvolvimento.
#   --no-install-project: ainda não instala o nosso código (ele nem foi copiado).
COPY pyproject.toml uv.lock .python-version README.md ./
RUN uv sync --locked --no-dev --no-install-project

# 2º passo: copia o código-fonte e instala o próprio projeto.
COPY src ./src
RUN uv sync --locked --no-dev

# Coloca o Python do ambiente virtual (.venv) na frente do PATH,
# assim "uvicorn" e "python" usam as dependências instaladas acima.
ENV PATH="/app/.venv/bin:$PATH"

# Por segurança, não rodar como root: cria um usuário sem privilégios e troca para ele.
RUN useradd --create-home appuser
USER appuser

# Documenta que o app escuta na porta 8000 (não publica a porta; isso é o -p no run).
EXPOSE 8000

# Comando executado quando o contêiner inicia.
# --host 0.0.0.0 é obrigatório: com 127.0.0.1 o app só aceitaria conexões
# de dentro do próprio contêiner e o -p 8000:8000 não funcionaria.
CMD ["uvicorn", "gateway.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
