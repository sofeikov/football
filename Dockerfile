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

# Pin the build toolchain in the system environment and provide psutil, which
# gfootball/build_game_engine.sh imports to size compile parallelism. Installing
# these up front lets the package build with --no-build-isolation, so the C++
# compile step and the setuptools backend share one interpreter (this replaces
# the old PIP_CONSTRAINT workaround). setuptools<66 is required to build gym's
# legacy sdist.
RUN uv pip install --system --break-system-packages "setuptools<66" "wheel<0.40" psutil

COPY . /gfootball
# six and every other runtime dependency come from pyproject.toml.
RUN cd /gfootball && uv pip install --system --break-system-packages --no-build-isolation .
WORKDIR '/gfootball'
