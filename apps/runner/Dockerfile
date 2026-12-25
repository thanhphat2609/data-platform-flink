# The runner. It needs the same Flink and the same Python packages as the workers, so it starts from their image.
ARG FLINK_IMAGE
FROM ${FLINK_IMAGE}
COPY *.py /opt/runner/
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
CMD ["python", "/opt/runner/server.py"]
