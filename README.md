# Machination

Machination is a framework to run and analyze the behavior of web applications and their servers. It facilitates UI automation of the clients via [Playwright](https://playwright.dev/python/) and can intercept calls to web APIs.

## Installation

Currently, Machination is not published on PyPI. You can run it using [`hatch`](https://hatch.pypa.io/) in a clone of this repository:
```bash
# Install hatch
pip3 install hatch

# Install Playwright browsers
hatch run playwright install
```

You may also need to install dev packages for `libopus` and `libvpx`:
```
# Debian
apt install libopus-dev libvpx-dev
```

## Usage

Try running `mach` to get an overview of the available commands and options:
```bash
hatch run mach
```

Machination supports an interactive mode, which opens a patched browser:
```bash
# Run interactive session
hatch run mach interactive
```

## Developing Machination

Format, lint, and test the project as follows:
```bash
hatch fmt
hatch run types:check

# Run unit tests
hatch test
```
