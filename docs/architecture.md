# Arquitectura del POC Radii

> Documento técnico que describe la arquitectura del POC: componentes,
> flujo de datos y decisiones clave de diseño. El objetivo es justificar
> cada elección frente a sus alternativas y dejar claro qué cambia
> cuando esto pase a producción.

---

## 1. Contexto y alcance

Radii es un POC de cotización automática para piezas mecánicas a partir
de una silueta poligonal 2D (`geometria_2d`) y notas opcionales del
cliente (`notas_cliente`). El sistema debe:

1. Aceptar el JSON de entrada vía API.
2. Procesar la geometría (cálculos numéricos: área, perímetro, bounding
   box, número de vértices, complejidad).
3. Pasar el resultado por un modelo LLM local (Ollama + `llama3.1:8b`)
   para extraer parámetros semánticos (material sugerido, acabado,
   tolerancias, riesgos).
4. Construir una cotización (tiempo, costo, desglose, confianza).
5. Exponer el resultado al frontend con un shape ya listo para
   renderizar (BFF).

El POC NO pretende ser un sistema productivo: no hay multi-tenant,
auth real, escalado horizontal ni observabilidad completa. Lo que sí
exige es ser un buen esqueleto que muestre las decisiones correctas
para cuando deba escalar.

---

## 2. Stack — diagrama ASCII

```
                       +----------------------------+
                       |          Cliente           |
                       |  (Browser, React + Vite)   |
                       +-------------+--------------+
                                     |
                                     |  HTTP / JSON
                                     |  (TanStack Query, polling
                                     |   con nextPollMs adaptativo)
                                     v
                       +----------------------------+
                       |   Django + DRF (BFF API)   |
                       |  - exception_handler       |
                       |  - serializers BFF-shape   |
                       |  - endpoints /jobs, /jobs/:id |
                       +------+--------------+------+
                              |              ^
            enqueue (Celery)  |              | reads
                              v              |
                  +-----------+----+   +-----+--------+
                  |     Redis      |   |   Postgres   |
                  |  (broker +     |   |  Job /       |
                  |   result back) |   |  Extraction /|
                  +-----+----+-----+   |  Quote       |
                        |    |         +--------------+
            +-----------+    +-----------+
            |           |                |
            v           v                v
       +---------+ +---------+    +-------------+
       | quick   | | cpu_    |    |  io_llm     |
       | worker  | | heavy   |    |  worker     |
       |         | | worker  |    |             |
       | I/O     | | parse_  |    | extract_    |
       | small   | | geometry|    | with_ollama |
       |         | | build_  |    |             |
       |         | | quote   |    |             |
       +---------+ +---------+    +------+------+
                                         |
                                         v
                                  +-------------+
                                  |   Ollama    |
                                  | llama3.1:8b |
                                  | format=json |
                                  +-------------+
```

Cada flecha de Celery es un `task.delay(...)` con `queue=` explícito.
Los workers son procesos separados (en docker-compose, tres servicios
distintos), lo que permite escalar cada cola por separado.

---

## 3. Componentes

### 3.1 Frontend (React + Vite + TanStack Query)

- SPA mínima: form de entrada, vista de progreso, vista de resultado.
- TanStack Query para fetch + cache + reintentos.
- Polling adaptativo: el backend responde con `nextPollMs` y el
  frontend usa ese número como `refetchInterval`. El frontend no
  decide la cadencia, la decide el backend.
- El frontend NO formatea strings de negocio (precios, duraciones,
  labels de progreso). Renderiza lo que llega.

### 3.2 Backend (Django + DRF)

- Django como framework principal (ORM, migraciones, admin gratis).
- DRF para serializers, views y manejo de errores.
- Exception handler custom: TODA respuesta de error es
  `{"error":{"code","message","details"}}`. Nunca HTML, nunca el
  default de Django.
- Endpoints principales:
  - `POST /api/jobs` — crea Job, encola pipeline, devuelve `id`.
  - `GET /api/jobs/:id` — devuelve estado + shape BFF.

### 3.3 Workers (Celery)

Tres colas (ver §6) corriendo como tres servicios independientes.
Cada tarea es idempotente sobre el `job_id` y persiste su resultado
en Postgres antes de encadenar la siguiente.

### 3.4 Postgres

- Almacén de verdad. Todo lo que importa vive aquí.
- Tres tablas centrales: `Job`, `Extraction`, `Quote` (ver §7).

### 3.5 Redis

- Broker de Celery (cola de mensajes).
- Result backend de Celery (estado interno de tasks; el estado de
  negocio vive en Postgres, no aquí).
- No se usa como cache de aplicación en el POC.

### 3.6 Ollama + llama3.1:8b

- Servicio local, accesible vía HTTP.
- Se invoca con `format: "json"` para forzar salida parseable.
- Se llama solo desde el worker `io_llm`.

---

## 4. Flujo de datos end-to-end

1. El usuario envía `POST /api/jobs` con `{geometria_2d, notas_cliente?}`.
2. La view valida con un serializer DRF y crea `Job(status=PENDING)`.
3. La view encola la primera tarea: `parse_geometry.delay(job.id)`
   en la cola `cpu_heavy`.
4. La view responde 202 con `{id, status, nextPollMs}`.
5. `parse_geometry` (cpu_heavy) calcula features geométricos, marca
   `Job.status=PARSED`, encadena `extract_with_ollama.delay(job.id)`
   en `io_llm`.
6. `extract_with_ollama` llama a Ollama, parsea JSON, persiste
   `Extraction`, marca `Job.status=EXTRACTED`, encadena
   `build_quote.delay(job.id)` en `cpu_heavy`.
7. `build_quote` calcula tiempos/costos, persiste `Quote`, marca
   `Job.status=DONE`.
8. Mientras tanto, el frontend hace polling de `GET /api/jobs/:id`.
   El backend devuelve el shape BFF con `progressLabel`,
   `nextPollMs`, `stages[]`, `canRetry` y, si `status=DONE`, la
   `quote` ya formateada.

---

## 5. Por qué Celery (vs Dramatiq, RQ, async tasks)

### Alternativas consideradas

- **`asyncio` / Django async views**: corre dentro del proceso web.
  No sirve: si el LLM se cuelga 60s, ese worker HTTP queda bloqueado
  y el resto de requests sufre. Tampoco hay reintentos, ni colas
  separadas, ni visibilidad. Descartado.
- **RQ (Redis Queue)**: simple, una cola, una pila. No tiene
  routing por cola robusto (lo emula), no tiene chains/groups
  maduros, comunidad más chica. Sirve para tareas planas, no para
  un pipeline de 3 etapas con prioridades distintas.
- **Dramatiq**: alternativa moderna y limpia. Buen candidato. La
  perdimos por dos razones: (a) menor ecosistema de monitoreo y
  recetas para Django; (b) Celery tiene años de pruebas en
  producción con DRF y conocimiento del equipo.
- **Celery**: estándar de facto en Django. Tres colas con prioridades
  distintas son triviales (`task_routes`). Reintentos con backoff,
  chains, retries condicionales, dead-letter, etc., todo viene de
  fábrica.

### Por qué ganó Celery

- Routing nativo por cola (`queue="cpu_heavy"` en el decorador o
  `apply_async(queue=...)`).
- Reintentos con `autoretry_for`, `retry_backoff`, `retry_jitter`.
- Aislamiento: cada cola es un proceso, podemos darle más memoria
  al worker LLM y más CPU al worker de geometría sin tocar el
  resto.
- En producción se cambia el broker (Redis → SQS / RabbitMQ
  managed) sin tocar el código de tasks.

---

## 6. Esquema de colas: cpu_heavy / io_llm / quick

La separación NO es decorativa: es la única manera de evitar que una
tarea lenta de un tipo se coma los slots de otra.

| Cola        | Tipo de carga              | Tareas                                 | Concurrencia sugerida |
|-------------|----------------------------|----------------------------------------|------------------------|
| `cpu_heavy` | CPU-bound, determinista    | `parse_geometry`, `build_quote`        | `--concurrency=N_CPU` |
| `io_llm`    | I/O-bound, latencia alta   | `extract_with_ollama`                  | `--concurrency=2..4`  |
| `quick`     | Tareas pequeñas y baratas  | housekeeping, notificaciones, retries  | `--concurrency=8+`    |

### Por qué esta partición

1. **CPU vs I/O no comparten worker.** Si el worker LLM tarda 30s
   bloqueando I/O, no debe robar CPU al worker que calcula geometría.
   Procesos separados, recursos separados.
2. **Ollama es un cuello de botella.** El modelo local no procesa
   en paralelo bien; queremos limitar concurrencia a 2-4 para no
   saturar GPU/CPU del host del LLM. Eso solo se logra con cola
   propia.
3. **`quick` evita head-of-line blocking.** Un retry pequeño o una
   notificación no debe quedar atrás de 50 jobs LLM en cola. Cola
   separada con concurrencia alta.

### Configuración Celery (resumen)

```python
task_routes = {
    "jobs.tasks.parse_geometry":      {"queue": "cpu_heavy"},
    "jobs.tasks.extract_with_ollama": {"queue": "io_llm"},
    "jobs.tasks.build_quote":         {"queue": "cpu_heavy"},
    "jobs.tasks.housekeeping_*":      {"queue": "quick"},
}
```

Cada worker se levanta así:

```
celery -A radii worker -Q cpu_heavy --concurrency=4 -n cpu@%h
celery -A radii worker -Q io_llm    --concurrency=2 -n llm@%h
celery -A radii worker -Q quick     --concurrency=8 -n quick@%h
```

---

## 7. Modelo de datos: Job / Extraction / Quote (1:1:1)

### 7.1 Tablas

```
Job
 ├── id (UUID, pk)
 ├── status         (PENDING|PARSED|EXTRACTED|DONE|FAILED)
 ├── input_payload  (JSON: geometria_2d, notas_cliente)
 ├── geometry_features (JSON: area, perim, bbox, n_vertices, ...)
 ├── error_code, error_message  (nullable)
 ├── created_at, updated_at
 │
 ├── 1:1 → Extraction
 └── 1:1 → Quote

Extraction
 ├── id, job_id (FK unique)
 ├── raw_llm_response  (JSON)
 ├── material, finish, tolerances, risks  (campos parseados)
 ├── confidence (float)
 └── created_at

Quote
 ├── id, job_id (FK unique)
 ├── total_cost, total_time
 ├── breakdown (JSON: lista de líneas)
 ├── currency, confidence
 └── created_at
```

### 7.2 Por qué 1:1 y no 1:N

- **Un Job representa una cotización puntual.** No hay necesidad
  semántica de varias extracciones por job: si hay que reintentar,
  se sobrescribe la fila (o se crea un job nuevo). El POC no
  necesita historial.
- **Simplicidad de queries.** `job.extraction` y `job.quote` son un
  acceso, no un agregado. El frontend pide `GET /jobs/:id` y el
  serializer arma el response directo, sin paginar nada.
- **BFF más simple.** Si fuera 1:N tendríamos que decidir cuál
  extracción mostrar, exponer una lista, paginar. Para un POC eso
  es ruido.
- **Cuando suba a producción y se necesite versionado** (revisar
  cómo evolucionó una cotización, quién la editó, etc.) se
  introduce una tabla `ExtractionVersion` apuntando a Job, y se
  deja el 1:1 actual como "vista de la última versión". Migración
  ordenada.

### 7.3 Consistencia

- `Job.status` es la fuente de verdad del estado del pipeline.
- Las tareas escriben Extraction/Quote *antes* de marcar el status
  siguiente, dentro de transacción, para que el frontend nunca vea
  `status=DONE` sin Quote.

---

## 8. BFF pattern: por qué el backend forma el response

### 8.1 Qué significa BFF aquí

El endpoint `GET /api/jobs/:id` no devuelve "el modelo crudo". Devuelve
exactamente lo que el frontend renderiza:

```json
{
  "id": "…",
  "status": "EXTRACTED",
  "progressLabel": "Analizando geometría con IA…",
  "nextPollMs": 1500,
  "canRetry": false,
  "stages": [
    {"key":"parse",   "label":"Geometría",  "state":"done"},
    {"key":"extract", "label":"IA",         "state":"running"},
    {"key":"quote",   "label":"Cotización", "state":"pending"}
  ],
  "quote": null
}
```

Cuando `status=DONE`, `quote` ya viene con strings formateados
(`"total_cost_display": "$ 1,250.00 MXN"`, `"total_time_display":
"3 h 20 min"`).

### 8.2 Por qué

1. **Una sola fuente de verdad para reglas de presentación.**
   Formato de moneda, de duración, labels en español, traducciones
   futuras, todo vive en el backend. Si mañana hay app móvil, no
   hay que reescribir la lógica.
2. **El frontend se vuelve tonto y rápido.** Renderiza, no decide.
   Menos bugs visuales, menos divergencia entre clientes.
3. **`nextPollMs` adaptativo.** El backend sabe en qué stage está
   el job y cuánto suele tardar. Si está en `parse` (rápido)
   responde 500ms; si está en `extract` (LLM, lento) responde
   3000ms. El frontend solo obedece. Esto reduce carga sin
   sacrificar UX.
4. **`stages[]` calculado en backend.** El estado visible de cada
   etapa se deriva de `Job.status`. El frontend no replica esa
   máquina de estados.
5. **`canRetry` calculado en backend.** Reglas de negocio
   (¿el error es transitorio? ¿está dentro de la ventana?) viven
   donde tienen que vivir.
6. **Errores con envelope uniforme.** Cualquier 4xx/5xx llega como
   `{"error":{"code","message","details"}}`. El frontend tiene un
   solo path de manejo de error.

### 8.3 Trade-off aceptado

- El backend acopla shape al cliente. **Aceptado**: en un POC con un
  solo frontend, lo contrario (devolver crudo y formatear en cliente)
  duplica reglas y multiplica bugs. Si aparece un segundo cliente
  con shape distinto, se versiona el endpoint o se introduce GraphQL,
  no se rompe el patrón actual.

---

## 9. Por qué polling y no WebSockets (en este POC)

### Alternativas

- **WebSockets / SSE**: el server empuja eventos. Cero latencia,
  cero requests inútiles.
- **Polling HTTP**: el frontend pregunta cada N ms.

### Por qué polling gana en POC

1. **Costo de infraestructura.** WebSockets exige Django Channels
   (ASGI), Daphne/Uvicorn, otro layer en Redis (channel layer),
   manejo de reconexión, autenticación de socket. Es media semana
   de yak shaving para ahorrar 200ms.
2. **Robustez.** HTTP polling sobrevive a proxies corporativos,
   captive portals, móviles que cambian de red. WS no siempre.
3. **Simplicidad de testing.** Un endpoint REST se prueba con
   `curl`. Un WS necesita herramientas extra.
4. **`nextPollMs` adaptativo cierra el gap.** Cuando el job está
   en una etapa lenta, el backend pide poll cada 3s. Cuando está
   por terminar, pide cada 500ms. La UX se siente inmediata sin
   pagar el costo de WS.
5. **Pipeline corto.** Los jobs duran segundos a un par de minutos,
   no horas. Polling es perfecto para esa ventana.

### Cuándo cambiaríamos a WS

- Jobs que duran > 10 min y muchos clientes simultáneos.
- Necesidad de push de eventos no solicitados (notificaciones,
  colaboración en vivo).
- Métricas claras de que el polling está costando más que el WS.

Hasta entonces, polling con `nextPollMs` es el equilibrio correcto.

---

## 10. Por qué Ollama local en este POC

### Decisión

LLM local con Ollama corriendo `llama3.1:8b`, llamado con
`format: "json"`.

### Razones

1. **Cero costo por request.** Iterar en POC con un proveedor
   pagado (OpenAI, Anthropic) suma rápido cuando se reintenta y
   se ajustan prompts decenas de veces al día.
2. **Cero dependencia externa para demos.** El POC corre en una
   laptop sin internet. Eso facilita la demo en la entrevista,
   en el cliente, en cualquier ambiente.
3. **Privacidad de datos.** Las geometrías y notas pueden ser
   sensibles. Mantenerlas locales evita conversaciones de
   compliance que no aportan al POC.
4. **`format: "json"` da estructura.** Ollama soporta forzar
   JSON, lo que reduce drásticamente errores de parseo y permite
   integrar el LLM como una etapa más del pipeline, no como una
   caja de texto libre.
5. **Latencia aceptable.** `llama3.1:8b` en una máquina decente
   responde en pocos segundos para nuestro prompt corto. Suficiente
   para un POC.

### Qué se reemplaza en producción

- **Modelo:** se sustituye por un proveedor managed (Anthropic
  Claude, OpenAI, Bedrock, Vertex) con SLA, rate limits negociados
  y modelos más grandes. La interfaz interna (`extract_with_ollama`)
  se renombra/abstrae a `LLMClient` con implementaciones
  intercambiables.
- **Prompt y schema:** los mismos, posiblemente endurecidos con
  function calling / tool use nativo del proveedor en vez de
  `format: "json"`.
- **Validación:** se mantiene el parser/validador (Pydantic o
  similar) sobre la respuesta. Es la misma defensa, no importa el
  proveedor.
- **Caching:** en prod, cachear respuestas por hash de input para
  no pagar dos veces el mismo job.
- **Observabilidad:** trazas por request, métricas de latencia y
  costo por token. En POC: un log y suficiente.

---

## 11. Manejo de errores

- Excepción a respuesta: `custom_exception_handler` de DRF traduce
  cualquier excepción a `{"error":{"code","message","details"}}`
  con status HTTP correcto.
- Errores de tasks: cada task captura excepciones de su capa
  (parse, LLM, quote), persiste `Job.status=FAILED` con
  `error_code` y `error_message`, y publica un mensaje BFF con
  `progressLabel` legible y `canRetry` correcto.
- Errores nunca son HTML. La página de debug de Django se apaga
  para los endpoints `/api/`.

---

## 12. Lo que NO está en el POC (y dónde iría después)

- **Auth real.** Hoy no hay; en prod va JWT/OIDC en DRF.
- **Multi-tenant.** Cada Job pertenecería a un `tenant_id`.
- **Observabilidad.** Sentry, OpenTelemetry, Prometheus, logs
  estructurados. El POC tiene logs planos.
- **Rate limiting.** En prod, throttling DRF + WAF.
- **Pruebas E2E.** El POC tiene unit + integración por slice.
- **CI/CD.** Pipeline mínimo; en prod, build + tests + deploy
  automático con migraciones gestionadas.
- **Backups y retención.** Postgres managed con PITR.

---

## 13. Resumen de decisiones (cheatsheet)

| Decisión                           | Elegido           | Por qué                                      |
|------------------------------------|-------------------|----------------------------------------------|
| Framework backend                  | Django + DRF      | ORM + serializers + ecosistema               |
| Cola de tareas                     | Celery            | Routing por cola, reintentos, madurez        |
| Broker                             | Redis             | Simple, suficiente para POC                  |
| Persistencia                       | Postgres          | Relacional + JSON + transacciones            |
| Colas                              | cpu_heavy/io_llm/quick | Aísla CPU, I/O y rápidas               |
| LLM                                | Ollama llama3.1:8b | Local, gratis, JSON estructurado            |
| Frontend                           | React + Vite + TanStack Query | DX rápido, polling nativo         |
| Tiempo real                        | Polling adaptativo | `nextPollMs` desde backend                  |
| Shape de respuesta                 | BFF               | Un solo lugar para reglas de presentación    |
| Modelo Job/Extraction/Quote        | 1:1:1             | POC sin historial; migrable                  |
| Errores                            | Envelope uniforme | `{error:{code,message,details}}` siempre     |

---

## 14. Cierre

La arquitectura es deliberadamente conservadora: tecnologías
estándar, separaciones obvias, decisiones reversibles. Cada
elección está hecha para que el camino a producción sea de
"reemplazar piezas" (broker, LLM, auth) y no de "reescribir el
sistema". El BFF y la separación de colas son las dos decisiones
que más valor aportan a corto plazo y que más cuesta corregir
después si se hacen mal, por eso están desde el día uno.
