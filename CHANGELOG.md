# Changelog

## 2.0.2
- `client.wait_for_job(job_id)` waits for a labelling, export or drift job.
- `from datalier import Client` works as a short name for `DatalierClient`.

## 2.0.1
- Package description updated.

## 2.0.0
- Every customer-facing platform area as a namespace (about 590 routes): datasets, transform, label, versions,
  exports, governance, pipelines, tasks, observe (all of Observability), sources, account (read only).
- Typed errors, automatic retries with backoff, `pipelines.wait()`, `paginate()`, file uploads for predictions and
  drift data, `request()` escape hatch.
- Reads `DATALIER_API_KEY` and `DATALIER_BASE_URL`.
- Billing changes, keys, members, account settings and human approvals are not available to API keys; the platform
  refuses them server side as well.
- Default address is now `https://app.theconcaveai.com`. Personal details and stray text removed from the package.
- Python 3.9 or newer.

## 0.1.0
- First release: upload, transform, label, quality, versions, export, drift basics.
