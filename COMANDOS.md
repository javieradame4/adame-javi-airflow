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
| 4. Verificar | Segunda ejecución del DAG (**Trigger**) y la misma consulta | Qué pasa con el número de filas al repetir la ETL | **6 filas**: se repiten TECLADO, RATON y PANTALLA con ids 4 a 6. La tarea `cargar` hace un `INSERT` sin borrar ni comprobar los datos anteriores, así que cada ejecución añade las filas otra vez: el DAG **no es idempotente** ([captura](evidencias/fase4_segunda_ejecucion_6_filas.png)) |
| 5. Persistencia | `... -c "SELECT COUNT(*) FROM productos;"` | Número de filas antes de parar | `6` ([captura](evidencias/fase5_persistencia_down_up.png)) |
| 5. Persistencia | `docker compose down` | Parar y eliminar contenedores y red, sin `-v` | Se eliminan `airflow-1`, `postgres-1` y la red `adame-javi-airflow_default`. El volumen `postgres_data` **no** se elimina |
| 5. Persistencia | `docker compose up -d` y `docker compose ps` | Volver a crear el stack desde cero | Red y contenedores nuevos; `postgres` (healthy) y `airflow` Up |
| 5. Persistencia | `... -c "SELECT COUNT(*) FROM productos;"` | Que los datos han sobrevivido | `6`, el mismo número que antes: los contenedores son nuevos, pero PostgreSQL ha montado el mismo volumen con nombre y encuentra sus ficheros |
| 6. Imagen | Completar `Dockerfile` con `COPY dags/etl_productos.py /opt/airflow/dags/etl_productos.py` y `COPY data/productos.csv /opt/airflow/data/productos.csv` | Que el DAG y el CSV vayan dentro de la imagen y no dependan de montar carpetas | Ver [Dockerfile](Dockerfile) |
| 6. Imagen | `docker build -t airflow-etl:1.0 .` | Construir la imagen a partir de la oficial de Airflow | `FINISHED` en 2 s, con 3 pasos (`FROM` y los dos `COPY`). El contexto enviado es de solo **2,64 kB**, porque `.dockerignore` excluye todo salida de los dos archivos que se copian (`.env`, `evidencias/`, `.git`, etc.) ([captura](evidencias/ej6_build_y_archivos_en_imagen.png)) |
| 6. Imagen | `docker images airflow-etl` | Que la imagen existe con su tag | `airflow-etl  1.0  1cfc70831bb2  3.21GB`. Casi todo el tamaño es de la imagen base de Airflow; los dos `COPY` añaden solo unos kB |
| 6. Imagen | `docker run --rm --entrypoint ls airflow-etl:1.0 /opt/airflow/dags/etl_productos.py /opt/airflow/data/productos.csv` | Ver los archivos dentro de la imagen sin arrancar Airflow ni montar carpetas | Se listan las dos rutas: los archivos están dentro de la imagen. `--entrypoint ls` sustituye el arranque de Airflow por un `ls`, y `--rm` borra el contenedor al terminar |
| 7. Minikube | `minikube version` / `kubectl version --client` | Versiones para el README | minikube v1.39.0, kubectl v1.32.2 (Kustomize v5.5.0) ([captura](evidencias/ej7_versiones_minikube_kubectl.png)) |
| 7. Minikube | `minikube start --driver=docker` | Crear un clúster local de un nodo dentro de Docker Desktop | Kubernetes v1.37.0 sobre containerd, nodo con 2 CPU y 7900 MB. Aviso: el `kubectl` 1.32.2 puede tener incompatibilidades con Kubernetes 1.37 (ver [FALLOS.md](FALLOS.md)) ([captura](evidencias/ej7_minikube_start_e_image_load.png)) |
| 7. Minikube | `minikube image load airflow-etl:1.0` | Copiar la imagen local al runtime del nodo de Minikube, que no ve las imágenes de Docker Desktop | Termina sin errores |
| 7. Minikube | `minikube image ls \| findstr airflow-etl` | Que la imagen ya está en el nodo | `docker.io/library/airflow-etl:1.0` |
| 7. Deployment | `kubectl --context=minikube apply -f k8s/airflow-deployment.yaml` | Crear el Deployment: imagen `airflow-etl:1.0`, `imagePullPolicy: Never`, **1 réplica**, `readinessProbe` HTTP a `/api/v2/monitor/health` | `deployment.apps/airflow-etl created` ([captura](evidencias/ej7_deployment_1de1.png)) |
| 7. Deployment | `kubectl --context=minikube rollout status deployment/airflow-etl --timeout=180s` | Esperar a que la réplica esté disponible | `0 of 1 updated replicas are available...` → `successfully rolled out` |
| 7. Deployment | `kubectl --context=minikube get deployment airflow-etl` | Estado del Deployment | `READY 1/1`, `AVAILABLE 1` |
| 7. Deployment | `kubectl --context=minikube get pods` | Estado del Pod creado por el Deployment | `airflow-etl-68c594cbb7-9ggg6  1/1  Running  0 restarts` |
| 7. Interfaz | `kubectl --context=minikube port-forward deployment/airflow-etl 8083:8080` (en otra terminal) y abrir http://localhost:8083 | Acceder a la interfaz del Pod sin crear un Service | En `localhost:8083/dags` aparece **`etl_productos`** (etiqueta `evaluacion`), sin ejecuciones y en pausa. No se ejecuta en Kubernetes, como indica el enunciado ([captura](evidencias/ej7_dag_visible_port_forward.png)) |

### Notas del ejercicio 7

- **`imagePullPolicy: Never`:** la imagen no está publicada en ningún registro. Con `Never`, Kubernetes usa la que ya está en el nodo
  (cargada con `minikube image load`) y no intenta descargarla. Sin ese paso, el Pod se quedaría en `ErrImageNeverPull`.
- **`readinessProbe`:** el Pod sale `Running` antes de estar listo. Kubernetes solo lo marca `READY 1/1` cuando el endpoint de salud
  de Airflow responde, y por eso `rollout status` espera unos segundos.
- **Deployment frente a Pod suelto:** el Deployment mantiene el número de réplicas declarado. Si el Pod se borra, el ReplicaSet crea otro.
- **DAG en pausa:** el manifiesto no define `AIRFLOW__CORE__DAGS_ARE_PAUSED_AT_CREATION=false` (el compose sí), así que el DAG se carga
  en pausa. Aquí es lo que se busca, porque este Airflow usa SQLite interno y no tiene acceso al PostgreSQL de Compose.
- **El DAG se ve sin montar carpetas:** el Pod no tiene volúmenes; el DAG aparece porque va dentro de la imagen (ejercicio 6).


### Por qué se conservan los datos

`docker compose down` elimina contenedores y red, pero no los volúmenes con nombre declarados en `volumes:`. PostgreSQL guarda
sus ficheros en `/var/lib/postgresql`, montado sobre el volumen `adame-javi-airflow_postgres_data`. Al volver a arrancar, el contenedor
nuevo monta el mismo volumen y encuentra las bases `airflow` y `datos` tal como estaban. Por eso tampoco se vuelve a ejecutar
`postgres-init/01-crear-base-datos.sql`: la imagen solo lanza los scripts de `/docker-entrypoint-initdb.d` cuando el directorio de datos
está vacío. `docker compose down -v` sí borraría el volumen, y con él los datos.

### Sobre la duplicación de filas

Que el DAG no sea idempotente se debe al diseño de la tarea `cargar` del material inicial, no a la configuración de los contenedores.
Mejora posible: vaciar la tabla antes de insertar (`TRUNCATE`) o definir una clave única por producto y usar
`INSERT ... ON CONFLICT DO UPDATE`.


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
