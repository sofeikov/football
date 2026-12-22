# Compiling Google Research Football Engine #

This guide is intended to contain detailed information on building the environment
on different platforms and architectures. So far, it covers:
* [Windows](#windows),
* [macOS](#macos),
* [Linux](#linux).

Additionally, [Development mode](#development-mode) section explains how to install the game
in the development (aka, editable) mode, and [Build options](#build-options)
gives the options of the build.

The build backend is [scikit-build-core](https://scikit-build-core.readthedocs.io/).
`uv pip install .` installs the build requirements (scikit-build-core and
pybind11) into an isolated environment, runs CMake on
`third_party/gfootball_engine` and installs the result. If the machine has no
CMake or Ninja, the build gets them from PyPI.

**Note:** the commands below install the environment without pygame. The
`keyboard` and `gamepad` players, which `python3 -m gfootball.play_game` uses
by default, need pygame. To install it too, use `uv pip install ".[play]"` in
place of `uv pip install .`.

## Windows
Install prerequisites:
- [Git](https://git-scm.com/download/win),
- [CMake](https://cmake.org/download/) 3.18 or later (optional: without it,
  the build gets CMake from PyPI),
- [Visual Studio 2019 Community Edition](https://visualstudio.microsoft.com/downloads/) (make sure to
  select "Desktop development with C++" component),
- [Python 3](https://www.python.org/downloads/),
- [uv](https://docs.astral.sh/uv/getting-started/installation/) (install with
  `powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"`).

Finally, install [vcpkg](https://github.com/microsoft/vcpkg) by following a
  [Quick Start Guide](https://github.com/microsoft/vcpkg#quick-start-windows) or simply by creating a directory,
  e.g., `C:\dev`, opening Command Prompt and running the following commands:
```commandline
:: Navigate to the created directory
cd C:\dev
:: Clone vckpg
git clone https://github.com/microsoft/vcpkg.git
:: Run installation script
.\vcpkg\bootstrap-vcpkg.bat
```

If you have `vcpkg` already installed, consider updating it to the latest commit and running `.\bootstrap-vcpkg.bat`.

As for the C++ engine dependencies (`SDL` and its add-on libraries), you don't have to install them manually, `vcpkg's`
[manifest mode](https://github.com/microsoft/vcpkg/blob/master/docs/users/manifests.md) will handle it.

Next, run the following lines in the command prompt to install Google Research Football environment:
```commandline
:: Clone the repository
git clone https://github.com/sofeikov/football.git
cd football
:: Set VCPKG_ROOT environment variable that points to vcpkg installation
set VCPKG_ROOT=C:\dev\vcpkg\

:: Create and activate virtual environment with uv
uv venv football-env
football-env\Scripts\activate.bat
:: For PowerShell users: football-env\Scripts\activate.ps1

:: Run the installation. uv installs the build and runtime dependencies from
:: pyproject.toml, downloads vcpkg packages and compiles the engine.
uv pip install .
```


## macOS (both Intel processors and Apple Silicon)

### Install prerequisites
First, install [brew](https://brew.sh/). It should automatically download Command Line Tools.
Next, install the required packages:
```shell
brew install git python3 cmake sdl2 sdl2_image sdl2_ttf sdl2_gfx uv
```
Clone the repository and navigate to the directory:
```shell
git clone https://github.com/sofeikov/football.git
cd football
```

### Python version
The engine module is built for the Python that runs the install (Python 3.10
or later). The Python from `brew`, a Python that `uv` installs and a `conda`
environment are all permitted: the build does not use a Python library from
`brew`.

### Create virtual environment and build the game
Use [virtual environment](https://docs.python.org/3/tutorial/venv.html) to avoid messing up with global dependencies:

```shell
uv venv football-env
source football-env/bin/activate
```
If you decide to use `conda` environment, use the following commands instead:

```shell
conda create --name football-env python=3.12 -y
conda activate football-env
```

Finally, build the game environment (uv installs the build and runtime
dependencies from pyproject.toml and compiles the engine):

```shell
uv pip install .
```


## Linux
Install required packages:

```shell
sudo apt-get install git cmake build-essential libgl1-mesa-dev libsdl2-dev \
libsdl2-image-dev libsdl2-ttf-dev libsdl2-gfx-dev \
libdirectfb-dev libst-dev xvfb python3 python3-dev

# Install uv:
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Clone the repository and navigate to the directory:
```shell
git clone https://github.com/sofeikov/football.git
cd football
```

Use [virtual environment](https://docs.python.org/3/tutorial/venv.html) to avoid messing up with global dependencies:

```shell
uv venv football-env
source football-env/bin/activate
```

Finally, build the game environment (uv installs the build and runtime
dependencies from pyproject.toml and compiles the engine):

```shell
uv pip install .
```

## Development mode

You can install Google Research Football
in the [development](https://packaging.python.org/guides/distributing-packages-using-setuptools/#id66)
(aka editable) mode by running:

```shell
uv pip install -e .
```

In such case, Python source files can be edited in-place without reinstallation,
the changes will be reflected the next time an interpreter process is started.
The engine (the package `gfootball_engine`) is not editable: the command
installs the compiled engine and its data into the environment. Run the
command again after a change of the C++ source.

## Type stub of the engine

`third_party/gfootball_engine/_gameplayfootball.pyi` gives type checkers the
classes and functions of the compiled engine module. The build installs it
with the module. [pybind11-stubgen](https://github.com/sizmailov/pybind11-stubgen)
3.0.0 made the file from the compiled module. After a change of the interface
in `ai.cpp`, build the Docker image again and make the file again:

```shell
docker build -t gfootball .
docker run --rm --user "$(id -u):$(id -g)" -e HOME=/tmp \
  -v "$PWD/third_party:/out" gfootball bash -c \
  'cd /tmp && uv pip install -q --target /tmp/stubgen pybind11-stubgen==3.0.0 \
   && PYTHONPATH=/tmp/stubgen python3 -m pybind11_stubgen \
      gfootball_engine._gameplayfootball -o /out'
```

A test in `gfootball/env/engine_binding_test.py` compares the names in the
file with the compiled module.

## Build options

Pass CMake options with `-C cmake.define.NAME=VALUE`:

```shell
# Compile the engine with debug symbols.
uv pip install -C cmake.define.GFOOTBALL_DEBUG_SYMBOLS=ON .

# Compile the engine without link-time optimization.
uv pip install -C cmake.define.GFOOTBALL_LTO=OFF .
```

Link-time optimization is on by default. It makes the simulation
approximately 8 % faster and does not change the results.

With the Ninja generator, the build limits the number of compile jobs by the
available memory (about 0.5 GB for each job). To set a smaller number of
jobs, set the environment variable `CMAKE_BUILD_PARALLEL_LEVEL`. With GCC,
the limits also apply to the jobs of the link-time optimization.

For work on the C++ source, a direct CMake build compiles only the files that
changed. It needs pybind11 in the active Python environment
(`uv pip install "pybind11>=3.0"`) and Ninja
(`sudo apt-get install ninja-build`). Use `-G Ninja`: with a different
generator, `cmake --build --parallel` has no limit on the number of compile
jobs and can use all the memory of the machine.

```shell
cmake -G Ninja -S third_party/gfootball_engine -B build/engine \
  -DGFOOTBALL_LTO=OFF \
  -DPython_EXECUTABLE="$(which python3)" \
  -Dpybind11_DIR="$(python3 -m pybind11 --cmakedir)"
cmake --build build/engine --parallel
# Install the package with this module, without a second compile:
uv pip install -C cmake.define.GFOOTBALL_PREBUILT_DIR="$PWD/build/engine" .
```
