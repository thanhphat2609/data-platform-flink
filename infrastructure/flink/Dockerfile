# One image for every Flink process: JobManager, TaskManager and SQL Gateway.
# Every machine must run the same version, so build it once and use it everywhere.
FROM flink:2.2.2-scala_2.12-java17

# Google's copy of Maven Central. The checksum fixes the content, whichever mirror is used.
ARG MAVEN_MIRROR=https://maven-central.storage-download.googleapis.com/maven2
ARG KAFKA_CONNECTOR=flink-sql-connector-kafka/5.1.0-2.2/flink-sql-connector-kafka-5.1.0-2.2.jar

ADD --chown=flink:flink --chmod=644 \
  --checksum=sha256:f3db8802b23523d6dbc2142ac6c6a5fecdc99881b24d5e1db82256aa32568b6e \
  ${MAVEN_MIRROR}/org/apache/flink/${KAFKA_CONNECTOR} \
  /opt/flink/lib/

# Every log line names its job, so that the platform can show the log of one job. Files stay small to read.
RUN sed -i -e 's/%-5p %-60c %x/%-5p [%X{flink-job-id}] %-60c/' -e 's/size.size=100MB/size.size=10MB/' \
    conf/log4j-console.properties; \
  test "$(grep -c 'flink-job-id' conf/log4j-console.properties)" = 2

COPY shared.yaml /tmp/shared.yaml
RUN set -eu; \
  for fs in s3 azure; do \
    mkdir -p "plugins/$fs"; \
    cp opt/flink-$fs-fs-hadoop-*.jar "plugins/$fs/"; \
  done; \
  cat /tmp/shared.yaml >> conf/config.yaml
