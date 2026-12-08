# Earn to Die for Mobile Browsers

Play: <https://hellotommy1996-commits.github.io/games/>

This version keeps the existing Unity gameplay, assets, and touch controls. Open it on your phone in landscape, start loading, then enter the game to enable sound. Use the controls on the left to tilt your vehicle, GAS to accelerate, and BOOST for extra speed. You can hold multiple controls at once. Desktop players can use the original keyboard controls.

Turning your phone to portrait while driving pauses the game. Return to landscape and tap Resume to continue. Saves belong to the current browser and site address; another browser or address has its own save.

## Repository layout

- `site/`: The verified static page, UnityLoader, and original gzip-compressed `.unityweb` build files.
- `scripts/prepare_pages.py`: The Pages build script, using only the Python standard library.
- `tests/`: Tests for the build, gzip integrity, file signatures, subpaths, and unchanged source files.
- `_public/`: The generated site, ignored by Git.
- `.github/workflows/pages.yml`: Tests, builds, and deploys `_public/`.

GitHub Pages does not let this site set `Content-Encoding: gzip` for individual `.unityweb` files. The build script fully decompresses and validates the gzip inputs, produces ordinary static files, and rewrites only these three URLs in the generated `Build/WebGL.json`:

| Configuration field | Published file |
| --- | --- |
| `dataUrl` | `Build/WebGL.data` |
| `wasmCodeUrl` | `Build/WebGL.wasm` |
| `wasmFrameworkUrl` | `Build/WebGL.framework.js` |

The JSON uses filenames without a directory prefix; UnityLoader resolves them relative to `Build/WebGL.json`. Page, CSS, JavaScript, and loader paths stay relative so the site works under `/games/`. The output includes `.nojekyll` and needs no custom response headers or runtime CDN.

The repository retains about 63 MB of compressed inputs. The largest file is about 56 MB and may trigger GitHub's 50 MiB warning, but every file is below 100 MiB. This site does not use Git LFS.

## Build and preview locally

Python 3.11 or later is required. No third-party Python packages are needed. From the repository root, run:

```sh
python -m unittest discover -s tests -v
python scripts/prepare_pages.py
python -m http.server 8080 --bind 127.0.0.1 --directory _public
```

Open <http://127.0.0.1:8080/>. Preview through an HTTP server; opening the page directly with `file://` does not load Unity correctly.

You can also specify separate source and output directories:

```sh
python scripts/prepare_pages.py --source site --output _public
```

The script publishes the nine files in its game manifest, excluding the README, test records, and other supporting files. It leaves the source directory unchanged and fails on truncated gzip data, CRC errors, or invalid resource signatures. It replaces existing output only after the new build passes validation, preventing partial releases. It also rejects overlapping source and output paths and refuses to overwrite an unrecognized directory.

## GitHub Pages

Set the repository's Pages build source to **GitHub Actions**. Push to `main` or manually run **Deploy Earn to Die to GitHub Pages**. The workflow tests the build, generates and uploads `_public/`, then deploys it to the game address above.

The deployment follows GitHub's official [static site workflow template](https://github.com/actions/starter-workflows/blob/main/pages/static.yml), with Python setup based on the [setup-python documentation](https://github.com/actions/setup-python). The `upload-pages-artifact@v3` action preserves `.nojekyll` in the generated directory.

Build validation covers full gzip decompression, WebAssembly and UnityWebData signatures, the three rewritten URLs, repository subpaths, unchanged original pages and input files, and preserving a successful output when inputs are corrupt. Physical Android phones, iPhones, the WeChat browser, and devices with limited memory still need testing on real hardware.
