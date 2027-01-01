# Changelog

All notable changes to **AlegraPy** are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## Versioning

- **While on `0.y.z`**: a `MINOR` bump (`0.1` -> `0.2`) **may** include breaking changes (always listed under **Breaking changes**); a `PATCH` bump (`0.1.0` -> `0.1.1`) contains fixes only.
- **From `1.0.0` onward**: breaking changes appear only in `MAJOR` releases; deprecations are announced at least one `MINOR` release before removal with a warning.
- **Planned for `1.0.0`**: remove the `alegra` compatibility shim and the legacy global `session`, and rename the `"alegra"` logger.
- **Pinning recommendation**: pin `AlegraPy>=0.11,<0.12` until `1.0.0`.

## [Unreleased]

## [0.11.0] - 2026-12-31

Compared against `0.10.1`. No breaking changes.

### Added

- `Bills.create_once()` and `Bills.reconcile()`: create a bill or support document at most once per dedup key, with the same contract as `Payments`.
- `number_templates` accepts `document_type="supportDocument"`.

## [0.10.1] - 2026-12-30

Compared against `0.10.0`.

### Fixed

- File uploads (`add_attachment()` on every resource, `company.upload_logo()`) are now sent as `multipart/form-data`. The client session's `Content-Type: application/json` was merged back into the request, so Alegra found no file and answered HTTP 400 "El archivo adjunto es un campo obligatorio" (code 1702).

## [0.10.0] - 2026-11-23

Compared against `0.9.1`. No breaking changes.

### Added

- Opt-in `with_outcome: bool = False` keyword argument on `Invoices.create_once()`, `Payments.create_once()`, `IncomeDebitNotes.create_once()`, and `InventoryAdjustments.create_once()`. When `True`, returns a `CreateOnceResult(record, outcome)` named tuple where `outcome` is a `CreateOnceOutcome` (`"created"`, `"existing"`, or `"recovered"`), allowing callers to tell a newly created document apart from one that already existed.
- Exported `CreateOnceOutcome` and `CreateOnceResult` from `alegrapy`.

## [0.9.1] - 2026-11-23

Compared against `0.9.0`.

### Fixed

- `add_attachment()` (every resource that inherits it: invoices, items, contacts, bills, remissions, item categories, ...) now sends the file part with its MIME type, guessed from the file name (`application/octet-stream` when unknown). Without it Alegra answered HTTP 400 "El archivo adjunto es un campo obligatorio".

## [0.9.0] - 2026-11-23

Compared against `0.8.0`. No breaking changes.

### Added

- `client.inventory_adjustments` (`InventoryAdjustments`) with validated `create`/`update`, `list`, `iter_all`, `reconcile`, `create_once`, and `numerations` (`InventoryAdjustmentNumerations`).
- Maintainer probe `scripts/probe_inventory_adjustment.py` (not shipped in wheel/sdist).

## [0.8.0] - 2026-11-23

Compared against `0.7.0`.

### Breaking changes

- **Ordering is rejected on number templates and customer debit notes**: `NumberTemplates.list`/`iter_all` and `IncomeDebitNotes.list`/`iter_all` now raise `ValueError` (with no request) when given `order_field` or `order_direction`; before, they were forwarded unvalidated. Neither endpoint documents ordering. This matches `DebitNotes` and `Terms`. Remove those arguments to migrate.

### Added

- `IncomeDebitNotes.create_once()` and `IncomeDebitNotes.reconcile()` for duplicate-safe customer debit note creation scoped by `date`.
- `AlegraLookupIncompleteError` (subclass of `AlegraAPIError`) raised when a day-scoped lookup finds no match and hits `max_pages` without exhausting the day (a match is returned even if the scan stopped early).

## [0.7.0] - 2026-11-22

Compared against `0.6.0`. No breaking changes.

### Added

- `client.bills` (`Bills`): `list`, `iter_all`, `close`, `add_comment`, `delete_attachment`, and inherited `read`/`create`/`update`/`delete`/`add_attachment` on `/bills`.
- `client.debit_notes` (`DebitNotes`): supplier debit notes on `/debit-notes` (`list`, `iter_all`, and CRUD).
- `client.remissions` (`Remissions`): `/remissions` with `open`, `void`, `delete_attachment`, and CRUD.
- `client.warehouses` (`Warehouses`): `/warehouses` with `list`, `iter_all`, and CRUD.
- `client.price_lists` (`PriceLists`): `/price-lists` with `list`, `iter_all`, and validated `create`/`update`.
- `client.item_categories` (`ItemCategories`): `/item-categories` with `delete_attachment`, `list`, `iter_all`, and CRUD.
- `client.terms` (`Terms`): `/terms` with non-paginated `list(fields=None)`, single-call `iter_all`, and CRUD.

### Changed

- `WebhookEvent.fetch(client)` now resolves `*-bill` events via `client.bills.read(resource_id)`.

## [0.6.0] - 2026-11-22

Compared against `0.5.1`. No breaking changes.

### Added

- `client.webhooks` (`Webhooks`): `list(page=None)`, `get(id)`, `create(event, url)`, `update(id, url)`, and `delete(id)` on `/webhooks/subscriptions`.
- Typed webhook event parser: `WebhookEventType`, `WebhookEvent` (with `fetch(client)`), `parse_webhook(body)`, and `AlegraWebhookError`.

## [0.5.1] - 2026-11-22

Compared against `0.5.0`.

### Fixed

- `Invoices.annul()` sends each item tax as an `{"id": ...}` object in the annulment credit note. Alegra rejected the bare ids previously sent (HTTP 400 "Se debe enviar el parametro id para cada impuesto"), so `annul()` failed for every invoice with taxed items.

## [0.5.0] - 2026-11-22

Compared against `0.4.0`. No breaking changes.

### Added

- `client.company.upload_logo(file_path)` to upload an `image/*` company logo via `POST /company/attachment`.
- `CreditNotes.reconcile(..., *, date=None)` optional keyword-only `date` parameter (`datetime.date` or strict `YYYY-MM-DD` string) to narrow the first lookup pass via the server `date` filter.
- `client.income_debit_notes` (`IncomeDebitNotes`): `list`, `iter_all`, `void`, and standard `read`/`create`/`update`/`delete` on `/income-debit-notes`.
- Maintainer probe `scripts/probe_debit_note_marker.py` (not shipped in wheel/sdist) to test `observations` marker persistence and pagination on `/income-debit-notes`.

### Changed

- Credit-note dedup lookup (`CreditNotes.reconcile` and `Invoices.annul`) now sends `client_id` and, when a date is present (for `Invoices.annul`, the credit note's date, today by default), `date` as server filters (falling back to the scan without `date` if not found) while keeping the client-side `client_id` re-check.

## [0.4.0] - 2026-11-22

Compared against `0.3.2`. No breaking changes.

### Added

- `client.number_templates` (`NumberTemplates`): `list(document_type=...)`, `iter_all(document_type=...)`, `default(document_type="invoice")`, and standard `read`/`create`/`update`/`delete` on `/number-templates`.
- `client.company` (`Company`): singleton `get(fields=None)` and `update(params)` on `/company`.

## [0.3.2] - 2026-11-22

Compared against `0.3.1`.

### Fixed

- `PurchaseOrders.add_comment()` raises `AlegraNotFoundError` (code 37009) or `AlegraAPIError` when Alegra answers HTTP 2xx with an error body, instead of returning that body as a result.

## [0.3.1] - 2026-11-21

Compared against `0.3.0`.

### Changed

- Reverted the 0.3.0 deprecation of `Estimates.void`, `Estimates.open`, `PurchaseOrders.send_email` and `PurchaseOrders.add_comment`: a live check showed their endpoints exist; they no longer emit `FutureWarning`.

## [0.3.0] - 2026-11-21

Compared against `0.2.0`.

### Breaking changes

- **Methods on undocumented endpoints emit `FutureWarning`**: `Estimates.void`, `Estimates.open`, `PurchaseOrders.send_email` and `PurchaseOrders.add_comment` now warn once per process. Test suites that run with `-W error` (or `filterwarnings = error`) will fail until they stop calling them or filter the warnings (see the legacy migration guide).
- **`Invoices.create_once` validates `params["date"]`**: a present value that is not a `datetime.date` or a strict `YYYY-MM-DD` string now raises `ValueError` before any request is sent. Alegra already rejected such values; only the error type and timing change.

### Added

- `Invoices.reconcile(..., *, date=None)` optional keyword-only `date` parameter (`datetime.date` or strict `YYYY-MM-DD` string) to narrow the first lookup pass via the server `date` filter.
- Maintainer script `scripts/measure_list_latency.py` (not shipped in wheel/sdist) to measure `GET /invoices` listing latency.

### Changed

- Invoice dedup lookup (`Invoices.create_once`) now validates `params["date"]` when present and passes it to `Invoices.reconcile`, scanning that day's invoices first before falling back to the newest unfiltered window. Invalid `params["date"]` values now raise `ValueError` before any request is sent.

### Deprecated

- **Methods on undocumented Alegra endpoints** (emit a once-per-process `FutureWarning`, planned for removal in `1.0.0`):
  - `Estimates.void(id)` (`POST /estimates/{id}/void`).
  - `Estimates.open(id)` (`POST /estimates/{id}/open`).
  - `PurchaseOrders.send_email(id, ...)` (`POST /purchase-orders/{id}/email`).
  - `PurchaseOrders.add_comment(id, text)` (`POST /purchase-orders/{id}/comments`; comments are documented only on bills).

## [0.2.0] - 2026-11-21

Compared against `0.1.0`.

### Breaking changes

- **Legacy global API emits `FutureWarning`**: code that still uses the global `session`, `default_client`, or resources without an explicit `AlegraClient` now warns once per feature. Test suites that run with `-W error` (or `filterwarnings = error`) will fail until they migrate to `AlegraClient` or filter the warnings (see the legacy migration guide).
- **`session.create_auth()` is a no-op**: it no longer writes an `Authorization` header into `session.headers`. Requests were already authenticated per request, so only code that read `session.headers["Authorization"]` directly is affected.

### Added

- **Duplicate-safe payment creation**: `payments.create_once()` and `payments.reconcile()` reusing the `observations` dedup-marker flow (with optional `client` and `type` filtering).
- **Electronic stamping (DIAN emission) API**: `invoices.stamp(ids)`, `invoices.stamp_status(id)`, and `invoices.wait_until_stamped(id, timeout=60.0, interval=2.0)`, along with typed `StampState`, `StampStatus`, `StampResult`, and `AlegraStampTimeoutError`.

### Deprecated

- **Legacy global `session` and `default_client`** (emits a once-per-process `FutureWarning`, planned for removal in `1.0.0`):
  - Assigning attributes on `session` (`session.user = ...`, `session.token = ...`, `session.url = ...`, `session.timeout = ...`, `session.retry = ...`, etc.).
  - Calling `session.query()` or `session.create_auth()`.
  - Accessing `alegrapy.session.default_client`.
  - Instantiating resources without an explicit `AlegraClient` (e.g. `invoices()`, `Contacts()`).
  - Sending requests with an `AlegraClient` that falls back to `session.user`/`session.token` or non-default `session.url`/`session.timeout`/`session.retry`.

### Security

- `session.create_auth()` no longer encodes or stores an `Authorization` header in the global `session.headers` dictionary (and removes any stale `Authorization` key defensively).

## [0.1.0] - 2026-11-20

Compared against the previous PyPI release (`0.0.4`).

### Breaking changes

Read this section first when upgrading from `0.0.4`:

- **Import name changed to `alegrapy`**: replace `import alegra` with `import alegrapy`. The old `alegra` package name remains as a compatibility shim that emits a `FutureWarning` and will be removed in `1.0.0`.
- **Python 3.10+ required**: `requires-python` is now `>=3.10` (dropped Python `<3.10`).
- **Updated runtime dependency**: requires `requests>=2.32,<3` (older `requests` versions have known CVEs).
- **Errors now raise typed exceptions**: non-2xx responses and transport failures raise typed `AlegraAPIError` subclasses instead of logging and returning `None` from the legacy `session.query`. Catch `AlegraAPIError` (or a specific subclass) instead of checking for `None`.
- **Legacy `actions.delete` sends a real `DELETE`**: previously `actions.delete` sent a `GET` request (no effect); it now sends an HTTP `DELETE`. Audit any existing calls to `delete()` before upgrading.
- **No automatic `alegra.log` file**: the library no longer calls `logging.basicConfig` or writes `alegra.log`. It logs to the named logger `"alegra"` with no handler attached; configure logging in your application. The logger name remains `"alegra"` through `0.1.x`.
- **Retries enabled by default**: `AlegraClient` defaults to `RetryPolicy()` (`max_retries=2` for transient failures). Disable retries with `RetryPolicy(max_retries=0)`. `POST` requests are retried only when `request_not_sent` is `True` (or on `429` when included in `retry_statuses`).
- **HTTPS and input validation enforced**: base URLs must use `https` (`http` is allowed only for loopback hosts `localhost`, `127.0.0.1`, `::1`); resource IDs are validated before building URLs; explicit `AlegraClient` credentials are never mixed with the global `session`.
- **`invoices.void(id, cause=None)`**: gains an optional `cause` parameter. For electronic invoices, use `invoices.annul()` instead.

### Added

- **Per-tenant `AlegraClient`**: thread-safe client for multi-tenant applications with a documented thread-safety contract, `close()`, and context-manager support (`with AlegraClient(...) as client:`).
- **Typed exception hierarchy**: `AlegraAuthError`, `AlegraNotFoundError`, `AlegraValidationError`, `AlegraRateLimitError`, `AlegraServerError`, `AlegraConnectionError`, `AlegraTimeoutError`, `AlegraFileNotAvailableError`, `AlegraStampError`, `AlegraAlreadyAnnulledError`, and `AlegraUnverifiedCreateError` (all subclassing `AlegraAPIError`), plus `AlegraAPIError.request_not_sent` and `AlegraUnverifiedCreateError.to_dict()`.
- **Configurable retries**: `RetryPolicy` with exponential backoff, jitter, and `Retry-After` / `X-Rate-Limit-Reset` header handling.
- **Lazy pagination**: `iter_all(max_items=None, page_size=30, **filters)` across resources.
- **Exact search helpers**: `contacts.find_by_identification()` and `items.find_by_reference()`.
- **Duplicate-safe invoice creation**: `invoices.create_once()`, `invoices.reconcile()`, `make_dedup_key()`, and `make_dedup_key_from()`.
- **Invoice PDF and XML downloads**: `invoices.get_pdf()`, `invoices.get_xml()`, `invoices.download_pdf()`, and `invoices.download_xml()`.
- **Credit notes and electronic invoice annulment**: `client.credit_notes` (`CreditNotes`, `reconcile()`), `CreditNoteType`, `CreditNoteOperationType`, and `invoices.annul()`.
- **Packaging and documentation**: PEP 561 `py.typed` marker and MkDocs documentation site.

### Security

- Enforce HTTPS-only base URLs (allowing plain `http` only for loopback hosts) and reject URLs containing embedded credentials.
- Validate resource IDs before constructing request URLs to prevent path traversal and injection.
- Never log request/response bodies, `Authorization` headers, tokens, or signed URL query parameters.
- Never send Alegra credentials to CDN or S3 file hosts when downloading invoice PDFs/XMLs; validate every redirect hop manually (`https` required) and write downloads without clobbering existing files when `overwrite=False`.
- Reject all cookies on each client's HTTP session (`DefaultCookiePolicy`), so no server-set state is shared between requests or threads using the same client (each `AlegraClient` already has its own session).
