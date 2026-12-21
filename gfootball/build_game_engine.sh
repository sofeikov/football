#!/bin/bash
# Copyright 2019 Google LLC
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

set -e

# Take into account # of cores and available RAM for deciding on compilation parallelism.
# psutil gives the available RAM. Without psutil, use the number of cores.
PARALLELISM=$(python3 -c 'import psutil; import multiprocessing as mp; print(int(max(1,min((psutil.virtual_memory().available/1000000000-1)/0.5, mp.cpu_count()))))' 2>/dev/null \
  || python3 -c 'import os; print(len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else (os.cpu_count() or 1))')

# CMake finds pybind11 through the Python package (a build requirement in
# pyproject.toml). GFOOTBALL_PYTHON selects the Python to build for.
PYTHON="${GFOOTBALL_PYTHON:-python3}"
PYBIND11_DIR=$("$PYTHON" -m pybind11 --cmakedir) || {
  echo "pybind11 is not installed for $PYTHON. Install it: uv pip install 'pybind11>=3.0'" >&2
  exit 1
}

# Delete pre-existing version of CMakeCache.txt to force a clean reconfigure on reinstall.
rm -f third_party/gfootball_engine/CMakeCache.txt
# Delete modules from earlier builds (for example for a different Python version).
rm -f third_party/gfootball_engine/_gameplayfootball*.so
# Set GFOOTBALL_DEBUG_SYMBOLS=ON to compile the engine with debug symbols (-g).
pushd third_party/gfootball_engine && cmake -DGFOOTBALL_DEBUG_SYMBOLS="${GFOOTBALL_DEBUG_SYMBOLS:-OFF}" \
  -DPython_EXECUTABLE="$(command -v "$PYTHON")" -Dpybind11_DIR="$PYBIND11_DIR" . && make -j $PARALLELISM && popd
