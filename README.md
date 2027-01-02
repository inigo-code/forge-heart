<img src="docs/icon.png" width="72" height="72" alt="">

# Forge Heart

Run the [Forge Neo](https://github.com/Haoming02/sd-webui-forge-classic/tree/neo) on your own PC from an Android phone, and from a proper window on the PC. Send a prompt from the sofa or the train, and the picture forms on both screens.

**[Download for Windows](https://github.com/inigo-code/forge-heart/releases/latest/download/Forge-Heart-Setup.exe)** or **[Android](https://github.com/inigo-code/forge-heart/releases/latest/download/ForgeHeart.apk)**. The phone app needs the one on the PC. The [website](https://inigo-code.github.io/forge-heart-site/) shows it working.

![Forge Heart in a window on the PC and on a phone, both showing the same finished picture of a fishing harbour](docs/screenshots/both-screens.webp)

## What it does

- **Makes pictures** from words or from another picture, and upscales them. Hires. fix, Refiner, ControlNet, ADetailer and LoRAs are all there.
- **Shows the picture forming** on both screens, with the step it's on and the time left. The window takes its light from it.
- **Keeps a queue on the PC.** Line up a few prompts and lock the phone. They carry on without it, and it can tell you when they're done.
- **Finds your pictures** by prompt, kind or day, and sends any picture's settings back to Make.
- **Shows your models** with their previews and trigger words. Each LoRA in a prompt has its picture and its strength beside it. With your own key, it searches and downloads from Civitai too, from the phone as well.
- **Brings your extensions along.** An extension you add to Forge gets a page in both apps.
- **Starts and stops Forge**, frees its memory, and searches all of its settings.
- **Finds anything on the PC.** Ctrl K goes straight to a page, a model, a setting or a recent prompt.

![The four pages of the phone app: Make, Pictures, Models and Forge](docs/screenshots/phone.webp)

![The Pictures page on the PC, with one picture's settings open beside the others](docs/screenshots/pc-pictures.webp)

**Inigo Prompt** is an extra for when you're out of ideas. Pick a character, a place and clothes, or leave them random, and it adds a scene after your own words. With two to four people in an everyday scene, each gets their own part of the picture, so their clothes and hair get mixed up less. Revealing scenes are kept to characters who are clearly adults, and the helper on the PC checks this before anything is made.

## Set it up

1. **Install it on your PC.** Setup finds the Forge Neo you have. If there isn't one, it installs the official version and a first model for you.
2. **Put the app on your phone.** Open the APK. Android asks once whether to allow it.
3. **Pair them.** On the PC, open Phones and scan the square, or type its eight digits.

| | You need |
|---|---|
| PC | Windows 11. An NVIDIA card if Setup is to install Forge for you, and about 13 GB free for Forge and a first model. |
| Phone | Android 7 or newer, on an ARM phone. |
| Away from home | [Tailscale](https://tailscale.com), which the PC app can set up. |

With an AMD card, install Forge Neo first by [its own guide](https://github.com/Haoming02/sd-webui-forge-classic/tree/neo#installation).

The app isn't code-signed, so Windows may show "Windows protected your PC". Choose **More info**, then **Run anyway**. Only do that for a file from this page. Each release lists its checksums in `SHA256SUMS.txt`.

## Private

There is no Forge Heart server. The phone talks to your PC over Wi-Fi, or over your own Tailscale network when you're away. Only paired phones are answered, and your prompts, pictures and keys stay with you. Twice a day at most, the PC asks GitHub for the number of the newest version. You can turn that off. The [privacy page](https://inigo-code.github.io/forge-heart-site/privacy.html) covers the rest.

## Build it yourself

| Folder | What's in it |
|---|---|
| `app/` | The Android app, in Expo and React Native |
| `pc/` | The window on the PC, in React and Vite |
| `helper/` | The Python helper between them and Forge: the queue, pairing, settings and Setup |
| `helper/forge_heart/addons/` | Inigo Prompt and its adults-only check |
| `tools/` | Packing the installer, fonts and icons |

You need Node 22 and Python 3.12 or 3.13, on Windows.

<details>
<summary>The phone app</summary>

```powershell
cd app
npm ci
npm run typecheck
npm run lint
npm test
```

`npm run web` opens it in a browser. Release APKs are built with Expo and Gradle, with your own signing key.

</details>

<details>
<summary>The PC window</summary>

```powershell
cd pc
npm ci
npm run typecheck
npm run build
```

</details>

<details>
<summary>The helper</summary>

```powershell
cd helper
python -m venv .venv
.venv\Scripts\pip install -e . pytest
.venv\Scripts\python -m pytest -q tests --ignore tests/live.py
```

Set `FORGE_HEART_DATA` to a folder of its own to keep tests away from your real settings. `FORGE_HEART_DEV=1` lets the pages run from a browser while you work.

</details>

<details>
<summary>The installer</summary>

From the main folder, after the steps for the PC window and the helper:

```powershell
helper\.venv\Scripts\pip install "pyinstaller==6.*"
helper\.venv\Scripts\python tools\pack.py --public
```

</details>

Found a bug, or want to change something? [Open an issue](https://github.com/inigo-code/forge-heart/issues) or read [CONTRIBUTING.md](CONTRIBUTING.md). For a security problem, follow [SECURITY.md](SECURITY.md) instead.

## Thanks

Forge Heart is made by Inigo and is one of the [Heart Apps](https://heartapps.github.io/). It's free under the [MIT licence](LICENSE).

It stands on [Forge Neo](https://github.com/Haoming02/sd-webui-forge-classic/tree/neo) by Haoming02, a separate project with its own licence, which does the drawing. Thanks also to [Tailscale](https://tailscale.com), the [Archivo](https://github.com/Omnibus-Type/Archivo) typeface and [Phosphor](https://phosphoricons.com) icons.
