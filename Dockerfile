# syntax=docker/dockerfile:1
#
# Images of Google Research Football. One file, two images:
#
#   docker build . -t gfootball                             # environment only
#   docker build . -t gfootball-examples --target examples  # + PyTorch, Stable-Baselines3
#
# The stages are ordered so that a change rebuilds only what depends on it:
#   build-system  compiler and development packages  <- this file only
#   engine        compiled C++ engine                <- the C++ source of the engine
#   runtime       run-time system packages, user     <- this file only
#   base          pinned Python dependencies         <- pyproject.toml, uv.lock
#   core          the gfootball package              <- any file (takes seconds)
# A change of a Python file does not compile the engine again.
#
# The compiler is only in the build-system and engine stages. The images
# (core, examples) are built on the runtime stage: they have no compiler and
# no development packages, and their default user is not root.
#
# The build needs BuildKit (the default builder since Docker Engine 23.0).

ARG DOCKER_BASE=ubuntu:24.04
# uv is pinned in its own stage, so that Dependabot can see and update the tag.
FROM ghcr.io/astral-sh/uv:0.13.7 AS uv

# ---- build-system: the packages that the compile of the engine needs ---------
FROM $DOCKER_BASE AS build-system
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get --no-install-recommends install -yq git cmake build-essential ccache \
  libgl1-mesa-dev libsdl2-dev \
  libsdl2-image-dev libsdl2-ttf-dev libsdl2-gfx-dev \
  libboost-thread-dev libboost-system-dev libboost-filesystem-dev \
  libdirectfb-dev libst-dev \
  python3 python3-dev python3-psutil \
  && rm -rf /var/lib/apt/lists/*
COPY --from=uv /uv /usr/local/bin/

# ---- engine: compile the C++ engine -----------------------------------------
# Only the inputs of the compile are copied (not the engine data or its
# __init__.py), so this stage is built again only when the C++ source, the
# CMake files, the build script, pyproject.toml or uv.lock change (uv.lock
# gives the version of pybind11). ccache keeps the compiler output
# between builds on the same machine, so a change of the engine source
# compiles only the files that the change affects.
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
COPY gfootball/build_game_engine.sh /gfootball/gfootball/build_game_engine.sh
COPY pyproject.toml uv.lock /gfootball/
# The module file has the tag of the Python version in its name. The copy
# with a fixed name is the file that the later stages mount.
RUN --mount=type=cache,target=/ccache \
  cd /gfootball \
  && uv export -q --locked --no-emit-project --only-group build --no-hashes -o /tmp/requirements-build.txt \
  && uv pip install --system --break-system-packages --no-cache -r /tmp/requirements-build.txt \
  && GFOOTBALL_DEBUG_SYMBOLS=$GFOOTBALL_DEBUG_SYMBOLS gfootball/build_game_engine.sh \
  && cp third_party/gfootball_engine/_gameplayfootball.*.so /gfootball/_gameplayfootball.so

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
  && uv pip install --system --break-system-packages --no-cache -r /tmp/requirements.txt 'setuptools>=77' 'packaging>=24.2'

# ---- core: the environment ---------------------------------------------------
FROM base AS core
# The package is installed from the build context, which is mounted for this
# command only. Thus the image has one copy of the engine data, in the
# installed package, and no third_party directory. (The installed package
# gfootball_engine has the C++ source files of the engine, about 2 MB,
# because MANIFEST.in includes them.)
# GFOOTBALL_USE_PREBUILT_SO=1 makes setup.py use the engine from the engine
# stage and not compile it. The dependencies are installed already, so use
# --no-deps.
RUN --mount=type=bind,target=/src,rw \
    --mount=type=bind,from=engine,source=/gfootball/_gameplayfootball.so,target=/engine/_gameplayfootball.so \
  cd /src \
  && mkdir -p third_party/gfootball_engine/lib \
  && cp /engine/_gameplayfootball.so third_party/gfootball_engine/lib/prebuilt_gameplayfootball.so \
  && GFOOTBALL_USE_PREBUILT_SO=1 \
     uv pip install --system --break-system-packages --no-cache --no-build-isolation --no-deps .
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
  && uv pip install --system --break-system-packages --no-cache -r /tmp/requirements.txt 'setuptools>=77' 'packaging>=24.2'

# ---- examples: the environment with the training example dependencies -------
FROM examples-base AS examples
# The same steps as in the core stage.
RUN --mount=type=bind,target=/src,rw \
    --mount=type=bind,from=engine,source=/gfootball/_gameplayfootball.so,target=/engine/_gameplayfootball.so \
  cd /src \
  && mkdir -p third_party/gfootball_engine/lib \
  && cp /engine/_gameplayfootball.so third_party/gfootball_engine/lib/prebuilt_gameplayfootball.so \
  && GFOOTBALL_USE_PREBUILT_SO=1 \
     uv pip install --system --break-system-packages --no-cache --no-build-isolation --no-deps .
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
