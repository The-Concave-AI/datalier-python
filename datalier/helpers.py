"""Hand-written helpers on top of the generated routes."""
import time
from typing import Any, Callable, Dict, Optional

from ._api import NAMESPACES
from .errors import WaitTimeout

# A run is over when it reaches one of these.
FINISHED = ("complete", "completed", "failed", "stopped", "cancelled", "canceled")
# A run is waiting for a person when it reaches one of these. The SDK cannot approve for them.
NEEDS_PERSON = ("waiting_approval", "needs_attention")


class Pipelines(NAMESPACES["pipelines"]):
    def wait(self, run_id: str, timeout: float = 3600, poll_interval: float = 5,
             on_progress: Optional[Callable[[Dict[str, Any]], None]] = None,
             stop_when_blocked: bool = True) -> Dict[str, Any]:
        """Poll a pipeline run until it finishes.

        Returns the run. Check `run["status"]`: "complete", "failed", "stopped", or, when the run needs a
        person (an approval, extra credits, a review), "waiting_approval" / "needs_attention" with
        `run["block_kind"]` and `run["waiting_for"]` saying what. A person does that in the web app. Pass
        stop_when_blocked=False to keep waiting through it. Raises WaitTimeout when `timeout` seconds pass;
        the run keeps going on the platform.
        """
        deadline = time.monotonic() + timeout
        while True:
            run = self.get_run(run_id)
            if on_progress:
                on_progress(run)
            status = run.get("status")
            if status in FINISHED:
                return run
            if stop_when_blocked and status in NEEDS_PERSON:
                return run
            if time.monotonic() >= deadline:
                raise WaitTimeout(f"Run {run_id} is still {status} after {timeout:.0f}s", detail=run)
            time.sleep(poll_interval)

    def run_and_wait(self, pipeline_id: str, dataset_id: str, **wait_kwargs) -> Dict[str, Any]:
        """Start a run of an authorised pipeline on a dataset and wait for it."""
        started = self.run_now(pipeline_id, dataset_id=dataset_id)
        run_id = started.get("run_id") or started.get("id") or (started.get("run") or {}).get("id")
        return self.wait(run_id, **wait_kwargs)
