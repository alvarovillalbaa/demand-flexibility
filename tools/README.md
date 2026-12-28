# Export verification

Use the portable launcher to run an original verifier from this directory.
Pass the original command's script name and arguments to the launcher. Each
verifier keeps its original source bytes, input pins and replay checks.

```sh
python3.12 -B tools/run_portable_export.py verify_rescue_clock_export.py --help
```

The system temporary directory is the default stage location. To use another
location, pass `--stage-root` before the script name. Choose a writable directory
outside the workspace on the same filesystem as the repository and every
input. This lets the original verifier stage files with hard links and remove
the temporary tree when it finishes. External inputs still need to match their
published pins.
