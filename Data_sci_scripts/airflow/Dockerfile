FROM apache/airflow:3.3.1

COPY requirements.txt /requirements.txt

RUN pip install --no-cache-dir \
    --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-3.3.1/constraints-3.13.txt" \
    "apache-airflow==3.3.1" \
    -r /requirements.txt
