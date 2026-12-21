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

import os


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
