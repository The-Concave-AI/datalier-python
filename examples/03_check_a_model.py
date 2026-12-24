"""List models and read their drift and performance."""
from datalier import DatalierClient, NotFoundError

client = DatalierClient()

models = client.observe.list_models()
print(models if isinstance(models, list) else list(models))

model_id = input("model id: ").strip()
try:
    print(client.get_drift(model_id))
    print(client.get_performance(model_id))
except NotFoundError:
    print("no such model in this workspace")
