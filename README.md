# Side-eye 1.3.0

A desktop activity journal with one shared Python/Qt application and native adapters for Windows, macOS and Linux X11.

- [User guide, requirements, privacy and short use policy](USER_GUIDE.md)
- [Cross-platform code tour and build instructions](CROSS_PLATFORM.md)
- [Release status and validation](RELEASE_NOTES.md)

## Run from source

```sh
python -m venv .venv
# Activate .venv for your shell, then:
python -m pip install -r requirements.txt
python -m sideeye --preview
```

Omit `--preview` for normal use. Read the user guide before enabling capture. Build locally with `python build.py`; packaged executables are excluded from this source repository.

Every launch is inactive. Start enables capture and configured model requests; Stop disables them. macOS and Linux implementations require native acceptance testing. Wayland and mobile are out of scope.

Run source with python -m sideeye. Add --preview for a synthetic demonstration without capture or network access. Read USER_GUIDE.md before recording. Existing Windows data and DPAPI keys remain compatible. Quit the old app before opening this version.

## Architecture

```mermaid
flowchart LR
  Native[Native OS adapters] --> Engine[Capture engine]
  Engine --> Store[Local journal]
  Store --> Reports[Reports and analysis]
  Reports --> UI[Python / Qt desktop UI]
  UI --> Visuals[Bundled web visuals]
```

## License and credits

Original Side-eye code is [MIT licensed](LICENSE). Third-party components keep their own terms; see [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md). React Bits components include a Commons Clause restriction and are not covered by this project’s MIT grant.
