# Security

## Reporting a vulnerability

Email **team@theconcaveai.com** with the subject "Security: datalier-python". Please include what you found, the
version, and steps to reproduce. Do not open a public issue for a vulnerability.

We aim to acknowledge a report within 3 business days.

## Handling API keys

- Keep API keys in the `DATALIER_API_KEY` environment variable or a secrets manager. Never commit them.
- Create keys with only the scopes a script needs.
- API keys cannot change billing, keys, members or account settings, and cannot make approval decisions. Those
  require a signed-in person in the web app.
- If a key is exposed, revoke it in the web app straight away.
