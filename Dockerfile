FROM python:3.11-slim
WORKDIR /opt/column
ENV PYTHONPATH=/opt/column/src PYTHONDONTWRITEBYTECODE=1
COPY src /opt/column/src
COPY samples /opt/column/samples
EXPOSE 22291
CMD ["python", "-m", "columngate", "--cabinet", "/data/inspection.json", "serve", "--host", "0.0.0.0", "--port", "22291"]
