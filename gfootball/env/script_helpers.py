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


"""Set of functions used by command line scripts."""

from gfootball.env import config
from gfootball.env import football_action_set
from gfootball.env import football_env
from gfootball.env import observation_processor

from collections.abc import Mapping
import copy
import pickle
import os
import tempfile
from typing import Any


class ScriptHelpers:
  """Set of methods used by command line scripts."""

  def __init__(self):
    pass

  def __modify_trace(self, replay, fps):
    """Adopt replay to the new framerate and add additional steps at the end."""
    trace = []
    min_fps = replay[0]['debug']['config']['physics_steps_per_frame']
    assert fps % min_fps == 0, (
        f'Trace has to be rendered in framerate being multiple of {min_fps}')
    assert fps <= 100, ('Framerate of up to 100 is supported')
    empty_steps = int(fps / min_fps) - 1
    for f in replay:
      trace.append(f)
      idle_step = copy.deepcopy(f)
      idle_step['debug']['action'] = [football_action_set.action_idle
                                     ] * len(f['debug']['action'])
      for _ in range(empty_steps):
        trace.append(idle_step)
    # Add some empty steps at the end, so that we can record videos.
    for _ in range(10):
      trace.append(idle_step)
    return trace

  def __build_players(self, dump_file, spec):
    players = []
    for player in spec:
      players.extend([f'replay:path={dump_file},left_players=1'] *
                     config.count_left_players(player))
      players.extend([f'replay:path={dump_file},right_players=1'] *
                     config.count_right_players(player))
    return players

  def load_dump(self, dump_file: str) -> list[dict[str, Any]]:
    dump = []
    with open(dump_file, 'rb') as in_fd:
      while True:
        try:
          step = pickle.load(in_fd)
        except EOFError:
          return dump
        dump.append(step)

  def dump_to_txt(self, dump_file: str, output: str,
                  include_debug: bool) -> None:
    with open(output, 'w'):
      dump = self.load_dump(dump_file)
    if not include_debug:
      for s in dump:
        if 'debug' in s:
          del s['debug']
    with open(output, 'w') as f:
      f.write(str(dump))

  def dump_to_video(self, dump_file: str) -> None:
    dump = self.load_dump(dump_file)
    cfg = config.Config(dump[0]['debug']['config'])
    cfg['dump_full_episodes'] = True
    cfg['write_video'] = True
    cfg['display_game_stats'] = True
    processor = observation_processor.ObservationProcessor(cfg)
    processor.write_dump('episode_done')
    for frame in dump:
      processor.update(frame)

  def replay(self, dump: str, fps: int = 10,
             config_update: Mapping[str, Any] | None = None,
             directory: str | None = None, render: bool = True) -> None:
    """Plays a dump again and writes a video and a new dump.

    Args:
      dump: path of the dump file.
      fps: frames for each second of the video.
      config_update: config values that replace those of the dump. The
        function does not change this dictionary.
      directory: directory for the output files. If it is not set, the
        directory comes from `config_update` or from the config in the dump
        (the `tracesdir` of the run that wrote the dump).
      render: if True, the game window is shown.
    """
    replay = self.load_dump(dump)
    assert replay[0]['debug']['frame_cnt'] == 0, (
        'Trace does not start from the beginning of the episode, can not replay')
    trace = self.__modify_trace(replay, fps)
    # A copy, because the values below must not go into the dictionary of the
    # caller.
    config_update = dict(config_update or {})
    config_update['physics_steps_per_frame'] = int(100 / fps)
    config_update['real_time'] = False
    if directory:
      config_update['tracesdir'] = directory
    config_update['write_video'] = True
    # The replay players read the trace from this file when the environment
    # is made.
    fd, temp_path = tempfile.mkstemp(suffix='.dump')
    try:
      with os.fdopen(fd, 'wb') as f:
        for step in trace:
          pickle.dump(step, f)
      cfg = config.Config(replay[0]['debug']['config'])
      cfg['players'] = self.__build_players(temp_path, cfg['players'])
      cfg.update(config_update)
      env = football_env.FootballEnv(cfg)
      if render:
        env.render()
      env.reset()
      done = False
      try:
        while not done:
          _, _, done, _, _ = env.step([])
      except KeyboardInterrupt:
        env.write_dump('shutdown')
        exit(1)
    finally:
      os.remove(temp_path)
