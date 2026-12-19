# Fallos y diagnóstico

| Síntoma | Diagnóstico: comando/log | Causa | Solución aplicada | Verificación |
|---|---|---|---|---|
| Al lanzar `etl_productos`, `extraer` y `transformar` terminan bien pero **`cargar` falla** | Log de la tarea en la interfaz y `docker compose logs airflow \| findstr /i "error refused"`: `OperationalError: connection to server at "localhost" (127.0.0.1), port 5432 failed: Connection refused` en `psycopg2.connect` (línea 41 del DAG) | `ETL_DB_HOST` valía `localhost` (en `.env.example`, y por tanto en `.env`, y como valor por defecto en `docker-compose.yml`). Dentro del contenedor de Airflow, `localhost` es **el propio contenedor de Airflow**, donde no hay ningún PostgreSQL escuchando | `ETL_DB_HOST=postgres` en `.env.example` y en `.env`, y valor por defecto `${ETL_DB_HOST:-postgres}` en `docker-compose.yml` | `docker compose exec airflow printenv ETL_DB_HOST` → `postgres`; nueva ejecución del DAG con `extraer`, `transformar` y `cargar` en **Exitoso**; la consulta a `productos` devuelve las 3 filas transformadas |

## Detalle: la tarea `cargar` no conecta con PostgreSQL

**Síntoma.** El stack arranca bien (`postgres` healthy y Airflow crea sus tablas de metadatos), el DAG aparece y sus dos primeras
tareas terminan bien, pero `cargar` falla en cada intento.

**Diagnóstico.**
1. Log de la tarea en la interfaz ([captura](evidencias/fase3_error_tarea_cargar_ui.png)):
   ```
   OperationalError: connection to server at "localhost" (::1), port 5432 failed: Connection refused
   connection to server at "localhost" (127.0.0.1), port 5432 failed: Connection refused
   Archivo "/opt/airflow/dags/etl_productos.py", línea 41 en cargar
   ```
2. Los logs del contenedor confirman que es la tarea `task_id=cargar` y que falla en `psycopg2.connect`
   ([captura](evidencias/fase3_error_tarea_cargar_logs.png)).
3. La línea 41 del DAG conecta con `host=os.environ["ETL_DB_HOST"]`. En `docker-compose.yml`, esa variable es
   `ETL_DB_HOST: ${ETL_DB_HOST:-localhost}`, y en `.env.example` (copiado a `.env`) aparece `ETL_DB_HOST=localhost`.
4. En cambio, la conexión de los metadatos de Airflow (`SQL_ALCHEMY_CONN`) usa `@postgres:5432` y **sí** funciona. Esto descarta
   que PostgreSQL esté caído, que la contraseña sea incorrecta o que el problema sea de red: solo falla el host que usa el DAG.

**Causa.** Cada contenedor tiene su propia interfaz de red, así que `localhost` siempre apunta **al contenedor desde el que se usa**.
Para la tarea `cargar`, que se ejecuta dentro del contenedor `airflow`, `localhost:5432` es el puerto 5432 del contenedor de Airflow,
donde no escucha nada: de ahí el `Connection refused`. PostgreSQL está en otro contenedor. Docker Compose conecta los servicios en
una red común (`adame-javi-airflow_default`) con DNS interno, donde cada servicio se resuelve por su **nombre de servicio**: `postgres`.

**Solución.**
- `docker-compose.yml`: `ETL_DB_HOST: ${ETL_DB_HOST:-postgres}`.
- `.env.example`: `ETL_DB_HOST=postgres`.
- `.env` local: el mismo cambio. Hay que hacerlo también aquí porque Compose da prioridad al valor de `.env` sobre el valor por
  defecto de `${VAR:-defecto}`. Si solo se cambia el compose, el `localhost` de `.env` sigue imponiéndose.

**Por qué funciona.** Con `ETL_DB_HOST=postgres`, psycopg2 resuelve `postgres` mediante el DNS de la red de Compose y obtiene la IP del
contenedor de PostgreSQL. Llega así al puerto 5432 por la red interna, igual que ya hacía la conexión de metadatos de Airflow.
No hace falta publicar el puerto 5432 en el host.

**Verificación.**
1. `docker compose up -d` detecta el cambio de configuración y **recrea solo el contenedor `airflow`**. `postgres` sigue igual
   (Healthy) y conserva su volumen.
2. `docker compose exec airflow printenv ETL_DB_HOST` → `postgres` ([captura](evidencias/fase3_correccion_printenv.png)).
3. Nueva ejecución manual del DAG: las tres tareas terminan en **Exitoso**, `cargar` en 0,2 s y el run completo en unos 5 s
   ([captura](evidencias/fase3_dag_ejecucion_correcta.png)).
4. `SELECT id, nombre, precio_con_iva FROM productos ORDER BY id;` devuelve TECLADO 24.20, RATON 12.10 y PANTALLA 121.00
   ([captura](evidencias/fase4_consulta_productos.png)).

## Observación: contraseña demasiado corta para enmascararse

Al arrancar, Airflow avisa: `Skipping masking for a secret as it's too short (<5 chars)`. La contraseña local de prueba tiene
menos de 5 caracteres, así que Airflow no la oculta en los logs. No impide el funcionamiento, pero conviene usar una contraseña
más larga. Cambiarla ahora exigiría recrear el volumen de PostgreSQL, porque la imagen solo aplica `POSTGRES_PASSWORD` al inicializar
un volumen vacío.

## Observación: versión de kubectl distinta de la del clúster

`minikube start` avisa: `kubectl.exe is version 1.32.2, which may have incompatibilities with Kubernetes 1.37.0`. Se usa el `kubectl`
que incluye Docker Desktop, y Kubernetes solo garantiza compatibilidad entre cliente y servidor con una diferencia de ±1 versión menor.
En esta práctica todos los comandos (`apply`, `rollout status`, `get`, `port-forward`) funcionaron sin problemas. Si hubiera fallado
algo, la alternativa es usar el cliente de la misma versión que trae Minikube: `minikube kubectl -- <comando>`.
