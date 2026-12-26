# Forge Heart

Forge Heart is an open-source companion for a local Forge Neo installation. It provides an Android app, a focused Windows app and a small Windows helper so you can create, queue and inspect Forge jobs without opening the full desktop page for every task.

![Forge Heart on Android](docs/screenshots/android-make.webp)

![Forge Heart on Windows](docs/screenshots/windows-make.webp)

The public repository and releases include the base app plus Inigo Prompt. The prompt add-on enforces an adults-only allow-list for revealing scenes. Signing credentials and personal runtime data are not included.

## Highlights

- Android and Windows 11 apps
- txt2img, img2img and upscale jobs
- Hires. fix, Refiner, ControlNet, ADetailer and Forge extension controls
- Inigo Prompt, with revealing scenes restricted to an adult character allow-list
- Persistent queue and live progress
- Prompt, model and picture browsing
- Paired-device access over home Wi-Fi or Tailscale
- Open source under the MIT license

## Install

Download the latest public Android APK and Windows installer from [Releases](https://github.com/inigo-code/forge-heart/releases/latest).

The Windows helper installs and runs on the PC that hosts Forge Neo. The phone pairs to that PC by scanning the code in the Forge Heart window or entering the eight-digit pairing code.

## Privacy

Forge Heart has no hosted prompt or picture service. The Android and Windows clients connect to the helper on your PC, and the helper talks to Forge Neo on that same PC. Prompts and generated pictures stay there.

Optional services, including Civitai, are used only when you choose them and supply your own credentials.

## Repository map

- `app/` — Expo / React Native Android app
- `pc/` — React / Vite Windows client page
- `helper/` — Python helper, queue, pairing, settings and installer integration
- `tools/` — build and packaging scripts
- `helper/forge_heart/addons/` — Inigo Prompt and its adults-only safeguard

## Development

### Phone app

```powershell
cd app
npm ci
npm run typecheck
npm run lint
npm test
```

For a web preview:

```powershell
npm run web
```

### PC page

```powershell
cd pc
npm ci
npm run typecheck
npm run build
```

### Helper

```powershell
cd helper
python -m venv .venv
.venv\Scripts\pip install -e .
.venv\Scripts\python -m pytest -q tests --ignore tests/live.py
```

The helper is designed for Windows. `FORGE_HEART_DATA` can point it at an isolated test data directory, and `FORGE_HEART_DEV=1` enables the local browser development path.

## Release builds

```powershell
helper\.venv\Scripts\python tools\pack.py --public
```

Android releases are built with Expo/Gradle. Signing keys are intentionally not included; maintainers use their own release key. See `app/app.json` for the package and version configuration.

## License

MIT. See [LICENSE](LICENSE).

Forge Neo is a separate project with its own license and is not vendored in this repository.
