FROM apache/airflow:3.3.1

COPY requirements.txt /requirements.txt

# TODO: Confirm the image's Python version and install with matching Airflow constraints.
RUN pip install --no-cache-dir "apache-airflow==3.3.1" -r /requirements.txt
