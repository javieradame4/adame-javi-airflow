# Entrega final: ETL con Airflow y PostgreSQL

## Alumno y repositorio

- **Nombre:** Javi Adame
- **URL del repositorio:** https://github.com/javieradame4/adame-javi-airflow

## Qué hace el proyecto

```text
data/productos.csv → DAG etl_productos (extraer → transformar → cargar) → PostgreSQL (base datos, tabla productos)
```

- **extraer:** lee las filas de `data/productos.csv` (columnas `producto` y `precio`).
- **transformar:** quita los espacios del nombre, lo pasa a mayúsculas y calcula `precio × 1,21` (21 % de IVA, redondeado a 2 decimales).
- **cargar:** conecta a PostgreSQL con `psycopg2` usando las variables `ETL_DB_*`, crea la tabla `productos` si no existe e inserta las filas.

Los datos pasan de una tarea a la siguiente con XCom, el retorno de las funciones `@task`.

### Servicios (`docker-compose.yml`)

| Servicio | Imagen | Función |
|---|---|---|
| `postgres` | `postgres:18-alpine` | Base `airflow` (metadatos de Airflow) y base `datos` (resultado de la ETL, creada por `postgres-init/01-crear-base-datos.sql`). Datos en el volumen con nombre `postgres_data` y `healthcheck` con `pg_isready` |
| `airflow` | `apache/airflow:3.3.1-python3.14` | Airflow `standalone` con `LocalExecutor`. Monta `dags/` y `data/` en solo lectura, interfaz en `localhost:8082`. Arranca cuando postgres está healthy |

Los dos servicios se comunican por la red interna de Compose usando el nombre del servicio (`postgres:5432`). El puerto de
PostgreSQL no se publica en el host.

## Requisitos

| Herramienta | Versión utilizada |
|---|---|
| Sistema operativo | Windows 11 Home 26H2 (comandos en CMD) |
| Docker Desktop | 4.41.2 |
| Docker Engine (cliente y servidor) | 28.1.1 |
| Docker Compose | v2.35.1-desktop.1 |
| Minikube | v1.39.0 (Kubernetes v1.37.0) |
| kubectl | v1.32.2 |

## Arrancar el proyecto

Desde la raíz del repositorio, con Docker Desktop en marcha:

1. Copia `.env.example` a `.env` y cambia `POSTGRES_PASSWORD` por una contraseña local de prueba (mejor de 5 caracteres o más, para
   que Airflow la oculte en los logs). `.env` está en `.gitignore` y no se sube.
   ```cmd
   copy .env.example .env
   ```
   (Linux/macOS: `cp .env.example .env`.)
2. Valida la configuración: `docker compose config -q` (sin salida = correcta).
3. Arranca: `docker compose up -d` y espera a que `docker compose ps` muestre `postgres` **(healthy)** y `airflow` **Up** (1-2 minutos).
4. Abre Airflow en [http://localhost:8082](http://localhost:8082). No pide credenciales (`SIMPLE_AUTH_MANAGER_ALL_ADMINS=true`).
5. Entra en `etl_productos` y pulsa **Trigger**. Las tres tareas deben terminar en verde.

### Fallo de configuración del material inicial

Con el material original, `extraer` y `transformar` funcionaban, pero **`cargar` fallaba** con
`connection to server at "localhost" ... port 5432 failed: Connection refused`. La causa era que `ETL_DB_HOST` valía `localhost`,
y dentro del contenedor de Airflow `localhost` es el propio contenedor, no PostgreSQL. Se corrigió a `ETL_DB_HOST=postgres` (el nombre
del servicio, que resuelve el DNS de la red de Compose) en `docker-compose.yml`, `.env.example` y `.env`. Diagnóstico completo en
[FALLOS.md](FALLOS.md).

Si ya tenías un `.env` copiado del material original, cambia también ahí `ETL_DB_HOST=postgres`: el valor de `.env` tiene prioridad sobre
el valor por defecto del compose.

## Comprobar la ETL

```cmd
docker compose exec postgres psql -U airflow -d datos -c "SELECT id, nombre, precio_con_iva FROM productos ORDER BY id;"
```

Resultado tras una ejecución ([captura](evidencias/fase4_consulta_productos.png)):

| id | nombre | precio_con_iva |
|---|---|---|
| 1 | TECLADO | 24.20 |
| 2 | RATON | 12.10 |
| 3 | PANTALLA | 121.00 |

`" teclado "` → `TECLADO` y 20,00 → 24,20 confirman las dos transformaciones. Ejecución correcta del DAG:
[captura](evidencias/fase3_dag_ejecucion_correcta.png).

Al ejecutar el DAG por **segunda vez** hay **6 filas**: `cargar` inserta sin borrar lo anterior, así que el DAG no es idempotente
([captura](evidencias/fase4_segunda_ejecucion_6_filas.png)).

## Persistencia y limpieza

Con 6 filas en la tabla se ejecutó `docker compose down` y después `docker compose up -d`. La tabla sigue teniendo **6 filas**
([captura](evidencias/fase5_persistencia_down_up.png)): `down` elimina contenedores y red, pero no el volumen con nombre `postgres_data`,
y el contenedor nuevo de PostgreSQL monta el mismo volumen.

- **Parar sin perder datos:** `docker compose down`.
- **Parar y borrar los datos:** `docker compose down -v`, que elimina también el volumen. En el siguiente arranque PostgreSQL se
  inicializa vacío y vuelve a ejecutar el script de `postgres-init`.

## Imagen de Docker y Deployment local

### Imagen `airflow-etl:1.0`

El [Dockerfile](Dockerfile) parte de `apache/airflow:3.3.1-python3.14` y copia el DAG a `/opt/airflow/dags/` y el CSV a
`/opt/airflow/data/`. El `.dockerignore` solo deja pasar esos dos archivos al contexto de build (2,64 kB), así que `.env` y el resto
del repositorio nunca entran en la imagen.

```cmd
docker build -t airflow-etl:1.0 .
docker run --rm --entrypoint ls airflow-etl:1.0 /opt/airflow/dags/etl_productos.py /opt/airflow/data/productos.csv
```

El segundo comando lista las dos rutas sin arrancar Airflow ni montar carpetas
([captura](evidencias/ej6_build_y_archivos_en_imagen.png)).

### Deployment en Minikube

```cmd
minikube start --driver=docker
minikube image load airflow-etl:1.0
kubectl --context=minikube apply -f k8s/airflow-deployment.yaml
kubectl --context=minikube rollout status deployment/airflow-etl --timeout=180s
kubectl --context=minikube get deployment airflow-etl
```

El Deployment usa la imagen `airflow-etl:1.0` con `imagePullPolicy: Never` (la imagen se carga en el nodo, no se descarga) y **1 réplica**.
Queda en `READY 1/1` ([captura](evidencias/ej7_deployment_1de1.png)). La interfaz se abre con:

```cmd
kubectl --context=minikube port-forward deployment/airflow-etl 8083:8080
```

En [http://localhost:8083](http://localhost:8083) aparece `etl_productos` ([captura](evidencias/ej7_dag_visible_port_forward.png)).
**No se ejecuta en Kubernetes:** este Airflow usa SQLite interno y no tiene PostgreSQL. La ETL solo se ejecuta en Compose.

Para retirarlo: `Ctrl+C` en el `port-forward` y después

```cmd
kubectl --context=minikube delete -f k8s/airflow-deployment.yaml
minikube stop
```

## Documentación

- [COMANDOS.md](COMANDOS.md): todos los comandos en orden, con su objetivo y el resultado observado.
- [FALLOS.md](FALLOS.md): el fallo de `ETL_DB_HOST` (síntoma, diagnóstico, causa, solución y verificación) y observaciones.
- [evidencias/](evidencias/): capturas de cada fase.

## Conclusiones

- **`localhost` en contenedores:** cada contenedor tiene su propia red, así que `localhost` no sirve para hablar con otro servicio. En Compose
  se usa el nombre del servicio, que resuelve el DNS de la red interna. La pista clave del diagnóstico fue que la conexión de metadatos
  de Airflow (`@postgres`) funcionaba y la del DAG (`localhost`) no.
- **Prioridad de las variables:** el valor de `.env` gana al valor por defecto `${VAR:-defecto}` del compose, así que corregir solo el
  compose no basta.
- **Volúmenes con nombre:** son lo que hace sobrevivir los datos a `docker compose down`. El script de inicialización solo se ejecuta
  con el volumen vacío.
- **Imagen frente a montaje:** en Compose el DAG se monta desde el host (cómodo para desarrollar). En Kubernetes va dentro de la imagen,
  que es lo que permite desplegarla en otro entorno sin depender de carpetas locales.

**Mejoras posibles:** hacer el DAG idempotente (`TRUNCATE` antes de insertar, o clave única con `INSERT ... ON CONFLICT`), usar una
contraseña de prueba más larga y que el compose use la imagen propia `airflow-etl:1.0` en lugar de montar carpetas.
