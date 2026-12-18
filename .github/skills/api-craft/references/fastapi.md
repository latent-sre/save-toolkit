# FastAPI and SQLAlchemy

Check the project's FastAPI, Pydantic, Starlette, and SQLAlchemy versions before editing.

- **OpenAPI.** Check custom operation IDs (`generate_unique_id_function`), generic page model
  names, and `separate_input_output_schemas`. In Pydantic v2, a nullable field without a
  default is still required. If a streaming route emits `itemSchema` in a 3.1 document,
  verify that the client generator preserves the event type.
- **Handlers & routing:** A returned `Response` bypasses response-model validation/serialization. Attach
  auth dependencies to protected routers and enforce object/collection authorization in handlers. Map
  Starlette `HTTPException` (including 404/405), `RequestValidationError`, and unexpected errors to
  the service error contract without leaking internal exceptions or submitted secrets. Use
  `APIRouter(strict_content_type=False)` only on endpoints that must accept headerless JSON. Keep
  middleware streaming-compatible (do not buffer whole responses).
- **Lifespan & proxies:** Put shared HTTP clients and pools in `lifespan=` on `app.state`, closing after
  `yield` (`on_event` hooks do not run when `lifespan` is used). Use `--root-path` behind path prefixes,
  scope `--forwarded-allow-ips` strictly to trusted proxies (`'*'` only when ingress strips client-supplied
  forwarded headers **and** the Uvicorn port is network-isolated from untrusted clients and lateral
  peers), align Uvicorn graceful shutdown timeout inside the deploy deadline, and budget DB
  connection pools across `--workers N` / `WEB_CONCURRENCY`.
- **SQLAlchemy & drivers:** For async drivers, use one `AsyncSession` per request/task with
  `expire_on_commit=False` and eagerly load response data before returning (prevents `MissingGreenlet`).
  Keep the repo's existing driver; for new setups, PostgreSQL uses `postgresql+psycopg` (psycopg 3,
  sync or async), and SQL Server uses sync `mssql+mssqlpython` (SQLAlchemy 2.1, no ODBC manager
  needed—use sync `Session` in `def` routes/threadpool, never inside `async def`, sizing pools
  against AnyIO's threadpool and worker count) or async `mssql+aioodbc` (requires Microsoft's host
  ODBC driver).
- **Tests.** Verify initialization when tests depend on startup resources.
  `with TestClient(app) as client:` and `schemathesis.openapi.from_asgi(schema_path, app)`
  each manage lifespan. Avoid wrapping either in a second lifespan manager.
  `schemathesis.openapi.from_dict(app.openapi())` loads only the schema. Bare `TestClient(app)`
  and HTTPX `ASGITransport` skip lifespan. With HTTPX, use `asgi_lifespan.LifespanManager`
  when needed. On FastAPI or Pydantic upgrades, test omitted booleans, empty scalar forms,
  and unselected files.
