# CDEBite pipeline image: Airflow 3 + the ingestion package + DAGs + the dbt project.
# Build from the repository root:  docker build -f docker/Dockerfile -t cdebite-pipeline .
ARG AIRFLOW_IMAGE=apache/airflow:3.4.1-python3.12
FROM ${AIRFLOW_IMAGE}

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    DBT_PROJECT_DIR=/opt/airflow/dbt/cdebite \
    DBT_PROFILES_DIR=/opt/airflow/dbt/cdebite

USER airflow

# dbt lives in its own virtualenv so its dependencies never clash with Airflow's.
RUN python -m venv /home/airflow/dbt-venv \
    && /home/airflow/dbt-venv/bin/pip install "dbt-core~=1.12.0" "dbt-snowflake~=1.12.0" "dbt-duckdb~=1.11.0" \
    && mkdir -p /home/airflow/.local/bin \
    && ln -s /home/airflow/dbt-venv/bin/dbt /home/airflow/.local/bin/dbt

# Ingestion package. Pinning apache-airflow stops pip from upgrading Airflow's own dependencies.
COPY --chown=airflow:root pyproject.toml README.md /opt/cdebite/
COPY --chown=airflow:root src /opt/cdebite/src
RUN pip install "apache-airflow==${AIRFLOW_VERSION}" /opt/cdebite

COPY --chown=airflow:root scripts /opt/cdebite/scripts
COPY --chown=airflow:root airflow/dags /opt/airflow/dags
COPY --chown=airflow:root dbt/cdebite /opt/airflow/dbt/cdebite
RUN cd /opt/airflow/dbt/cdebite && dbt deps

LABEL org.opencontainers.image.title="cdebite-pipeline" \
      org.opencontainers.image.description="CDEBite ingestion, Airflow DAGs and dbt models" \
      org.opencontainers.image.source="https://github.com/shinybrightstar/cde-project"
