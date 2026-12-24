# Datalier Python SDK

Python client for [Datalier](https://theconcaveai.com) by Concave AI: ingest, transform, label, version, export,
govern, run pipelines and observe your models and data from code.

```bash
pip install datalier
```

## Quick start

```python
from datalier import DatalierClient

client = DatalierClient()            # reads DATALIER_API_KEY (and DATALIER_BASE_URL if you set it)
# or: DatalierClient(api_key="sk_...")

ds = client.upload("data.jsonl", name="support-chats", dataset_type="rlhf")
client.transform.transform_dataset(ds.id, steps=["validate", "dedup"])   # prepare
client.label(ds.id)                                                 # label (billed in credits)
client.versions.list_versions(ds.id)                                # versions and lineage
```

Create an API key in the web app under Settings. The default address is `https://app.theconcaveai.com`;
set `DATALIER_BASE_URL` or pass `base_url=` for another environment.

## What is in it

Every customer-facing area of the platform is a namespace. About 590 routes, each one a method:

| Namespace | Covers |
|---|---|
| `client.datasets` | create, list, inspect, profile, schema, columns, delete and restore |
| `client.transform` | validate, dedup, PII scan and redaction, chains, preview, apply, undo, schedules, held rows |
| `client.label` | AI pre-labelling, annotation tasks, review, quality, media and point-cloud tools |
| `client.versions` | snapshots, branches, merge, diff, rollback, lineage, lineage reports |
| `client.exports` | exports, destinations, release policy and approvals (read), shares |
| `client.governance` | scans, incidents, exceptions (request), data-subject requests, records, reports (read and verify) |
| `client.pipelines` | pipelines, runs, estimates, pause, resume, stop, `wait()`; recipes |
| `client.tasks` | one list of all background work, jobs, progress, notifications (read and mark) |
| `client.observe` | models, predictions, drift, performance, monitors, alerts, evaluations, remediation, fine-tuning |
| `client.sources` | storage sources, connections, export destinations, paging destinations |
| `client.account` | read only: balance, usage, overview, knowledge |

Every method is listed in [docs/REFERENCE.md](docs/REFERENCE.md). Anything not covered by a method can be
called with `client.request("GET", "/api/v1/...")`.

## Pipelines

```python
run = client.pipelines.run_now(pipeline_id, dataset_id=ds.id)
run = client.pipelines.wait(run["run_id"], on_progress=lambda r: print(r["progress"]["message"]))
if run["status"] == "complete":
    print("credits used", run["credits_used"])
else:
    print(run["status"], run["block_kind"], run["waiting_for"])   # a person must act in the web app
```

A pipeline must already be authorized by a person in the web app. The SDK can start, pause, resume and stop
runs of an authorized pipeline. It cannot authorize one, approve a gate, or approve extra credits.

## What API keys cannot do

These need a signed-in person. The platform refuses them for API keys (a 403 `PermissionDeniedError`), and the SDK
does not include them:

- buying credits, auto-reload, spend caps, billing details, billing requests, the billing portal
- creating, rotating or revoking API keys; inviting or changing members; workspace security policy
- changing the account: password, email, two-factor, sessions, deactivation, deletion
- decisions that carry a person's accountability: authorizing a pipeline, approving a pipeline gate or extra
  credits, approving or denying export and retrain approvals, deciding exceptions, issuing governance reports,
  governance review, signing post-market reports, freezing versions, legal holds, erasure for data-subject
  requests, accepting legal terms
- webhooks management, platform administration

Everything the SDK does is billed to your workspace credits exactly as in the web app, with the same spend caps.
`client.account.estimate(...)` and `client.pipelines.estimate(pipeline_id)` show the cost before you run.

## Errors, retries, paging

```python
from datalier import NotFoundError, PermissionDeniedError, InsufficientCreditsError, RateLimitError

try:
    client.versions.list_versions("bad-id")
except NotFoundError as e:
    print(e.status, e.message)
```

`AuthenticationError` (401), `InsufficientCreditsError` (402), `PermissionDeniedError` (403), `NotFoundError` (404),
`ConflictError` (409), `ValidationError` (400/422), `RateLimitError` (429, with `retry_after`), `ServerError` (5xx),
`ConnectionFailed`, `WaitTimeout`; all extend `DatalierError`.

Reads are retried with backoff on 429 and 502 to 504 and on connection problems. Writes are only retried when the
platform did not run them (429, 503, or failing to connect), so nothing is done twice.
`client.paginate(fn, ...)` iterates every item of a list call that takes `limit` and `offset`.

See [examples/](examples) for runnable scripts. To report a security problem see [SECURITY.md](SECURITY.md).

## Upgrading from 0.1 (now 2.0)

All 0.1 methods still work (`upload`, `transform`, `label`, `get_quality`, `snapshot`, `export`, ...).
`client.transform` and `client.label` are both callable (the old style) and namespaces (the new style).
The default address changed to `https://app.theconcaveai.com`.

## Developing

```bash
pip install -e . pytest
python -m pytest tests
```

The methods in `datalier/_api.py` are generated from the platform's route table and are not edited by hand.
