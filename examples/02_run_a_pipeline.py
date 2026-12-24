"""Run an authorized pipeline on a dataset and wait for it.

A person must have authorized the pipeline in the web app. If the run needs an approval, extra credits or a
review, wait() returns and says what is needed; a person does that in the web app."""
import sys

from datalier import DatalierClient

client = DatalierClient()
pipeline_id, dataset_id = sys.argv[1], sys.argv[2]

print(client.pipelines.estimate(pipeline_id))             # what a run is expected to cost, before you start

run = client.pipelines.run_now(pipeline_id, dataset_id=dataset_id)
run = client.pipelines.wait(run["run_id"], on_progress=lambda r: print(r.get("current_stage"), r["status"]))

if run["status"] == "complete":
    print("done, credits used:", run["credits_used"])
else:
    print(run["status"], run.get("block_kind"), run.get("waiting_for"))
