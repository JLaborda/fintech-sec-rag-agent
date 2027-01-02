FROM python:3.12-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    FASTEMBED_CACHE_PATH=/opt/fastembed \
    SEC_SIGNALS_EMBEDDINGS=local

COPY pyproject.toml README.md ./
COPY src ./src

RUN pip install --upgrade pip && pip install '.[local-embed]' \
    && python -c "from fastembed import TextEmbedding; TextEmbedding(model_name='BAAI/bge-small-en-v1.5', cache_dir='/opt/fastembed')" \
    && python -c "from fastembed import TextEmbedding; TextEmbedding(model_name='BAAI/bge-small-en-v1.5', cache_dir='/opt/fastembed', local_files_only=True)"

ENV HF_HUB_OFFLINE=1 \
    SEC_SIGNALS_EMBED_LOCAL_FILES_ONLY=1

# Fargate entry is overridden by Step Functions ContainerOverrides.
CMD ["python", "-m", "sec_signals.pipeline.fargate_index_emit_main", "--help"]
