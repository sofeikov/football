ARG DOCKER_BASE=ubuntu:24.04
# uv is pinned in its own stage, so that Dependabot can see and update the tag.
FROM ghcr.io/astral-sh/uv:0.13.7 AS uv

FROM $DOCKER_BASE

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get --no-install-recommends install -yq git cmake build-essential \
  libgl1-mesa-dev libsdl2-dev \
  libsdl2-image-dev libsdl2-ttf-dev libsdl2-gfx-dev libboost-all-dev \
  libdirectfb-dev libst-dev mesa-utils xvfb x11vnc \
  python3 python3-dev

# This project is managed with uv; there is no pip or requirements.txt. Copy the
# uv binary from its official image instead of installing python3-pip.
COPY --from=uv /uv /uvx /usr/local/bin/

# Install the runtime dependencies at the versions pinned in uv.lock. This layer
# changes only when pyproject.toml or uv.lock change. psutil (a runtime
# dependency) is also needed at build time: gfootball/build_game_engine.sh
# imports it to size the compile parallelism.
COPY pyproject.toml uv.lock /gfootball/
RUN cd /gfootball \
  && uv export -q --locked --no-emit-project --no-dev --no-hashes -o /tmp/requirements.txt \
  && uv pip install --system --break-system-packages -r /tmp/requirements.txt setuptools

# Build the C++ engine and install the package. The dependencies are installed
# already, so use --no-deps. --no-build-isolation makes the C++ compile step and
# the setuptools backend share the system interpreter.
COPY . /gfootball
RUN cd /gfootball && uv pip install --system --break-system-packages --no-build-isolation --no-deps .
WORKDIR '/gfootball'
