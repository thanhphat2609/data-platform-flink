# One image for every Flink process: JobManager, TaskManager and SQL Gateway.
# Every machine must run the same version, so build it once and use it everywhere.
# PyFlink exists for this kind of processor only. Docker on a Mac translates it.
FROM --platform=linux/amd64 flink:2.2.2-scala_2.12-java17

# Google's copy of Maven Central. The checksum fixes the content, whichever mirror is used.
ARG MAVEN_MIRROR=https://maven-central.storage-download.googleapis.com/maven2
ARG KAFKA_CONNECTOR=flink-sql-connector-kafka/5.1.0-2.2/flink-sql-connector-kafka-5.1.0-2.2.jar

ADD --chown=flink:flink --chmod=644 \
  --checksum=sha256:f3db8802b23523d6dbc2142ac6c6a5fecdc99881b24d5e1db82256aa32568b6e \
  ${MAVEN_MIRROR}/org/apache/flink/${KAFKA_CONNECTOR} \
  /opt/flink/lib/

# To read and write MySQL and SQL Server: the connector, a driver for each database, and two parts that the
# connector does not start without.
ARG JDBC_CONNECTOR=org/apache/flink/flink-connector-jdbc
ADD --chown=flink:flink --chmod=644 \
  --checksum=sha256:f8357ab799095e6486315db4019edf63ced762bc8c2eaa63614c7b962755564b \
  ${MAVEN_MIRROR}/${JDBC_CONNECTOR}-core/4.1.0-2.2/flink-connector-jdbc-core-4.1.0-2.2.jar \
  /opt/flink/lib/
ADD --chown=flink:flink --chmod=644 \
  --checksum=sha256:4d5cc7a60ac67f4f1f3eadc76ac7b9f591341bb01a3917b593cdd12305c44ecf \
  ${MAVEN_MIRROR}/${JDBC_CONNECTOR}-mysql/4.1.0-2.2/flink-connector-jdbc-mysql-4.1.0-2.2.jar \
  /opt/flink/lib/
ADD --chown=flink:flink --chmod=644 \
  --checksum=sha256:cf69f34c644e4dc76fb22402c65bbf4dab3f2760f82320e9f5747daeff794b3f \
  ${MAVEN_MIRROR}/${JDBC_CONNECTOR}-sqlserver/4.1.0-2.2/flink-connector-jdbc-sqlserver-4.1.0-2.2.jar \
  /opt/flink/lib/
ADD --chown=flink:flink --chmod=644 \
  --checksum=sha256:0353648eaa1c91e0f4020c959abf756bc866ffd583df22ae6b6f6e0cbd43eb44 \
  ${MAVEN_MIRROR}/com/mysql/mysql-connector-j/9.7.0/mysql-connector-j-9.7.0.jar \
  /opt/flink/lib/
ADD --chown=flink:flink --chmod=644 \
  --checksum=sha256:68d62bf746aebd53379d85d98dcf52f71c1ea959341f3e649bd15eedd43964a6 \
  ${MAVEN_MIRROR}/com/microsoft/sqlserver/mssql-jdbc/13.6.3.jre11/mssql-jdbc-13.6.3.jre11.jar \
  /opt/flink/lib/
ADD --chown=flink:flink --chmod=644 \
  --checksum=sha256:d575b68bf72996e34d59013c9e877c19c0eea876fcccd49e246287048d09a54b \
  ${MAVEN_MIRROR}/io/openlineage/openlineage-java/1.32.0/openlineage-java-1.32.0.jar \
  /opt/flink/lib/
ADD --chown=flink:flink --chmod=644 \
  --checksum=sha256:39e9be8f94c64d975eeb2c407937897e9654b69c0f7de3ba4cd47c946e7cf37c \
  ${MAVEN_MIRROR}/io/openlineage/openlineage-sql-java/1.32.0/openlineage-sql-java-1.32.0.jar \
  /opt/flink/lib/

# Iceberg tables: the connector, what it needs to reach S3 and Azure, and the two parts of Hadoop that it does not
# start without.
ADD --chown=flink:flink --chmod=644 \
  --checksum=sha256:c79bbee8792b1115c321e4be99fab3fb36db0bf8fa2bba24b481e6da14416de3 \
  ${MAVEN_MIRROR}/org/apache/iceberg/iceberg-flink-runtime-2.2/1.12.0/iceberg-flink-runtime-2.2-1.12.0.jar \
  /opt/flink/lib/
ADD --chown=flink:flink --chmod=644 \
  --checksum=sha256:dd7e49ffa4ac9b215bed846581991259e3aec9bb2fa08d6cec029c46cd66d957 \
  ${MAVEN_MIRROR}/org/apache/iceberg/iceberg-aws-bundle/1.12.0/iceberg-aws-bundle-1.12.0.jar \
  /opt/flink/lib/
ADD --chown=flink:flink --chmod=644 \
  --checksum=sha256:2a1292015a69e6822da4b02870c0f497214bdc25db25df57f378082b91d78d98 \
  ${MAVEN_MIRROR}/org/apache/iceberg/iceberg-azure-bundle/1.12.0/iceberg-azure-bundle-1.12.0.jar \
  /opt/flink/lib/
ADD --chown=flink:flink --chmod=644 \
  --checksum=sha256:607c0299f4df33013bd0a0f37c8cf255c635bbaddd247b8fec68c210cc17d19f \
  ${MAVEN_MIRROR}/org/apache/hadoop/hadoop-client-api/3.4.2/hadoop-client-api-3.4.2.jar \
  /opt/flink/lib/
ADD --chown=flink:flink --chmod=644 \
  --checksum=sha256:18d071c7f72f8a946677b398a57af9c7afa2dd41a81023c310f99373fec200b3 \
  ${MAVEN_MIRROR}/org/apache/hadoop/hadoop-client-runtime/3.4.2/hadoop-client-runtime-3.4.2.jar \
  /opt/flink/lib/

ARG CDC_CONNECTOR=org/apache/flink/flink-sql-connector
# To follow every change of a table in MySQL or SQL Server.
ADD --chown=flink:flink --chmod=644 \
  --checksum=sha256:46294021de27e5042c165e9f299f94568afdf55418dfccfcd48821b24008f962 \
  ${MAVEN_MIRROR}/${CDC_CONNECTOR}-mysql-cdc/3.7.0-2.2/flink-sql-connector-mysql-cdc-3.7.0-2.2.jar \
  /opt/flink/lib/
ADD --chown=flink:flink --chmod=644 \
  --checksum=sha256:fc6de4798de9f06f68ebc0e958ad337bdcc2e87bf5dd342131ab034b621df616 \
  ${MAVEN_MIRROR}/${CDC_CONNECTOR}-sqlserver-cdc/3.7.0-2.2/flink-sql-connector-sqlserver-cdc-3.7.0-2.2.jar \
  /opt/flink/lib/

# Every log line names its job, so that the platform can show the log of one job. Files stay small to read.
RUN sed -i -e 's/%-5p %-60c %x/%-5p [%X{flink-job-id}] %-60c/' -e 's/size.size=100MB/size.size=10MB/' \
    conf/log4j-console.properties; \
  test "$(grep -c 'flink-job-id' conf/log4j-console.properties)" = 2

# Python, for functions and jobs that users write in it. Flink starts the "python" that it finds first.
COPY --from=ghcr.io/astral-sh/uv:0.9 /uv /usr/local/bin/uv
COPY requirements.txt /tmp/requirements.txt
USER root
RUN set -eu; \
  apt-get update; \
  apt-get install -y --no-install-recommends python3; \
  rm -rf /var/lib/apt/lists/*; \
  uv venv --python /usr/bin/python3 /opt/python; \
  VIRTUAL_ENV=/opt/python uv pip install --no-cache --no-deps --require-hashes -r /tmp/requirements.txt; \
  cp opt/flink-python-*.jar lib/
USER flink
ENV PATH=/opt/python/bin:$PATH

COPY shared.yaml /tmp/shared.yaml
RUN set -eu; \
  for fs in s3 azure; do \
    mkdir -p "plugins/$fs"; \
    cp opt/flink-$fs-fs-hadoop-*.jar "plugins/$fs/"; \
  done; \
  cat /tmp/shared.yaml >> conf/config.yaml
