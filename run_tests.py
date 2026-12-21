#!/usr/bin/env python3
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
"""Runs the Python test files in parallel.

  python3 run_tests.py                    # gfootball/env/*_test.py
  python3 run_tests.py --examples         # also gfootball/examples/*_test.py
  python3 run_tests.py --fast             # quick check, see below
  python3 run_tests.py -j 4 path/to/x_test.py

Each test file runs in its own process. football_env_test.py uses most of the
time, so it is split into shards that run at the same time (the sharding
protocol of absltest: TEST_TOTAL_SHARDS and TEST_SHARD_INDEX).

The tests import the gfootball package from the directory of this file, and
the compiled engine (gfootball_engine) from the installed package. Thus a
change of a Python file needs no new install and no new Docker image.

--fast sets GFOOTBALL_FAST_TESTS=1, which makes the two long tests of
football_env_test.py (test_setstate, test_symmetry) run 10 steps, not 3000.
Use it for a quick check during development. It is not a replacement for the
full run.

The output of a test process is shown only if the process fails.
"""

import argparse
import concurrent.futures
import glob
import os
import re
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.abspath(__file__))

# Test files that are split into shards, and the maximum number of shards.
# The largest useful number is the number of tests in the file.
MAX_SHARDS = {'football_env_test.py': 12}


def parse_args():
  parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
  parser.add_argument('paths', nargs='*', help='Test files. Default: '
                      'gfootball/env/*_test.py.')
  parser.add_argument('--examples', action='store_true', help='Also run '
                      'gfootball/examples/*_test.py (needs the "examples" '
                      'dependencies).')
  parser.add_argument('--fast', action='store_true', help='Set '
                      'GFOOTBALL_FAST_TESTS=1: the two long tests run 10 '
                      'steps, not 3000.')
  parser.add_argument('-j', '--jobs', type=int, default=available_cpus(),
                      help='Number of processes that run at the same time. '
                      'Default: the number of available CPUs.')
  return parser.parse_args()


def available_cpus():
  if hasattr(os, 'sched_getaffinity'):
    return len(os.sched_getaffinity(0))
  return os.cpu_count() or 1


def build_jobs(paths, jobs, fast=False):
  """Returns a list of (label, command, environment) tuples."""
  env = dict(os.environ)
  # The runner sets the shard variables for each process.
  env.pop('TEST_TOTAL_SHARDS', None)
  env.pop('TEST_SHARD_INDEX', None)
  env['PYTHONPATH'] = os.pathsep.join(
      p for p in (ROOT, env.get('PYTHONPATH')) if p)
  # No .pyc files: in a container with a mounted source directory, root
  # would own them on the host.
  env.setdefault('PYTHONDONTWRITEBYTECODE', '1')
  if fast:
    env['GFOOTBALL_FAST_TESTS'] = '1'
  result = []
  for path in paths:
    shards = min(MAX_SHARDS.get(os.path.basename(path), 1), jobs)
    for index in range(shards):
      job_env = dict(env)
      name = os.path.relpath(path, ROOT)
      label = name
      if shards > 1:
        job_env['TEST_TOTAL_SHARDS'] = str(shards)
        job_env['TEST_SHARD_INDEX'] = str(index)
        label += f' [shard {index + 1}/{shards}]'
      result.append((name, label, [sys.executable, path], job_env))
  return result


def run_job(job):
  name, label, command, env = job
  start = time.monotonic()
  process = subprocess.run(command, env=env, cwd=ROOT, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, text=True, errors='replace')
  return (name, label, process.returncode, time.monotonic() - start,
          process.stdout)


def main():
  args = parse_args()
  paths = [os.path.abspath(p) for p in args.paths]
  if not paths:
    paths = sorted(glob.glob(os.path.join(ROOT, 'gfootball/env/*_test.py')))
  if args.examples:
    paths += sorted(
        glob.glob(os.path.join(ROOT, 'gfootball/examples/*_test.py')))
  jobs = build_jobs(paths, max(1, args.jobs), args.fast)

  start = time.monotonic()
  failed = []
  tests = 0
  # Number of tests that ran, for each test file.
  tests_of_file = {job[0]: 0 for job in jobs}
  with concurrent.futures.ThreadPoolExecutor(max(1, args.jobs)) as executor:
    for name, label, code, seconds, output in executor.map(run_job, jobs):
      ran = re.findall(r'^Ran (\d+) tests? in', output, re.MULTILINE)
      count = sum(int(n) for n in ran)
      tests += count
      tests_of_file[name] += count
      status = 'OK  ' if code == 0 else 'FAIL'
      print(f'{status} {seconds:6.1f} s  {count:3d} tests  {label}',
            flush=True)
      if code != 0:
        failed.append(label)
        print(output, flush=True)

  seconds = time.monotonic() - start
  print(f'{tests} tests, {len(jobs)} processes, {seconds:.1f} s, '
        f'{len(failed)} failed')
  for label in failed:
    print(f'FAILED: {label}')
  # A run in which a test file ran no tests is a failure, not a success.
  empty = [name for name, count in tests_of_file.items() if count == 0]
  for name in empty:
    print(f'FAILED: no tests ran in {name}')
  if not jobs:
    print('FAILED: found no test files')
  return 1 if failed or empty or not jobs else 0


if __name__ == '__main__':
  sys.exit(main())
