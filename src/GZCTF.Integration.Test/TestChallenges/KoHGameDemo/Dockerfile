ARG BASE_IMAGE=ubuntu/python:3.12-24.04_stable
FROM ${BASE_IMAGE}

USER 0:0
WORKDIR /app
COPY app.py /app/app.py

ENV PYTHONUNBUFFERED=1
EXPOSE 8080

ENTRYPOINT ["python3", "/app/app.py"]
