# Entrega final — ETL con Airflow y PostgreSQL

## Alumno y repositorio

- **Nombre:**
- **URL del repositorio:**

## Requisitos

Indica tu sistema operativo y las versiones de Docker, Docker Compose,
Minikube y `kubectl`.

## Arrancar el proyecto

1. Copia `.env.example` a `.env` y utiliza una contraseña local de prueba.
2. Ejecuta `docker compose config -q`.
3. Ejecuta `docker compose up -d`.
4. Abre Airflow en [http://localhost:8082](http://localhost:8082).
5. Ejecuta el DAG `etl_productos`.

Describe aquí cómo preparaste y arrancaste el proyecto, y cómo resolviste el
fallo de configuración del material inicial.

## Comprobar la ETL

```bash
docker compose exec postgres psql -U airflow -d datos \
  -c "SELECT id, nombre, precio_con_iva FROM productos ORDER BY id;"
```

Explica qué transformación realiza el DAG y adjunta o enlaza la evidencia de
la ejecución y de los resultados.

## Persistencia y limpieza

Describe el resultado de detener y volver a iniciar Compose. Indica también
cómo detener el proyecto sin borrar los datos y qué comando los eliminaría.

## Imagen de Docker y Deployment local

Documenta cómo construiste `airflow-etl:1.0`, verificaste el DAG y el CSV
dentro de la imagen y arrancaste Airflow con el Deployment en Minikube.
Incluye cómo consultaste la interfaz mediante `port-forward` y cómo retirar
el Deployment al terminar. La ETL solo se ejecuta en Compose.

## Conclusiones

Resume qué aprendiste y qué mejorarías.
