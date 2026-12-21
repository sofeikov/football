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


"""Script helpers test."""

import glob
import os
import shutil
import zlib
import tempfile
from unittest import mock
from absl.testing import absltest

from gfootball.env import config
from gfootball.env import football_action_set
from gfootball.env import football_env
from gfootball.env import script_helpers

class ScriptHelpersTest(absltest.TestCase):
  """Each test process has its own directory and its own replay.

  Thus the tests do not depend on their order, and they can run in parallel
  processes.
  """

  @classmethod
  def setUpClass(cls):
    super().setUpClass()
    cls._tmpdir = tempfile.mkdtemp(prefix='gfootball_test_')
    cls.addClassCleanup(shutil.rmtree, cls._tmpdir, ignore_errors=True)
    dumps_before = cls.current_dumps()
    cls.generate_replay()
    dumps = cls.current_dumps() - dumps_before
    assert len(dumps) == 1, dumps
    cls._dump = list(dumps)[0]

  @classmethod
  def generate_replay(cls):
    """Generates replay of an episode."""
    cfg = config.Config()
    left_players = 2
    cfg.update({
        'action_set': 'full',
        'level': 'tests.corner_test',
        'dump_full_episodes': True,
        'players': [f'agent:left_players={left_players}',
                    'bot:right_players=1', 'lazy:right_players=1'],
        'tracesdir': cls._tmpdir
    })
    env = football_env.FootballEnv(cfg)
    env.reset()
    actions_cnt = len(football_action_set.get_action_set(cfg))
    done = False
    step = 0
    while not done:
      step += 1
      actions = [(step + x) % actions_cnt for x in range(left_players)]
      _, _, done, _, _ = env.step(actions)
    env.close()

  def compute_hash(self, trace_file):
    replay = script_helpers.ScriptHelpers().load_dump(trace_file)
    hash_value = 0
    for frame in replay:
      del frame['debug']
      hash_value = zlib.adler32(str(tuple(sorted(frame.items()))).encode(),
                                hash_value)
    return hash_value

  @classmethod
  def current_dumps(cls):
    return set(glob.glob(os.path.join(cls._tmpdir, 'episode_done*dump')))

  def test_replay(self):
    """The replay of a dump gives the same frames as the dump."""
    hash1 = self.compute_hash(self._dump)
    replay_dir = tempfile.mkdtemp(dir=self._tmpdir)
    cfg = {
        'dump_full_episodes': True,
    }
    temp_files = []
    real_mkstemp = tempfile.mkstemp

    def recording_mkstemp(*args, **kwargs):
      result = real_mkstemp(*args, **kwargs)
      temp_files.append(result[1])
      return result

    with mock.patch.object(script_helpers.tempfile, 'mkstemp',
                           recording_mkstemp):
      script_helpers.ScriptHelpers().replay(self._dump,
                                            directory=replay_dir,
                                            config_update=cfg,
                                            render=False)
    dump2 = glob.glob(os.path.join(replay_dir, 'episode_done*dump'))
    assert len(dump2) == 1, dump2
    hash2 = self.compute_hash(dump2[0])
    self.assertEqual(hash1, hash2)
    # The replay does not change the dictionary of the caller.
    self.assertEqual(cfg, {'dump_full_episodes': True})
    # The replay removes the temporary trace file that it writes.
    trace_files = [path for path in temp_files if path.endswith('.dump')]
    self.assertLen(trace_files, 1)
    self.assertFalse(os.path.exists(trace_files[0]))

  def test_dump_to_txt(self):
    out_file = os.path.join(tempfile.mkdtemp(dir=self._tmpdir), 'dump.txt')
    script_helpers.ScriptHelpers().dump_to_txt(self._dump, out_file, True)
    self.assertTrue(os.path.isfile(out_file))

  def test_dump_to_video(self):
    script_helpers.ScriptHelpers().dump_to_video(self._dump)


if __name__ == '__main__':
  absltest.main()
