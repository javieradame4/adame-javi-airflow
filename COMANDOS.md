# Comandos y resultados

Entorno: Windows, comandos ejecutados en **CMD** desde la raíz del repositorio. Las capturas están en [`evidencias/`](evidencias/).

| Fase | Comando o acción | Qué quería comprobar | Resultado observado |
|---|---|---|---|
| 1. Preparar repo | `git init`, `git add .`, `git commit -m "Material inicial del proyecto"`, `git push -u origin main` | Subir el material de partida sin cambios, para que el historial muestre después la corrección | Repositorio `javieradame4/adame-javi-airflow` con el material inicial |
| 1. Preparar repo | `copy .env.example .env` y editar `POSTGRES_PASSWORD` | Tener las variables locales fuera del código y del repositorio | `1 archivo(s) copiado(s).` Contraseña local de prueba (no se documenta) |
| 1. Preparar repo | `git check-ignore -v .env` | Que Git ignore `.env` y no se suba ninguna contraseña | `.gitignore:1:.env  .env`: lo excluye la línea 1 de `.gitignore` ([captura](evidencias/fase1_env_ignorado_por_git.png)) |
| 1. Preparar repo | `git status` | Que `.env` no aparece como archivo pendiente | `nothing to commit, working tree clean` |
| 2. Revisar Compose | `docker compose config -q` | Que `docker-compose.yml` es sintácticamente válido y las variables se resuelven | Sin salida, que en `-q` significa válido ([captura](evidencias/fase2_compose_config_y_versiones.png)) |
| 2. Revisar Compose | `docker compose config --services` | Qué servicios define el proyecto | `postgres` y `airflow` |
| 2. Revisar Compose | `docker version` / `docker compose version` | Versiones del entorno para el README | Docker Engine 28.1.1 (cliente y servidor), Docker Desktop 4.41.2, Compose v2.35.1-desktop.1 |
| 3. Arrancar | `docker compose up -d` | Crear la red, el volumen y los contenedores en segundo plano | Se crean la red `adame-javi-airflow_default` y el volumen `adame-javi-airflow_postgres_data`; `postgres` queda **Healthy** y `airflow` **Started**. Airflow espera a postgres por `depends_on: condition: service_healthy` ([captura](evidencias/fase3_compose_up_ps_logs.png)) |
| 3. Arrancar | `docker compose ps` | Estado de los servicios y puertos publicados | `airflow` Up con `127.0.0.1:8082->8080/tcp`; `postgres` Up **(healthy)** con `5432/tcp`, que solo es accesible dentro de la red de Compose (no está publicado en el host) |
| 3. Arrancar | `docker compose logs --tail=100 airflow` | Que Airflow arranca y crea su base de metadatos en PostgreSQL | `Starting Airflow Standalone` → `Airflow database tables created`: la conexión `SQL_ALCHEMY_CONN` a `postgres:5432/airflow` funciona |
| 3. Ejecutar DAG | Interfaz http://localhost:8082 → `etl_productos` → **Trigger** | Que el DAG aparece y sus tres tareas terminan bien | `extraer` y `transformar` terminan bien; **`cargar` falla**: `OperationalError: connection to server at "localhost" (127.0.0.1), port 5432 failed: Connection refused` ([captura](evidencias/fase3_error_tarea_cargar_ui.png)) |
| 3. Ejecutar DAG | `docker compose logs airflow \| findstr /i "error refused"` | Localizar el error en los logs del contenedor | El scheduler registra `Task failed with exception` en `task_id=cargar`, línea 41 de `etl_productos.py` (`psycopg2.connect`), con el mismo `Connection refused` contra `localhost` ([captura](evidencias/fase3_error_tarea_cargar_logs.png)). Diagnóstico completo en [FALLOS.md](FALLOS.md) |
| 3. Corrección | Cambiar `ETL_DB_HOST` a `postgres` en `docker-compose.yml`, `.env.example` y `.env` | Que el DAG conecte al servicio `postgres` por la red de Compose | Ver [FALLOS.md](FALLOS.md) |
| 3. Corrección | `docker compose up -d` | Aplicar la nueva configuración | `postgres` sigue Healthy; `airflow` se recrea (Started) porque cambió su entorno ([captura](evidencias/fase3_correccion_printenv.png)) |
| 3. Corrección | `docker compose exec airflow printenv ETL_DB_HOST` | Que el contenedor ya tiene el valor nuevo | `postgres` |
| 3. Ejecutar DAG | Interfaz → `etl_productos` → **Trigger** | Que las tres tareas terminan bien después de la corrección | Run `manual__2026-12-19T16:41:04` **Exitoso**: `extraer`, `transformar` y `cargar` en Exitoso, duración total de unos 5 s ([captura](evidencias/fase3_dag_ejecucion_correcta.png)) |
| 4. Verificar | `docker compose exec postgres psql -U airflow -d datos -c "SELECT id, nombre, precio_con_iva FROM productos ORDER BY id;"` | Que los datos llegan a `datos.productos` con la transformación aplicada | 3 filas: `TECLADO` 24.20, `RATON` 12.10, `PANTALLA` 121.00. Los nombres no tienen espacios y están en mayúsculas, y los precios llevan el 21 % de IVA (20 → 24,20; 10 → 12,10; 100 → 121,00) ([captura](evidencias/fase4_consulta_productos.png)) |

## Servicios de Docker Compose

- **postgres** (`postgres:18-alpine`): base de datos con dos bases:
  - `airflow`: metadatos de Airflow (DAGs, ejecuciones, estado de tareas). La crea la variable `POSTGRES_DB`.
  - `datos`: resultados de la ETL (tabla `productos`). La crea `postgres-init/01-crear-base-datos.sql` la primera vez que se inicializa el volumen.

  Guarda sus ficheros en el volumen con nombre `postgres_data`, montado en `/var/lib/postgresql` (la ruta que usa la versión 18). Tiene un
  `healthcheck` con `pg_isready` que marca el servicio como healthy cuando acepta conexiones.
- **airflow** (`apache/airflow:3.3.1-python3.14`): ejecuta Airflow en modo `standalone` (scheduler, servidor web y resto de
  componentes en un solo contenedor) con `LocalExecutor`. Monta `./dags` y `./data` en solo lectura, publica la interfaz en
  `localhost:8082` y arranca solo cuando postgres está healthy.

## Conexiones a PostgreSQL

| Quién conecta | Variable | Destino |
|---|---|---|
| Airflow (metadatos) | `AIRFLOW__DATABASE__SQL_ALCHEMY_CONN` | `postgres:5432/airflow` |
| DAG, tarea `cargar` | `ETL_DB_HOST` / `ETL_DB_PORT` / `ETL_DB_NAME` | `${ETL_DB_HOST}:5432/datos` (ver [FALLOS.md](FALLOS.md)) |
