"""
Datalier by Concave AI — Python SDK

pip install datalier

Usage:
    from datalier import DatalierClient

    client = DatalierClient(api_key="sk_concave_...", base_url="http://localhost:8000")

    dataset = client.upload("data.jsonl", dataset_type="rlhf")
    client.transform(dataset.id)
    client.label(dataset.id)
    quality = client.get_quality(dataset.id)
    client.approve(dataset.id)
    client.snapshot(dataset.id)
    url = client.export(dataset.id, fmt="dpo")
"""
import functools
from json import dumps as json_dumps
import os
from dataclasses import dataclass, field
from typing import Any, Iterator, List, Optional

from ._version import __version__
from ._api import NAMESPACES
from ._http import Transport, fill_path
from .errors import AuthenticationError
from .helpers import Pipelines


@dataclass
class DatasetInfo:
    id: str
    name: str
    type: str
    status: str
    file_format: str
    row_count: int
    schema: dict = field(default_factory=dict)


@dataclass
class QualityInfo:
    dataset_id: str
    kappa: float
    gold_accuracy: float
    bias_score: float
    overall_status: str
    automation_rate: float = 0.0


@dataclass
class ModelInfo:
    model_id: str
    name: str
    status: str
    drift_score: float = 0.0


class DatalierClient:
    """
    Datalier by Concave AI - SDK client.

        from datalier import DatalierClient
        client = DatalierClient()                      # reads DATALIER_API_KEY (and DATALIER_BASE_URL if set)
        client = DatalierClient(api_key="sk_concave_...")

    Every area of the platform is a namespace on the client:

        client.datasets   client.transform   client.label     client.versions   client.exports
        client.governance client.pipelines   client.tasks     client.observe    client.sources
        client.account    (read only: balance, usage, overview)

    Things that move money or make a person's decision (buying credits, auto-reload, spend caps, billing
    details, API keys, members, account settings, approvals, signing, authorising a pipeline) are not
    available to API keys. The platform refuses them for keys as well as the SDK leaving them out.
    Everything the SDK does is billed to your workspace credits exactly as in the web app.
    """

    DEFAULT_BASE_URL = "https://app.theconcaveai.com"

    def __init__(self, api_key: Optional[str] = None, base_url: Optional[str] = None,
                 timeout: float = 120.0, max_retries: int = 3):
        api_key = api_key or os.environ.get("DATALIER_API_KEY")
        if not api_key:
            raise AuthenticationError("No API key. Pass api_key=... or set the DATALIER_API_KEY environment variable.")
        self.api_key = api_key
        self.base_url = (base_url or os.environ.get("DATALIER_BASE_URL") or self.DEFAULT_BASE_URL).rstrip("/")
        self._t = Transport(api_key, self.base_url, timeout, max_retries, f"datalier-python/{__version__}")
        self._client = self._t._http          # kept for code written against 0.1.x
        legacy = {n: functools.partial(getattr(DatalierClient, n), self) for n in ("transform", "label")}
        for name, cls in NAMESPACES.items():
            if name == "pipelines":
                cls = Pipelines
            if name in legacy:
                # client.transform(...) and client.label(...) worked in 0.1.x as methods. The namespace stays callable so both styles work.
                cls = type(cls.__name__, (cls,), {"__call__": lambda ns, *a, _f=legacy[name], **k: _f(*a, **k)})
            setattr(self, name, cls(self))
        self.datasets.upload = self.upload

    # ---- low level ---------------------------------------------------------------------------------------

    def _call(self, method: str, path: str, path_values: dict, query: Optional[dict] = None, body: Any = None,
              raw_body: bool = False) -> Any:
        url = fill_path(path, path_values or {})
        params = {k: v for k, v in (query or {}).items() if v is not None} or None
        if isinstance(body, dict) and not raw_body:
            body = {k: v for k, v in body.items() if v is not None}
        elif isinstance(body, dict):
            body = {k: v for k, v in body.items() if v is not None}
        return self._t.send(method, url, params=params, json=body)

    def _call_multipart(self, method: str, path: str, path_values: dict, query: Optional[dict] = None,
                        fields: Optional[dict] = None, files: Optional[dict] = None) -> Any:
        """A file upload. A file argument may be a path, a list of paths, an open binary file, or (name, bytes)."""
        url = fill_path(path, path_values or {})
        params = {k: v for k, v in (query or {}).items() if v is not None} or None
        data = {k: (json_dumps(v) if isinstance(v, (dict, list)) else str(v).lower() if isinstance(v, bool) else v)
                for k, v in (fields or {}).items() if v is not None}
        opened, parts = [], []
        try:
            for field, val in (files or {}).items():
                for item in (val if isinstance(val, list) else [val]):
                    if isinstance(item, (str, os.PathLike)):
                        fh = open(item, "rb")
                        opened.append(fh)
                        parts.append((field, (os.path.basename(str(item)), fh)))
                    elif isinstance(item, tuple):
                        parts.append((field, item))
                    else:
                        parts.append((field, (os.path.basename(getattr(item, "name", "upload")), item)))
            return self._t.send(method, url, params=params, data=data or None, files=parts)
        finally:
            for fh in opened:
                fh.close()

    def request(self, method: str, path: str, params: Optional[dict] = None, json: Any = None) -> Any:
        """Call any platform route directly. The platform applies the same rules to API keys as everywhere."""
        if not path.startswith("/"):
            path = "/" + path
        return self._t.send(method, path, params=params, json=json)

    def _request(self, method: str, path: str, **kwargs) -> Any:
        return self._t.send(method, path, params=kwargs.get("params"), json=kwargs.get("json"),
                            data=kwargs.get("data"), files=kwargs.get("files"))

    def close(self):
        self._t.close()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def wait_for_job(self, job_id: str, timeout: float = 1800, poll_interval: float = 3,
                     on_progress=None) -> Any:
        """Wait for a background job (labelling, an export, a drift check) and return its final state.
        Raises WaitTimeout when `timeout` seconds pass; the job keeps running on the platform."""
        import time
        from .errors import WaitTimeout
        deadline = time.monotonic() + timeout
        while True:
            job = self.request("GET", f"/api/v1/jobs/{job_id}")
            if on_progress:
                on_progress(job)
            if job.get("status") in ("complete", "completed", "failed", "stopped", "cancelled", "canceled"):
                return job
            if time.monotonic() >= deadline:
                raise WaitTimeout(f"Job {job_id} is still {job.get('status')} after {timeout:.0f}s", detail=job)
            time.sleep(poll_interval)

    def paginate(self, fn, *args, page_size: int = 100, key: Optional[str] = None, **kwargs) -> Iterator[Any]:
        """Iterate every item of a list call that takes limit/offset, e.g.
        `for t in client.paginate(client.tasks.list_tasks, days=30)`. `key` names the list inside the response
        when it is not itself a list."""
        offset = 0
        while True:
            page = fn(*args, limit=page_size, offset=offset, **kwargs)
            items = page if isinstance(page, list) else (page.get(key) if key else next((v for v in page.values() if isinstance(v, list)), []))
            for it in items or []:
                yield it
            if not items or len(items) < page_size:
                return
            offset += page_size

    # ─── Layer 1: Ingest ──────────────────────────────────────────────────────

    def upload(self, filepath: str, name: str = None,
               dataset_type: str = "generic") -> DatasetInfo:
        """Upload a local file and create a new dataset."""
        with open(filepath, "rb") as f:
            filename = filepath.split("/")[-1]
            result = self._request(
                "POST", "/api/v1/datasets/upload",
                data={"name": name or filename, "dataset_type": dataset_type},
                files={"file": (filename, f)},
            )
        return DatasetInfo(
            id=result["dataset_id"],
            name=result["name"],
            type=dataset_type,
            status=result["status"],
            file_format=result["file_format"],
            row_count=result["row_count"],
            schema=result.get("schema_json", {}),
        )

    def get_dataset(self, dataset_id: str) -> DatasetInfo:
        """Get dataset details."""
        d = self._request("GET", f"/api/v1/datasets/{dataset_id}")
        return DatasetInfo(
            id=d["id"], name=d["name"], type=d.get("type", "generic"),
            status=d["status"], file_format=d.get("file_format", ""),
            row_count=d.get("row_count", 0), schema=d.get("schema_json", {}),
        )

    # ─── Layer 2: Prepare ─────────────────────────────────────────────────────

    def transform(self, dataset_id: str,
                  steps: Optional[List[str]] = None) -> dict:
        """
        Run the data preparation pipeline.
        Returns full results: validation report, dedup stats, PII findings.
        """
        steps = steps or ["validate", "dedup", "pii_scan"]
        return self._request(
            "POST", f"/api/v1/datasets/{dataset_id}/transform",
            json={"steps": steps},
        )

    def get_profile(self, dataset_id: str) -> dict:
        """Get data profile — column types, null rates, unique counts."""
        return self._request("GET", f"/api/v1/datasets/{dataset_id}/profile")

    def get_pii_report(self, dataset_id: str) -> dict:
        """Get PII detection report with findings per field."""
        return self._request("GET", f"/api/v1/datasets/{dataset_id}/pii")

    def redact(self, dataset_id: str, fields: List[str],
               method: str = "mask") -> dict:
        """Redact PII fields. method: 'mask' | 'hash' | 'remove'"""
        return self._request(
            "POST", f"/api/v1/datasets/{dataset_id}/redact",
            json={"fields": fields, "method": method},
        )

    # ─── Layer 3: Label ───────────────────────────────────────────────────────

    def label(self, dataset_id: str, dataset_type: str = "rlhf",
              rlaif_model: str = "gpt-4o-mini",
              confidence_threshold: float = 0.85,
              min_kappa: float = 0.70) -> dict:
        """
        Start the RLAIF pre-labeling pipeline.
        Returns: total_tasks, ai_labeled, human_review, automation_rate.
        """
        return self._request(
            "POST", f"/api/v1/datasets/{dataset_id}/label",
            json={
                "type":                 dataset_type,
                "rlaif_model":          rlaif_model,
                "confidence_threshold": confidence_threshold,
                "min_kappa":            min_kappa,
            },
        )

    def get_quality(self, dataset_id: str) -> QualityInfo:
        """Get real-time quality metrics: kappa, gold accuracy, bias score."""
        q = self._request("GET", f"/api/v1/datasets/{dataset_id}/quality")
        return QualityInfo(
            dataset_id=q.get("dataset_id", dataset_id),
            kappa=q.get("kappa", -1.0),
            gold_accuracy=q.get("gold_accuracy", 0.0),
            bias_score=q.get("bias_score", 0.0),
            overall_status=q.get("overall_status", "pending_reviews"),
            automation_rate=q.get("automation_rate", 0.0),
        )

    def list_tasks(self, dataset_id: str,
                   status: Optional[str] = None) -> dict:
        """List tasks, optionally filtered by status (e.g. 'human_review')."""
        params = {}
        if status:
            params["status"] = status
        return self._request("GET", f"/api/v1/datasets/{dataset_id}/tasks",
                              params=params)

    def submit_review(self, dataset_id: str, task_id: str,
                      label: dict, reasoning: str = "") -> dict:
        """Submit a human annotation for a task."""
        body = {"label": label}
        if reasoning:
            body["reasoning"] = reasoning
        return self._request(
            "PUT", f"/api/v1/datasets/{dataset_id}/tasks/{task_id}",
            json=body,
        )

    def approve(self, dataset_id: str) -> dict:
        """Approve a labeled dataset — marks it ready for versioning."""
        return self._request(
            "POST", f"/api/v1/datasets/{dataset_id}/label/approve"
        )

    # ─── Layer 4: Version ─────────────────────────────────────────────────────

    def snapshot(self, dataset_id: str, bump: str = "minor") -> dict:
        """
        Create an immutable versioned snapshot.
        Returns: version, snapshot_hash, row_count, lineage_summary.
        """
        return self._request(
            "POST", f"/api/v1/datasets/{dataset_id}/snapshot",
            params={"bump": bump},
        )

    def list_versions(self, dataset_id: str) -> dict:
        """List all versions with quality scores."""
        return self._request("GET", f"/api/v1/datasets/{dataset_id}/versions")

    def get_lineage(self, dataset_id: str, version: str) -> dict:
        """Get full provenance for a dataset version."""
        return self._request(
            "GET", f"/api/v1/datasets/{dataset_id}/versions/{version}/lineage"
        )

    def rollback(self, dataset_id: str, version: str) -> dict:
        """Rollback the active dataset to a previous version."""
        return self._request(
            "POST", f"/api/v1/datasets/{dataset_id}/rollback/{version}"
        )

    def diff(self, dataset_id: str, version_a: str, version_b: str) -> dict:
        """Compare two versions — shows added, removed, unchanged rows."""
        return self._request(
            "GET", f"/api/v1/datasets/{dataset_id}/diff/{version_a}/{version_b}"
        )

    def export(self, dataset_id: str, fmt: str = "jsonl",
               version: Optional[str] = None) -> str:
        """
        Export in training-ready format.
        fmt: 'jsonl' | 'dpo' | 'conll' | 'coco' | 'csv' | 'json'
        Returns the download URL.
        """
        params: dict = {"format": fmt}
        if version:
            params["version"] = version
        result = self._request(
            "POST", f"/api/v1/datasets/{dataset_id}/export",
            params=params,
        )
        return result["download_url"]

    # ─── Layer 5: Observe ─────────────────────────────────────────────────────

    def register_model(self, name: str,
                       trained_on_dataset_id: Optional[str] = None,
                       trained_on_version: Optional[str] = None,
                       min_accuracy: float = 0.80,
                       max_drift_psi: float = 0.15) -> ModelInfo:
        """Register a trained model for performance monitoring."""
        result = self._request(
            "POST", "/api/v1/models/register",
            json={
                "name":                  name,
                "trained_on_dataset_id": trained_on_dataset_id,
                "trained_on_version":    trained_on_version,
                "min_accuracy":          min_accuracy,
                "max_drift_psi":         max_drift_psi,
            },
        )
        return ModelInfo(
            model_id=result["model_id"],
            name=result["name"],
            status=result["status"],
        )

    def submit_metrics(self, model_id: str, **metrics) -> dict:
        """
        Submit performance metrics from your training platform.
        Accepts any keyword args: accuracy=0.89, f1=0.85, loss=0.31, etc.
        Automatically detects degradation and triggers re-labeling plan.
        """
        return self._request(
            "POST", f"/api/v1/models/{model_id}/metrics",
            json=metrics,
        )

    def ingest_webhook(self, model_id: str, payload: dict,
                       source: str = "auto") -> dict:
        """
        Push metrics from MLflow, W&B, HuggingFace Evaluate, or generic.
        source: 'auto' | 'mlflow' | 'wandb' | 'huggingface' | 'generic'
        """
        return self._request(
            "POST", f"/api/v1/models/{model_id}/webhook-ingest",
            json={"source": source, "payload": payload},
        )

    def submit_drift(self, model_id: str,
                     training_distribution: dict,
                     production_distribution: dict) -> dict:
        """Submit training vs production distributions for PSI drift analysis."""
        return self._request(
            "POST", f"/api/v1/models/{model_id}/drift",
            json={
                "training_distribution":   training_distribution,
                "production_distribution": production_distribution,
            },
        )

    def get_drift(self, model_id: str) -> dict:
        """Get latest drift score and history for a model."""
        return self._request("GET", f"/api/v1/models/{model_id}/drift")

    def get_performance(self, model_id: str) -> dict:
        """Get full performance history with trend analysis."""
        return self._request("GET", f"/api/v1/models/{model_id}/performance")

    def trigger_relabel(self, model_id: str,
                        categories: Optional[List[str]] = None) -> dict:
        """Generate a re-labeling plan and get step-by-step loop instructions."""
        body = {}
        if categories:
            body["categories"] = categories
        return self._request(
            "POST", f"/api/v1/models/{model_id}/trigger-relabel",
            json=body,
        )

    def get_relabel_jobs(self, model_id: str) -> dict:
        """Get full re-labeling job history for a model."""
        return self._request(
            "GET", f"/api/v1/models/{model_id}/relabel-jobs"
        )

    def dashboard(self) -> dict:
        """Platform-wide health dashboard — all models, alerts, quality."""
        return self._request("GET", "/api/v1/observe/dashboard")


# Alias for backwards compatibility
ConcaveClient = DatalierClient
