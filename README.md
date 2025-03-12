# Machination

Machination is a framework to run and analyze the behavior of web applications and their servers. It facilitates UI automation of the clients via [Playwright](https://playwright.dev/python/) and can intercept calls to web APIs.

## Installation

Currently, Machination is not published on PyPI. To run it, first [install Hatch](https://hatch.pypa.io/latest/install/). Then:
```bash
# Clone the repository
git clone https://github.com/UPB-SysSec/machination
cd machination

# Install Playwright browsers
hatch run playwright install
```

You may also need to install missing packages for `libopus`, `libvpx`, and `ffmpeg`:
```
# Debian
apt install libopus-dev libvpx-dev

# MacOS
brew install pkg-config ffmpeg libopus libvpx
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

Test with coverage and view the coverage report:
```bash
hatch test --cover && hatch run coverage html && xdg-open htmlcov/index.html 
```
