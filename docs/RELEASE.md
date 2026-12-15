# Release

The one release path. A mistake after publishing gets a new patch version: never move a published tag and never replace a published asset.

1. Version: set the same `X.Y.Z` in `VERSION`, `src/illusionforge/__init__.py` and `pyproject.toml` (a test checks they agree). Patch for fixes, minor when behaviour or the CLI contract changes. Add a `## X.Y.Z` section at the top of `CHANGELOG.md`. Update `STATE.md` and the `QUALITY.md` header.
2. Gate on the final tree: `illusion-forge verify` must print `"ok":true` with `"jsonmini":"ok"`.
3. Push `main` and wait until CI and CodeQL are green on that exact SHA (`gh run list --commit <sha>`), then check that code scanning, Dependabot and secret scanning have no open alerts.
4. Build from that SHA: `.venv\Scripts\python.exe -m build --outdir dist` (wheel and sdist; `MANIFEST.in` decides the sdist contents and `tests/test_package.py` checks them), then write `dist/SHA256SUMS.txt` with one `<sha256>  <file>` line per asset.
5. Only when `git diff v<previous> -- plugins` is not empty: `illusion-forge build-bridge`, then zip `build/bridge/kk` and `build/bridge/hs2` as `dist/IllusionForge-X.Y.Z-maker-bridge.zip` and add it to `SHA256SUMS.txt`.
6. Tag and publish: `git tag vX.Y.Z <sha>`, `git push origin vX.Y.Z`, `gh release create vX.Y.Z dist/* --title "X.Y.Z" --notes-file <the CHANGELOG section>`.
7. Install on this PC: `powershell -NoProfile -ExecutionPolicy Bypass -File Install.ps1`. Then `illusion-forge --version` prints `X.Y.Z`, and `illusion-forge doctor` shows every skill copy as `match` and no `no_venv` warning.

The PATH command `illusion-forge` is a bundle shim that runs this checkout's `forge.cmd`, so the installed runtime is the checkout itself; step 7 refreshes `.venv` and the skill copies.
