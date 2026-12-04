# Contributing

## Scope

Keep one official implementation. Do not introduce candidate and approved variants side by side, separate Windows/macOS renderers, silent fallback engines or unvalidated visual replacements.

## Before opening a pull request

1. Create a focused branch from the latest default branch. Do not work directly on `main`.
2. Keep the same Node launcher as the authoritative cross-platform implementation.
3. Run `node scripts/notebook-video.mjs validate-skill`, `python3 scripts/selftest.py` and `python3 scripts/negative-gate-check.py`.
4. Run `npm audit --package-lock-only --ignore-scripts` in `assets/lecture-template`.
5. For visual or timing work, create a clean project with `new-project`, range-render the affected scene, then complete a full validated render before proposing a new default.
6. Preserve source and third-party license notices.
7. Do not add credentials, generated `node_modules`, cache directories, raw render intermediates or personal project files.

Open a pull request using the repository template. Include the commands actually run, the result, screenshots or a short range render for visual changes, and any validation you could not run. CI must pass before merge.

## Release checklist

Before tagging a release, verify every item and keep the evidence with the release notes:

1. **Version lives in one place.** The version string exists only in `manifest.json`; grep the package for the previous version and confirm no second source carries it.
2. **Every numeric claim is checked against its source.** Each number in the new CHANGELOG section (loudness targets, font sizes, byte counts, durations) is traced to the code constant or the measured artefact it describes; note the file or command behind each number.
3. **Claimed tests exist.** Every check the CHANGELOG says was added to `selftest` can be found in `scripts/selftest.py` by name — grep for it before tagging.
4. **Quantities state their measurement.** Every size, count or timing in the release notes names the command that produced it and the unit/scope convention used.
5. **Clean-copy validation.** `node scripts/notebook-video.mjs validate-skill`, `python3 scripts/selftest.py` and `python3 scripts/negative-gate-check.py` all pass on a clean copy of the tree.

## Visual changes

The locked skin system (`flat` default + `cel`), the single 16:9 canvas, subtitle geometry, native 30fps delivery, Remotion renderer and source package workflow are intentional defaults. A proposal that changes any of them needs a rendered comparison and explicit approval before it replaces the official example.
