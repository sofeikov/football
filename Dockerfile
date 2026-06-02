ARG DOCKER_BASE
FROM $DOCKER_BASE

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get --no-install-recommends install -yq git cmake build-essential \
  libgl1-mesa-dev libsdl2-dev \
  libsdl2-image-dev libsdl2-ttf-dev libsdl2-gfx-dev libboost-all-dev \
  libdirectfb-dev libst-dev mesa-utils xvfb x11vnc \
  python3 python3-dev

# This project is managed with uv; there is no pip or requirements.txt. Copy the
# uv binary from its official image instead of installing python3-pip.
COPY --from=ghcr.io/astral-sh/uv:latest /uv /uvx /usr/local/bin/

# Provide the build toolchain + psutil (gfootball/build_game_engine.sh imports
# psutil to size compile parallelism) in the system environment up front, so the
# package builds with --no-build-isolation: the C++ compile step and the
# setuptools backend then share one interpreter.
RUN uv pip install --system --break-system-packages setuptools wheel psutil

COPY . /gfootball
# six and every other runtime dependency come from pyproject.toml.
RUN cd /gfootball && uv pip install --system --break-system-packages --no-build-isolation .
WORKDIR '/gfootball'
