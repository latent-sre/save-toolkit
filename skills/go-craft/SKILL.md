---
name: go-craft
description: >-
  Write, refactor, modernize, or test Go in services, CLIs, libraries, and workers.
  Load before editing Go, including module upgrades and concurrent code. Triggers:
  'build this in Go', 'refactor this Go package', 'modernize this Go module',
  'test this Go worker'. Not for runtime-only operations; use incident-investigation for
  incident troubleshooting. Compose with api-craft for HTTP contracts.
argument-hint: "[Go code, package, or task]"
---

# Go craft

Group related behavior in packages. Export only what callers need. Prefer concrete types
and straightforward control flow. Define narrow interfaces in consuming packages when
substitution helps. Remove unnecessary layers and concurrency.

Compare the standard library, maintained modules, and existing code for correctness, clarity,
performance, and upkeep. Replace implementations or reorganize packages when the benefits
justify migration. Preserve caller contracts unless changes are authorized. Use `api-craft`
for HTTP contracts and `database-reliability` for schema migrations, query plans, and pool tuning.

## Establish the version boundary

- Follow `go.mod`, active `go.work`, build tags, CI, and deployment targets. The `go` directive
  sets the module's minimum Go version and language semantics. `toolchain` suggests a preferred
  compiler. File constraints can raise the language version or lower it as far as Go 1.21.
- For new modules and upgrades, verify the latest compatible Go and dependency releases
  against official sources. Explain constraints requiring older versions. Check whether
  dependency changes raise the minimum Go version. Preserve required `GOOS`, `GOARCH`,
  and cgo support.
- For modernization on Go 1.26+, preview `go fix -diff` on affected packages. Apply only
  in-scope transformations and inspect callers.

## Preserve Go contracts

- Before refactoring, identify exported callers, error matching through `errors.Is`/`errors.As`,
  ownership of shared slices/maps, and serialized or persisted data. Check nil versus empty values,
  aliasing and ordering when replacing custom code with standard-library operations.
- When choosing `encoding/json/v2` (Go 1.27+), test the actual wire or stored-data contract:
  nil slices/maps encode as empty arrays/objects by default, field matching is case-sensitive,
  `omitempty` uses JSON emptiness, and duplicate object names or invalid UTF-8 are rejected.
  `encoding/json` remains supported; adopting the v2 API is a behavior change to assess, not an
  automatic consequence of upgrading Go. From Go 1.27 `encoding/json` itself runs on the v2
  implementation: behavior is preserved but error text may differ, so check code and tests that
  match error strings. `GOEXPERIMENT=nojsonv2` at build time restores the old implementation while
  that opt-out exists.

## Own concurrent work

- Introduce concurrency for a concrete need. Give each goroutine an owner, termination path,
  and completion signal. Cancellation alone cannot confirm completion. Unblock and join
  canceled goroutines before releasing their resources. Test cancellation while waiting
  for capacity and during execution.
- Bound admission before spawning; a semaphore inside one goroutine per item still permits
  unbounded waiting goroutines. If using `errgroup`, `SetLimit` makes `Go` block for capacity
  without observing cancellation. Use cancellation-aware admission when the caller must stop
  promptly. The `WithContext` context is canceled when `Wait` returns, even on success; use the
  parent or a separately owned context for subsequent work.

## Go HTTP services

- **Timeouts and shutdown.** Bound header reads, body reads (`http.MaxBytesReader`), response
  writes, and idle connections according to the workload. Account for long uploads and streaming
  responses when choosing server-wide or per-request deadlines (`http.ResponseController` sets
  per-handler deadlines). Verify timing-sensitive behavior against a real listener. Use
  `signal.NotifyContext` with deadline-bounded `srv.Shutdown`, and wire `BaseContext` when
  in-flight handlers (such as streaming/SSE) need cancellation during shutdown (`srv.Shutdown`
  alone does not cancel `r.Context()`).
- **Middleware and CSRF.** Keep the router unless replacing it solves a concrete problem.
  Check authentication, authorization, and browser protections across the full handler chain,
  including routes outside framework middleware. `http.CrossOriginProtection` requires Go 1.25+.
- **Databases.** With PostgreSQL `pgx`/`pgxpool`, propagate request cancellation and bound
  pool size. For SQL Server, `github.com/microsoft/go-mssqldb` works without ODBC. Configure
  TLS encryption and certificate verification explicitly. Bound `database/sql` open and idle
  connections and connection lifetime. `sqlc` supports PostgreSQL and SQL Server (`engine: mssql`
  with `go-mssqldb`); verify target-schema type coverage (for example, SQL Server alias types map
  to `any`) before adopting.

## Verify the changed behavior

- Run the project's format, vet and test checks on affected packages and callers. For a claimed
  minimum Go version, test with that toolchain and automatic toolchain switching disabled
  (`GOTOOLCHAIN=local`); check required build tags and platform variants. Use `go test -race` for
  changed shared state on a supported target; it checks executed paths, not every possible schedule.
- When dependency or workspace changes could affect a module that ships independently,
  build or test it from its module directory with `GOWORK=off`. Verify workspace-only
  modules in their supported workspace.
- On Go 1.25+, use `testing/synctest.Test` for suitable time/concurrency tests instead of sleeps
  that guess when a goroutine has progressed. `synctest.Wait` means other bubble goroutines are
  durably blocked, not finished. Keep real network I/O out of fake-time assumptions; test that
  integration separately. Verify the cancellation and completion conditions themselves.
