# Copyright 2019 Google LLC
#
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
"""pytest configuration.

This file is in the repository root, so pytest puts the root first in the
import path. The tests then import the gfootball package from this directory
and the compiled engine (gfootball_engine) from the installed package.
"""

import math
import os

import pytest


def pytest_addoption(parser):
  parser.addoption(
      '--fast', action='store_true',
      help='Quick check: the two long tests of football_env_test.py '
      '(test_setstate, test_symmetry) run 10 steps, not 3000. Not a '
      'replacement for the full run.')


def pytest_configure(config):
  if config.getoption('--fast'):
    # The test module reads this variable when it is imported.
    os.environ['GFOOTBALL_FAST_TESTS'] = '1'


# The tests that take most of the time (about 30 s and 16 s; all other tests
# take 2 s or less).
_LONG_TESTS = ('test_setstate', 'test_symmetry')


def pytest_collection_modifyitems(config, items):
  """Puts the long tests far apart when pytest-xdist runs the tests.

  pytest-xdist gives each worker process a batch of adjacent tests, and a
  worker runs its tests one after the other. The two long tests are adjacent
  in the default order, so one worker would run both. With a large distance
  between them, different workers run them at the same time.
  """
  if not hasattr(config, 'workerinput'):
    # Not a pytest-xdist worker: keep the default order.
    return
  long_tests = [item for item in items if item.name.startswith(_LONG_TESTS)]
  if len(long_tests) < 2:
    return
  others = [item for item in items if item not in long_tests]
  step = len(others) // len(long_tests)
  ordered = []
  for index, long_test in enumerate(long_tests):
    ordered.append(long_test)
    end = None if index == len(long_tests) - 1 else (index + 1) * step
    ordered.extend(others[index * step:end])
  items[:] = ordered


def _cgroup_cpu_limit():
  """Returns the CPU limit of the container (docker run --cpus=N), or None.

  Reads the limit of control group version 2 only.
  """
  try:
    with open('/sys/fs/cgroup/cpu.max') as f:
      quota, period = f.read().split()
    if quota == 'max':
      return None
    return int(quota) / int(period)
  except (OSError, ValueError):
    return None


def _usable_cpus():
  """Returns the number of CPUs that this process can use."""
  usable = os.cpu_count() or 1
  if hasattr(os, 'sched_getaffinity'):
    # Less than the total with `docker run --cpuset-cpus` or `taskset`.
    usable = min(usable, len(os.sched_getaffinity(0)))
  limit = _cgroup_cpu_limit()
  if limit is not None:
    usable = min(usable, max(1, math.ceil(limit)))
  return usable


def _xdist_default_workers(logical):
  """Returns the number of workers that pytest-xdist uses for `-n auto`.

  This is the number of physical cores if psutil is installed (`-n logical`:
  the number of logical CPUs), and if not, the number of logical CPUs.
  """
  try:
    import psutil
  except ImportError:
    return os.cpu_count() or 1
  return psutil.cpu_count(logical=logical) or os.cpu_count() or 1


@pytest.hookimpl(optionalhook=True)
def pytest_xdist_auto_num_workers(config):
  """Number of worker processes for `pytest -n auto`.

  pytest-xdist uses the number of CPU cores of the machine. A container with
  a CPU limit then gets more worker processes than CPUs, and the tests
  become slower. If the process can use fewer CPUs than the pytest-xdist
  default, this hook returns that number. If not, it returns None and
  pytest-xdist uses its default. The hook does nothing if the variable
  PYTEST_XDIST_AUTO_NUM_WORKERS is set.
  """
  if os.environ.get('PYTEST_XDIST_AUTO_NUM_WORKERS'):
    return None
  default = _xdist_default_workers(
      logical=config.option.numprocesses == 'logical')
  usable = _usable_cpus()
  return usable if usable < default else None
