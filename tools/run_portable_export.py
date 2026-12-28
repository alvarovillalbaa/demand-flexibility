"""Run an existing export verifier with a portable hard-link staging root."""

import argparse
import errno
from pathlib import Path
import runpy
import sys
import tempfile
from unittest.mock import patch


def main():
    tools = Path(__file__).resolve().parent
    workspace = tools.parent.parent
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage-root", type=Path, default=Path(tempfile.gettempdir()))
    parser.add_argument("exporter", help="Name of a verify_* script in tools/")
    parser.add_argument("exporter_args", nargs=argparse.REMAINDER)
    args = parser.parse_args()

    name = Path(args.exporter)
    exporter = tools / name
    if (name.name != args.exporter or not name.name.startswith("verify_") or name.suffix != ".py"
            or exporter.is_symlink() or not exporter.is_file()):
        parser.error("choose an existing verify_*.py file directly in tools/")

    stage_root = args.stage_root.resolve()
    if (not stage_root.is_dir() or stage_root.is_relative_to(workspace)
            or stage_root.stat().st_dev != workspace.stat().st_dev):
        parser.error("stage root must exist outside the workspace on the same filesystem")

    temporary_directory = tempfile.TemporaryDirectory

    def stage_directory(*positional, dir=None, **options):
        if dir == "/private/tmp":
            dir = stage_root
        return temporary_directory(*positional, dir=dir, **options)

    try:
        with (patch.object(tempfile, "TemporaryDirectory", stage_directory),
              patch.object(sys, "argv", [str(exporter), *args.exporter_args]),
              patch.object(sys, "path", [str(tools), *sys.path])):
            runpy.run_path(str(exporter), run_name="__main__")
    except OSError as error:
        if error.errno != errno.EXDEV:
            raise
        parser.exit(1, "Stage root and all export inputs must use the same filesystem.\n")


if __name__ == "__main__":
    main()
