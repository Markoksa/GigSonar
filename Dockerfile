FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
RUN pip install --no-cache-dir .
COPY alembic ./alembic
COPY alembic.ini ./
EXPOSE 8000
VOLUME ["/data"]
ENV GIGSONAR_DB_PATH=/data/gigsonar.db
CMD ["gigsonar"]
