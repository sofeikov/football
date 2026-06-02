ARG DOCKER_BASE
FROM $DOCKER_BASE

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get --no-install-recommends install -yq git cmake build-essential \
  libgl1-mesa-dev libsdl2-dev \
  libsdl2-image-dev libsdl2-ttf-dev libsdl2-gfx-dev libboost-all-dev \
  libdirectfb-dev libst-dev mesa-utils xvfb x11vnc \
  python3-pip

# gym==0.21.0 (a dependency) only parses with setuptools<66; pin the build tools.
RUN python3 -m pip install --upgrade "pip<24" "setuptools<66" "wheel<0.40"
# `six` is imported (six.moves) but not declared as a dependency.
RUN python3 -m pip install psutil six
RUN printf 'setuptools<66\nwheel<0.40\n' > /tmp/pip-constraints.txt

COPY . /gfootball
# PIP_CONSTRAINT keeps pip's isolated build env from re-fetching a newer setuptools.
RUN cd /gfootball && PIP_CONSTRAINT=/tmp/pip-constraints.txt python3 -m pip install .
WORKDIR '/gfootball'
