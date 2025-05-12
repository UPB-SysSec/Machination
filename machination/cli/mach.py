from __future__ import annotations

import logging
import os

import click

from machination.__about__ import __version__
from machination.cli.interactive import interactive
from machination.cli.run import run

logger = logging.getLogger(__name__)


@click.group(context_settings={"help_option_names": ["-h", "--help"]})
@click.version_option(version=__version__, prog_name="machination")
def main() -> None:
    """Web API mocking for security testing."""
    logging.getLogger().setLevel(logging.INFO)

    ensure_tmpdirs()


def ensure_tmpdirs() -> None:
    for envvar in ("TMP", "TMPDIR"):
        tmpdir = os.getenv(envvar)
        if tmpdir is not None:
            os.makedirs(tmpdir, exist_ok=True)


main.add_command(interactive)
main.add_command(run)

if __name__ == "__main__":
    main()
