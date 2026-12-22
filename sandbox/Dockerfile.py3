FROM python:3.14-slim
RUN useradd --uid 65534 --non-unique --no-create-home sandbox
USER 65534:65534
WORKDIR /workspace
ENV PYTHONDONTWRITEBYTECODE=1
