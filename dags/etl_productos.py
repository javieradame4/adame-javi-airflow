import csv
import os
from datetime import datetime
from pathlib import Path

import psycopg2
from airflow.sdk import dag, task


@dag(
    dag_id="etl_productos",
    start_date=datetime(2024, 1, 1),
    schedule=None,
    catchup=False,
    tags=["evaluacion"],
)
def etl_productos():
    @task
    def extraer():
        csv_path = Path("/opt/airflow/data/productos.csv")
        with csv_path.open(newline="", encoding="utf-8") as file:
            products = list(csv.DictReader(file))
        if not products:
            raise ValueError(f"No se encontraron filas en {csv_path}")
        return products

    @task
    def transformar(products):
        transformed = []
        for product in products:
            transformed.append(
                {
                    "nombre": product["producto"].strip().upper(),
                    "precio_con_iva": round(float(product["precio"]) * 1.21, 2),
                }
            )
        return transformed

    @task
    def cargar(products):
        connection = psycopg2.connect(
            host=os.environ["ETL_DB_HOST"],
            port=int(os.environ.get("ETL_DB_PORT", "5432")),
            dbname=os.environ["ETL_DB_NAME"],
            user=os.environ["ETL_DB_USER"],
            password=os.environ["ETL_DB_PASSWORD"],
            connect_timeout=5,
        )
        try:
            with connection:
                with connection.cursor() as cursor:
                    cursor.execute(
                        """
                        CREATE TABLE IF NOT EXISTS productos (
                            id INTEGER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
                            nombre TEXT NOT NULL,
                            precio_con_iva NUMERIC(10, 2) NOT NULL
                        )
                        """
                    )
                    cursor.executemany(
                        """
                        INSERT INTO productos (nombre, precio_con_iva)
                        VALUES (%s, %s)
                        """,
                        [
                            (product["nombre"], product["precio_con_iva"])
                            for product in products
                        ],
                    )
        finally:
            connection.close()

        print(f"ETL completada: {len(products)} filas insertadas.", flush=True)

    cargar(transformar(extraer()))


etl_productos()
