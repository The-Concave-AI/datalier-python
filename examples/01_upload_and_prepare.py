"""Upload a file, prepare it, and look at its versions.  DATALIER_API_KEY must be set."""
from datalier import DatalierClient

client = DatalierClient()

ds = client.upload("data.jsonl", name="support-chats", dataset_type="rlhf")
print("uploaded", ds.id, ds.row_count, "rows")

result = client.transform.transform_dataset(ds.id, steps=["validate", "dedup", "pii_scan"])
print("prepared:", list(result))

print(client.versions.list_versions(ds.id))
