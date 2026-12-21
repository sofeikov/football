# syntax=docker/dockerfile:1
#
# Images of Google Research Football. One file, two images:
#
#   docker build . -t gfootball                             # environment only
#   docker build . -t gfootball-examples --target examples  # + PyTorch, Stable-Baselines3
#
# The stages are ordered so that a change rebuilds only what depends on it:
#   build-requirements  versions of the build tools  <- pyproject.toml, uv.lock
#   build-system  compiler, development packages     <- this file, build tool versions
#   engine        compiled C++ engine                <- the C++ source of the engine
#   wheel         the wheel of the package           <- any file (takes seconds)
#   runtime       run-time system packages, user     <- this file only
#   base          pinned Python dependencies         <- pyproject.toml, uv.lock
#   core          the installed wheel                <- any file (takes seconds)
# A change of a Python file does not compile the engine again.
#
# The compiler is only in the build-system, engine and wheel stages. The images
# (core, examples) are built on the runtime stage: they have no compiler and
# no development packages, and their default user is not root.
#
# The build needs BuildKit (the default builder since Docker Engine 23.0).

ARG DOCKER_BASE=ubuntu:24.04
# uv is pinned in its own stage, so that Dependabot can see and update the tag.
FROM ghcr.io/astral-sh/uv:0.13.7 AS uv

# ---- build-requirements: the build tools at the versions in uv.lock ----------
# The output is one file. The stages that copy it are built again only when
# its content changes, not at each change of pyproject.toml.
FROM $DOCKER_BASE AS build-requirements
COPY --from=uv /uv /usr/local/bin/
COPY pyproject.toml uv.lock /gfootball/
RUN cd /gfootball \
  && uv export -q --locked --no-emit-project --only-group build --no-hashes --no-header -o /requirements-build.txt

# ---- build-system: the packages that the compile of the engine needs ---------
# scikit-build-core and pybind11 (the dependency group "build") are installed
# for the system Python.
FROM $DOCKER_BASE AS build-system
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get --no-install-recommends install -yq git cmake ninja-build build-essential ccache \
  libgl1-mesa-dev libsdl2-dev \
  libsdl2-image-dev libsdl2-ttf-dev libsdl2-gfx-dev \
  libboost-thread-dev libboost-system-dev libboost-filesystem-dev \
  libdirectfb-dev libst-dev \
  python3 python3-dev \
  && rm -rf /var/lib/apt/lists/*
COPY --from=uv /uv /usr/local/bin/
COPY --from=build-requirements /requirements-build.txt /requirements-build.txt
RUN uv pip install --system --break-system-packages --no-cache -r /requirements-build.txt

# ---- engine: compile the C++ engine -----------------------------------------
# Only the inputs of the compile are copied (not the engine data or its
# __init__.py), so this stage is built again only when the C++ source or the
# CMake files change. ccache keeps the compiler output between builds on the
# same machine, so a change of the engine source compiles only the files that
# the change affects.
# This is a direct CMake build of the engine module. The wheel stage puts the
# module into the wheel.
# To compile with debug symbols: --build-arg GFOOTBALL_DEBUG_SYMBOLS=ON
FROM build-system AS engine
ARG GFOOTBALL_DEBUG_SYMBOLS=OFF
ENV CCACHE_DIR=/ccache \
    CMAKE_C_COMPILER_LAUNCHER=ccache \
    CMAKE_CXX_COMPILER_LAUNCHER=ccache
COPY third_party/gfootball_engine/CMakeLists.txt \
     third_party/gfootball_engine/sources.cmake \
     third_party/gfootball_engine/ai.cpp \
     /gfootball/third_party/gfootball_engine/
COPY third_party/gfootball_engine/CMakeModules \
     /gfootball/third_party/gfootball_engine/CMakeModules
COPY third_party/gfootball_engine/src /gfootball/third_party/gfootball_engine/src
RUN --mount=type=cache,target=/ccache \
  cmake -G Ninja -S /gfootball/third_party/gfootball_engine -B /engine \
    -DGFOOTBALL_DEBUG_SYMBOLS=$GFOOTBALL_DEBUG_SYMBOLS \
    -Dpybind11_DIR="$(python3 -m pybind11 --cmakedir)" \
  && cmake --build /engine --target _gameplayfootball

# ---- wheel: the wheel of the package -----------------------------------------
# The build context is mounted for this command only. GFOOTBALL_PREBUILT_DIR
# makes CMake install the module from the engine stage and compile nothing.
# The build tools are installed already (build-system), thus the build runs
# without isolation and without network access.
FROM build-system AS wheel
RUN --mount=type=bind,target=/src \
    --mount=type=bind,from=engine,source=/engine,target=/engine \
  uv build --wheel --no-build-isolation --python /usr/bin/python3 --no-cache \
    -C cmake.define.GFOOTBALL_PREBUILT_DIR=/engine --out-dir /wheel /src

# ---- runtime: the packages that the environment needs when it runs -----------
# These are the shared libraries that the engine links to (SDL2, SDL2_ttf,
# SDL2_gfx, Boost.Filesystem, EGL / OpenGL), Mesa for software
# rendering and Xvfb for a virtual display. The package names with a version
# in them are those of
# Ubuntu 24.04. If DOCKER_BASE is another release, change them to the names
# of that release.
FROM $DOCKER_BASE AS runtime
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get --no-install-recommends install -yq \
  python3 \
  libsdl2-2.0-0 libsdl2-ttf-2.0-0 libsdl2-gfx-1.0-0 \
  libboost-filesystem1.83.0 \
  libgl1 libegl1 libglx-mesa0 libgl1-mesa-dri \
  xvfb \
  && rm -rf /var/lib/apt/lists/*
# The user of the images. If the base image has a user with the ID 1000
# (Ubuntu has "ubuntu"), this user replaces it. The home directory is
# writable for all users,
# so that a program that writes to HOME can do so when the container runs
# with another user ID (docker run --user "$(id -u):$(id -g)").
# /tmp/.X11-unix is made here, because Xvfb cannot make it if it is not root.
RUN old_user="$(getent passwd 1000 | cut -d: -f1)" \
  && if [ -n "$old_user" ]; then userdel --remove "$old_user"; fi \
  && useradd --create-home --uid 1000 --shell /bin/bash gfootball \
  && chmod 1777 /home/gfootball \
  && mkdir -p /tmp/.X11-unix && chmod 1777 /tmp/.X11-unix

# ---- base: uv and the Python dependencies at the versions in uv.lock ---------
# All dependencies must have a wheel for the platform: this stage has no
# compiler. --no-cache: the uv cache does not go into the image.
FROM runtime AS base
# This project is managed with uv; there is no pip or requirements.txt.
# The `play` extra (pygame) is installed so that gfootball.play_game works in
# the image.
# The `test` group (pytest) is installed so that the tests run in the image.
COPY --from=uv /uv /uvx /usr/local/bin/
COPY pyproject.toml uv.lock /gfootball/
RUN cd /gfootball \
  && uv export -q --locked --no-emit-project --no-dev --group test --no-hashes --extra play -o /tmp/requirements.txt \
  && uv pip install --system --break-system-packages --no-cache -r /tmp/requirements.txt

# ---- core: the environment ---------------------------------------------------
FROM base AS core
# The image has one copy of the engine data, in the installed package
# gfootball_engine, and no third_party directory. The dependencies are
# installed already, so use --no-deps.
RUN --mount=type=bind,from=wheel,source=/wheel,target=/wheel \
  uv pip install --system --break-system-packages --no-cache --no-deps /wheel/*.whl
# /gfootball has the Python source with the tests, the pytest configuration
# and the demo scripts. To use the source of a checkout, mount it on
# /gfootball.
COPY conftest.py pyproject.toml /gfootball/
COPY demo /gfootball/demo
COPY gfootball /gfootball/gfootball
# The files keep the permissions of the checkout. Make them readable for the
# user of the image also if the checkout is not readable for other users.
RUN chmod -R a+rX /gfootball
WORKDIR /gfootball
# No .pyc files in a source directory that is mounted into the container.
ENV PYTHONDONTWRITEBYTECODE=1
# HOME is set for the case that the container runs with another user ID.
ENV HOME=/home/gfootball
USER gfootball

# ---- examples-base: PyTorch and Stable-Baselines3 ----------------------------
# The training example (gfootball/examples/run_ppo.py) and the sb3_ppo player
# use them. PyTorch comes from TORCH_INDEX_URL, at the version that uv.lock
# pins; the packages that only PyTorch needs are not pinned. The default index
# gives CPU-only wheels (small image). The Linux wheels on PyPI include CUDA;
# to get them, pass --build-arg TORCH_INDEX_URL=https://pypi.org/simple
FROM base AS examples-base
ARG TORCH_INDEX_URL=https://download.pytorch.org/whl/cpu
RUN cd /gfootball \
  && uv export -q --locked --no-emit-project --no-dev --group test --no-hashes --extra play --extra examples -o /tmp/requirements-all.txt \
  && uv export -q --locked --no-emit-project --no-dev --group test --no-hashes --extra play --extra examples --prune torch -o /tmp/requirements.txt \
  && grep -E '^torch==' /tmp/requirements-all.txt > /tmp/requirements-torch.txt \
  && uv pip install --system --break-system-packages --no-cache \
       -r /tmp/requirements-torch.txt --index-url $TORCH_INDEX_URL \
  && uv pip install --system --break-system-packages --no-cache -r /tmp/requirements.txt

# ---- examples: the environment with the training example dependencies -------
FROM examples-base AS examples
# The same steps as in the core stage.
RUN --mount=type=bind,from=wheel,source=/wheel,target=/wheel \
  uv pip install --system --break-system-packages --no-cache --no-deps /wheel/*.whl
# /gfootball has the Python source with the tests, the pytest configuration
# and the demo scripts. To use the source of a checkout, mount it on
# /gfootball.
COPY conftest.py pyproject.toml /gfootball/
COPY demo /gfootball/demo
COPY gfootball /gfootball/gfootball
# The files keep the permissions of the checkout. Make them readable for the
# user of the image also if the checkout is not readable for other users.
RUN chmod -R a+rX /gfootball
WORKDIR /gfootball
# No .pyc files in a source directory that is mounted into the container.
ENV PYTHONDONTWRITEBYTECODE=1
# HOME is set for the case that the container runs with another user ID.
ENV HOME=/home/gfootball
USER gfootball

# ---- default target: the core image ------------------------------------------
FROM core
