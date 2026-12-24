# Contributing

Bug reports and fixes are welcome.

1. Open an issue describing the problem, with the SDK version (`datalier.__version__`) and a short reproduction.
2. For a fix, fork the repository, make the change, and open a pull request.

```bash
pip install -e . pytest
python -m pytest tests
```

`datalier/_api.py` is generated from the platform's route table and is not edited by hand. If a method is missing
or wrong, open an issue and we will regenerate it.

Do not include API keys, dataset contents or personal data in issues or pull requests.
