FROM python:3.14.10

WORKDIR /app/

RUN pip install --no-cache-dir uv

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen

COPY app/main.py app/organizer.py ./
COPY db/init.sql db/001_results.sql ./

CMD ["/app/.venv/bin/fastapi", "run", "main.py"]
