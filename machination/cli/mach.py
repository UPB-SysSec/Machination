from __future__ import annotations

import logging

import click

from machination.__about__ import __version__
from machination.cli.interactive import interactive

logger = logging.getLogger(__name__)


@click.group(context_settings={"help_option_names": ["-h", "--help"]})
@click.version_option(version=__version__, prog_name="machination")
def main() -> None:
    """Web API mocking for security testing."""


main.add_command(interactive)

if __name__ == "__main__":
    main()
