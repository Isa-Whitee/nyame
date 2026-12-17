# Nyame in a container: the same app as the hosted demo, plus PostgreSQL storage when DATABASE_URL is set.
#   docker build -t nyame .
#   docker run -p 8501:8501 nyame
# or, with a database alongside it:  docker compose up
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# dependencies first, so code changes don't reinstall them
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY .streamlit ./.streamlit
COPY assets ./assets
COPY docs ./docs
COPY src ./src
COPY data ./data
COPY scripts ./scripts
COPY Nyame-Ollama.command ./

# run as an ordinary user, not root
RUN useradd --create-home --uid 10001 nyame && chown -R nyame /app
USER nyame

EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8501/_stcore/health', timeout=4)"

CMD ["streamlit", "run", "src/app.py", "--server.port=8501", "--server.address=0.0.0.0", "--server.headless=true"]
