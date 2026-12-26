# Contributing

Bug reports and focused pull requests are welcome.

## Before a pull request

Run the checks for the part you changed:

- `app/`: `npm run typecheck`, `npm run lint`, `npm test`
- `pc/`: `npm run typecheck`
- `helper/`: `python -m pytest -q tests --ignore tests/live.py`

Keep changes local by default. Do not include credentials, paired-device tokens, model files, generated images, signing keys or personal Forge paths.

## Design

Forge Heart is intentionally restrained: clear native controls, plain language, strong keyboard access, and one shared visual system for the phone and PC. Keep new UI consistent with the existing screens rather than adding a separate design style.

## Security reports

Do not open a public issue for a credential leak, pairing bypass or code execution concern. Follow the process in [SECURITY.md](SECURITY.md).
