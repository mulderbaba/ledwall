FROM python:3.12-slim
WORKDIR /app
COPY pyproject.toml README.md ./
COPY ledwall ./ledwall
RUN pip install --no-cache-dir .
VOLUME ["/config", "/cache"]
EXPOSE 8080
CMD ["python", "-m", "ledwall"]
