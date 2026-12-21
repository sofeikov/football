# syntax=docker/dockerfile:1
#
# Images of Google Research Football. One file, two images:
#
#   docker build . -t gfootball                             # environment only
#   docker build . -t gfootball-examples --target examples  # + PyTorch, Stable-Baselines3
#
# The stages are ordered so that a change rebuilds only what depends on it:
#   system    system packages                  <- this file only
#   engine    compiled C++ engine              <- the C++ source of the engine
#   base      pinned Python dependencies       <- pyproject.toml, uv.lock
#   core      the gfootball package            <- any file (takes seconds)
# A change of a Python file does not compile the engine again.
#
# The build needs BuildKit (the default builder since Docker Engine 23.0).

ARG DOCKER_BASE=ubuntu:24.04
# uv is pinned in its own stage, so that Dependabot can see and update the tag.
FROM ghcr.io/astral-sh/uv:0.13.7 AS uv

# ---- system: system packages ------------------------------------------------
FROM $DOCKER_BASE AS system
ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get --no-install-recommends install -yq git cmake build-essential ccache \
  libgl1-mesa-dev libsdl2-dev \
  libsdl2-image-dev libsdl2-ttf-dev libsdl2-gfx-dev \
  libboost-python-dev libboost-thread-dev libboost-system-dev libboost-filesystem-dev \
  libdirectfb-dev libst-dev mesa-utils xvfb x11vnc \
  python3 python3-dev python3-psutil \
  && rm -rf /var/lib/apt/lists/*

# ---- engine: compile the C++ engine -----------------------------------------
# Only the inputs of the compile are copied (not the engine data or its
# __init__.py), so this stage is built again only when the C++ source, the
# CMake files or the build script change. ccache keeps the compiler output
# between builds on the same machine, so a change of the engine source
# compiles only the files that the change affects.
# To compile with debug symbols: --build-arg GFOOTBALL_DEBUG_SYMBOLS=ON
FROM system AS engine
ARG GFOOTBALL_DEBUG_SYMBOLS=OFF
ENV CCACHE_DIR=/ccache \
    CMAKE_C_COMPILER_LAUNCHER=ccache \
    CMAKE_CXX_COMPILER_LAUNCHER=ccache
COPY third_party/gfootball_engine/CMakeLists.txt \
     third_party/gfootball_engine/sources.cmake \
     third_party/gfootball_engine/ai.cpp \
     third_party/gfootball_engine/ai.hpp \
     /gfootball/third_party/gfootball_engine/
COPY third_party/gfootball_engine/CMakeModules \
     /gfootball/third_party/gfootball_engine/CMakeModules
COPY third_party/gfootball_engine/src /gfootball/third_party/gfootball_engine/src
COPY gfootball/build_game_engine.sh /gfootball/gfootball/build_game_engine.sh
RUN --mount=type=cache,target=/ccache \
  cd /gfootball && GFOOTBALL_DEBUG_SYMBOLS=$GFOOTBALL_DEBUG_SYMBOLS gfootball/build_game_engine.sh

# ---- base: uv and the Python dependencies at the versions in uv.lock ---------
FROM system AS base
# This project is managed with uv; there is no pip or requirements.txt.
# The `play` extra (pygame) is installed so that gfootball.play_game works in
# the image.
# The `test` group (pytest) is installed so that the tests run in the image.
COPY --from=uv /uv /uvx /usr/local/bin/
COPY pyproject.toml uv.lock /gfootball/
RUN cd /gfootball \
  && uv export -q --locked --no-emit-project --no-dev --group test --no-hashes --extra play -o /tmp/requirements.txt \
  && uv pip install --system --break-system-packages -r /tmp/requirements.txt 'setuptools>=77' 'packaging>=24.2'

# ---- core: the environment ---------------------------------------------------
FROM base AS core
COPY --from=engine /gfootball/third_party/gfootball_engine/libgame.so \
  /gfootball/third_party/gfootball_engine/lib/prebuilt_gameplayfootball.so
COPY . /gfootball
# GFOOTBALL_USE_PREBUILT_SO=1 makes setup.py use the engine from the engine
# stage and not compile it. The dependencies are installed already, so use
# --no-deps.
RUN cd /gfootball && GFOOTBALL_USE_PREBUILT_SO=1 \
  uv pip install --system --break-system-packages --no-build-isolation --no-deps .
WORKDIR /gfootball
# No .pyc files. With a source directory that is mounted into the container,
# root would own them on the host.
ENV PYTHONDONTWRITEBYTECODE=1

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
  && uv pip install --system --break-system-packages -r /tmp/requirements.txt 'setuptools>=77' 'packaging>=24.2'

# ---- examples: the environment with the training example dependencies -------
FROM examples-base AS examples
COPY --from=engine /gfootball/third_party/gfootball_engine/libgame.so \
  /gfootball/third_party/gfootball_engine/lib/prebuilt_gameplayfootball.so
COPY . /gfootball
RUN cd /gfootball && GFOOTBALL_USE_PREBUILT_SO=1 \
  uv pip install --system --break-system-packages --no-build-isolation --no-deps .
WORKDIR /gfootball
# No .pyc files. With a source directory that is mounted into the container,
# root would own them on the host.
ENV PYTHONDONTWRITEBYTECODE=1

# ---- default target: the core image ------------------------------------------
FROM core
