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


"""Environment wrappers: observations, rewards, frame stacking and dumps."""

from collections.abc import Mapping, Sequence
from typing import Any

import collections
import cv2
from gfootball.env import football_action_set
from gfootball.env import observation_preprocessing
import gymnasium as gym
import numpy as np


def _forward_to_env(self, name: str) -> Any:
  """gym.Wrapper auto-forwarded unknown attribute access to the wrapped env;
  gymnasium 1.x dropped that. gfootball relies on it to reach custom env methods
  (get_state/set_state/write_dump/tracker_setup/observation/disable_render)
  through wrappers that do not define them, so restore the behaviour here."""
  if name.startswith('_') or name == 'env':
    raise AttributeError(name)
  return getattr(self.env, name)


def _forward_render(self, *args: Any, **kwargs: Any) -> Any:
  """gymnasium 1.x Wrapper.render() takes no arguments. FootballEnv.render()
  takes a `mode` ('human' or 'rgb_array'), so pass all arguments through."""
  return self.env.render(*args, **kwargs)


# In the three classes below, `env` has the type Any: the wrapped environment
# is a FootballEnv or a wrapper of this module, and these have functions and
# attributes that gym.Env does not declare (get_state, set_state, write_dump,
# and the low and high limits of the observation space).


class _Wrapper(gym.Wrapper):
  env: Any
  __getattr__ = _forward_to_env
  render = _forward_render


class _ObservationWrapper(gym.ObservationWrapper):
  env: Any
  __getattr__ = _forward_to_env
  render = _forward_render


class _RewardWrapper(gym.RewardWrapper):
  env: Any
  __getattr__ = _forward_to_env
  render = _forward_render


class GetStateWrapper(_Wrapper):
  """The outermost wrapper. It checks that all wrappers support get_state()."""

  def __init__(self, env: gym.Env):
    gym.Wrapper.__init__(self, env)
    self._wrappers_with_support = {
        'CheckpointRewardWrapper', 'FrameStack', 'GetStateWrapper',
        'MultiAgentToSingleAgent', 'SingleAgentRewardWrapper', 'SingleAgentObservationWrapper',
        'SMMWrapper', 'PeriodicDumpWriter', 'Simple115StateWrapper',
        'PixelsStateWrapper'
    }

  def _check_state_supported(self):
    o = self
    while True:
      name = o.__class__.__name__
      if o.__class__.__name__ == 'FootballEnv':
        break
      assert name in self._wrappers_with_support, (
          'get/set state not supported'
          f' by {name} wrapper')
      o = o.env

  def get_state(self) -> bytes:
    self._check_state_supported()
    to_pickle = {}
    return self.env.get_state(to_pickle)

  def set_state(self, state: bytes) -> None:
    self._check_state_supported()
    self.env.set_state(state)


class PeriodicDumpWriter(_Wrapper):
  """A wrapper that only dumps traces/videos periodically."""

  def __init__(self, env: gym.Env, dump_frequency: int,
               render: bool = False):
    gym.Wrapper.__init__(self, env)
    self._dump_frequency = dump_frequency
    self._render = render
    # `env` can be a wrapper (MultiAgentToSingleAgent), and a wrapper does not
    # give access to the private attributes of the environment below it.
    env_config = self.env.unwrapped._config
    self._original_dump_config = {
        'write_video': env_config['write_video'],
        'dump_full_episodes': env_config['dump_full_episodes'],
        'dump_scores': env_config['dump_scores'],
    }
    self._current_episode_number = 0

  def step(self, action: Any) -> tuple[Any, Any, bool, bool, dict[str, Any]]:
    return self.env.step(action)

  def reset(self, *, seed: int | None = None,
            options: dict[str, Any] | None = None) -> tuple[Any, dict[str, Any]]:
    if (self._dump_frequency > 0 and
        (self._current_episode_number % self._dump_frequency == 0)):
      self.env.unwrapped._config.update(self._original_dump_config)
      if self._render:
        self.env.render()
    else:
      self.env.unwrapped._config.update({'write_video': False,
                                         'dump_full_episodes': False,
                                         'dump_scores': False})
      if self._render:
        self.env.disable_render()
    self._current_episode_number += 1
    return self.env.reset(seed=seed, options=options)


class Simple115StateWrapper(_ObservationWrapper):
  """A wrapper that converts an observation to 115-features state."""

  def __init__(self, env: gym.Env, fixed_positions: bool = False):
    """Initializes the wrapper.

    Args:
      env: an envorinment to wrap
      fixed_positions: whether to fix observation indexes corresponding to teams
    Note: simple115v2 enables fixed_positions option.
    """
    gym.ObservationWrapper.__init__(self, env)
    action_shape = np.shape(self.env.action_space)
    shape = (action_shape[0] if len(action_shape) else 1, 115)
    self.observation_space = gym.spaces.Box(
        low=-np.inf, high=np.inf, shape=shape, dtype=np.float32)
    self._fixed_positions = fixed_positions

  def observation(self, observation: Any) -> np.ndarray:
    """Converts an observation into simple115 (or simple115v2) format."""
    return Simple115StateWrapper.convert_observation(observation, self._fixed_positions)

  @staticmethod
  def convert_observation(observation: Sequence[Mapping[str, Any]],
                          fixed_positions: bool) -> np.ndarray:
    """Converts an observation into simple115 (or simple115v2) format.

    Args:
      observation: observation that the environment returns
      fixed_positions: Players and positions are always occupying 88 fields
                       (even if the game is played 1v1).
                       If True, the position of the player will be the same - no
                       matter how many players are on the field:
                       (so first 11 pairs will belong to the first team, even
                       if it has less players).
                       If False, then the position of players from team2
                       will depend on number of players in team1).

    Returns:
      (N, 115) shaped representation, where N stands for the number of players
      being controlled.
    """

    # The positions and directions of the players have
    # 88 = 11 (players) * 2 (teams) * 2 (positions & directions) * 2 (x & y)
    # values. If there were less than 11vs11 players, the missing values are -1.
    result = np.zeros((len(observation), 115), dtype=np.float32)
    result[:, :88] = -1
    for row, obs in zip(result, observation):
      end = 0
      for i, name in enumerate(['left_team', 'left_team_direction',
                                'right_team', 'right_team_direction']):
        begin = i * 22 if fixed_positions else end
        values = np.asarray(obs[name]).reshape(-1)
        end = begin + len(values)
        row[begin:end] = values
      # ball position
      row[88:91] = obs['ball']
      # ball direction
      row[91:94] = obs['ball_direction']
      # one hot encoding of which team owns the ball
      row[94 + obs['ball_owned_team'] + 1] = 1
      # one hot encoding of the active player
      if obs['active'] != -1:
        row[97 + obs['active']] = 1
      # one hot encoding of the game mode
      row[108 + obs['game_mode']] = 1
    return result


class PixelsStateWrapper(_ObservationWrapper):
  """A wrapper that extracts pixel representation."""

  def __init__(self, env: gym.Env, grayscale: bool = True,
               channel_dimensions: tuple[int, int] = (
                   observation_preprocessing.SMM_WIDTH,
                   observation_preprocessing.SMM_HEIGHT)):
    gym.ObservationWrapper.__init__(self, env)
    self._grayscale = grayscale
    self._channel_dimensions = channel_dimensions
    action_shape = np.shape(self.env.action_space)
    self.observation_space = gym.spaces.Box(
        low=0,
        high=255,
        shape=(action_shape[0] if len(action_shape) else 1,
               channel_dimensions[1], channel_dimensions[0],
               1 if grayscale else 3),
        dtype=np.uint8)

  def observation(self, observation: Any) -> np.ndarray:
    o = []
    for player_observation in observation:
      assert 'frame' in player_observation, (
          "Missing 'frame' in observations. Pixel representation requires "
          "rendering and is supported only for players on the left team.")
      frame = player_observation['frame']
      if self._grayscale:
        frame = cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY)
      frame = cv2.resize(frame, (self._channel_dimensions[0],
                                 self._channel_dimensions[1]),
                         interpolation=cv2.INTER_AREA)
      if self._grayscale:
        frame = np.expand_dims(frame, -1)
      o.append(frame)
    return np.array(o, dtype=np.uint8)


class SMMWrapper(_ObservationWrapper):
  """A wrapper that convers observations into a minimap format."""

  def __init__(self, env: gym.Env,
               channel_dimensions: tuple[int, int] = (
                   observation_preprocessing.SMM_WIDTH,
                   observation_preprocessing.SMM_HEIGHT)):
    gym.ObservationWrapper.__init__(self, env)
    self._channel_dimensions = channel_dimensions
    action_shape = np.shape(self.env.action_space)
    shape = (action_shape[0] if len(action_shape) else 1, channel_dimensions[1],
             channel_dimensions[0],
             len(
                 observation_preprocessing.get_smm_layers(
                     self.env.unwrapped._config)))
    self.observation_space = gym.spaces.Box(
        low=0, high=255, shape=shape, dtype=np.uint8)

  def observation(self, observation: Any) -> np.ndarray:
    return observation_preprocessing.generate_smm(
        observation, channel_dimensions=self._channel_dimensions,
        config=self.env.unwrapped._config)


class SingleAgentObservationWrapper(_ObservationWrapper):
  """A wrapper that returns an observation only for the first agent."""

  def __init__(self, env: gym.Env):
    gym.ObservationWrapper.__init__(self, env)
    space = self.env.observation_space
    self.observation_space = gym.spaces.Box(
        low=space.low[0], high=space.high[0], dtype=space.dtype)

  def observation(self, observation: Any) -> Any:
    return observation[0]


class SingleAgentRewardWrapper(_RewardWrapper):
  """A wrapper that converts an observation to a minimap."""

  def __init__(self, env: gym.Env):
    gym.RewardWrapper.__init__(self, env)

  def reward(self, reward: Any) -> Any:
    return reward[0]


class CheckpointRewardWrapper(_RewardWrapper):
  """A wrapper that adds a dense checkpoint reward."""

  def __init__(self, env: gym.Env):
    gym.RewardWrapper.__init__(self, env)
    self._collected_checkpoints = {}
    self._num_checkpoints = 10
    self._checkpoint_reward = 0.1

  def reset(self, *, seed: int | None = None,
            options: dict[str, Any] | None = None) -> tuple[Any, dict[str, Any]]:
    self._collected_checkpoints = {}
    return self.env.reset(seed=seed, options=options)

  def get_state(self, to_pickle: dict[str, Any]) -> bytes:
    to_pickle['CheckpointRewardWrapper'] = self._collected_checkpoints
    return self.env.get_state(to_pickle)

  def set_state(self, state: bytes) -> Any:
    from_pickle = self.env.set_state(state)
    self._collected_checkpoints = from_pickle['CheckpointRewardWrapper']
    return from_pickle

  def reward(self, reward: Any) -> Any:
    observation = self.env.unwrapped.observation()
    if observation is None:
      return reward

    assert len(reward) == len(observation)

    for rew_index in range(len(reward)):
      o = observation[rew_index]
      if reward[rew_index] == 1:
        reward[rew_index] += self._checkpoint_reward * (
            self._num_checkpoints -
            self._collected_checkpoints.get(rew_index, 0))
        self._collected_checkpoints[rew_index] = self._num_checkpoints
        continue

      # Check if the active player has the ball.
      if ('ball_owned_team' not in o or
          o['ball_owned_team'] != 0 or
          'ball_owned_player' not in o or
          o['ball_owned_player'] != o['active']):
        continue

      d = ((o['ball'][0] - 1) ** 2 + o['ball'][1] ** 2) ** 0.5

      # Collect the checkpoints.
      # We give reward for distance 1 to 0.2.
      while (self._collected_checkpoints.get(rew_index, 0) <
             self._num_checkpoints):
        if self._num_checkpoints == 1:
          threshold = 0.99 - 0.8
        else:
          threshold = (0.99 - 0.8 / (self._num_checkpoints - 1) *
                       self._collected_checkpoints.get(rew_index, 0))
        if d > threshold:
          break
        reward[rew_index] += self._checkpoint_reward
        self._collected_checkpoints[rew_index] = (
            self._collected_checkpoints.get(rew_index, 0) + 1)
    return reward


def _concatenate_channels(arrays: Sequence[np.ndarray]) -> np.ndarray:
  """Same as np.concatenate(arrays, axis=-1), but faster for images.

  np.concatenate copies the few channels of each pixel with a separate
  operation. If the channels of a pixel have the size of an integer type, this
  function copies them as one integer.
  """
  first = arrays[0]
  if first.ndim > 1 and all(
      a.shape == first.shape and a.dtype == first.dtype and
      a.flags.c_contiguous for a in arrays):
    pixel_size = first.shape[-1] * first.itemsize
    if pixel_size in (2, 4, 8):
      pixel_type = np.dtype(f'u{pixel_size}')
      result = np.empty(
          first.shape[:-1] + (first.shape[-1] * len(arrays),), first.dtype)
      pixels = result.view(pixel_type)
      for i, a in enumerate(arrays):
        pixels[..., i] = a.view(pixel_type)[..., 0]
      return result
  return np.concatenate(list(arrays), axis=-1)


class FrameStack(_Wrapper):
  """Stack k last observations."""

  def __init__(self, env: gym.Env, k: int):
    gym.Wrapper.__init__(self, env)
    self._k = k
    self.obs = collections.deque([], maxlen=k)
    space = self.env.observation_space
    low = np.concatenate([space.low] * k, axis=-1)
    high = np.concatenate([space.high] * k, axis=-1)
    self.observation_space = gym.spaces.Box(
        low=low, high=high, dtype=space.dtype)

  def reset(self, *, seed: int | None = None,
            options: dict[str, Any] | None = None) -> tuple[Any, dict[str, Any]]:
    observation, info = self.env.reset(seed=seed, options=options)
    self.obs.extend([observation] * self._k)
    return self._get_observation(), info

  def get_state(self, to_pickle: dict[str, Any]) -> bytes:
    to_pickle['FrameStack'] = self.obs
    return self.env.get_state(to_pickle)

  def set_state(self, state: bytes) -> Any:
    from_pickle = self.env.set_state(state)
    self.obs = from_pickle['FrameStack']
    return from_pickle

  def step(self, action: Any) -> tuple[Any, Any, bool, bool, dict[str, Any]]:
    observation, reward, terminated, truncated, info = self.env.step(action)
    self.obs.append(observation)
    return self._get_observation(), reward, terminated, truncated, info

  def _get_observation(self):
    return _concatenate_channels(self.obs)


class MultiAgentToSingleAgent(_Wrapper):
  """Converts raw multi-agent observations to single-agent observation.

  It returns observations of the designated player on the team, so that
  using this wrapper in multi-agent setup is equivalent to controlling a single
  player. This wrapper is used for scenarios with control_all_players set when
  agent controls only one player on the team. It can also be used
  in a standalone manner:

  env = gfootball.env.create_environment(env_name='tests/multiagent_wrapper',
      number_of_left_players_agent_controls=11)
  observations, _ = env.reset()
  single_observation = MultiAgentToSingleAgent.get_observation(observations)
  single_action = agent.run(single_observation)
  actions = MultiAgentToSingleAgent.get_action(single_action, observations)
  env.step(actions)
  """

  def __init__(self, env: gym.Env, left_players: int,
               right_players: int):
    assert left_players < 2
    assert right_players < 2
    players = left_players + right_players
    gym.Wrapper.__init__(self, env)
    # The raw observations of all players from the last reset() or step().
    self._observation: Any = None
    num_actions = self.env._num_actions
    if players > 1:
      self.action_space = gym.spaces.MultiDiscrete([num_actions] * players)
    else:
      self.action_space = gym.spaces.Discrete(num_actions)

  def reset(self, *, seed: int | None = None,
            options: dict[str, Any] | None = None) -> tuple[Any, dict[str, Any]]:
    self._observation, info = self.env.reset(seed=seed, options=options)
    return self._get_observation(), info

  def step(self, action: Any) -> tuple[Any, Any, bool, bool, dict[str, Any]]:
    assert self._observation, 'Reset must be called before step'
    action = MultiAgentToSingleAgent.get_action(action, self._observation)
    self._observation, reward, terminated, truncated, info = self.env.step(action)
    return self._get_observation(), reward, terminated, truncated, info

  def get_state(self, to_pickle: dict[str, Any]) -> bytes:
    return self.env.get_state(to_pickle)

  def set_state(self, state: bytes) -> Any:
    from_pickle = self.env.set_state(state)
    # step() selects the controlled players from the last raw observations.
    # These must agree with the restored state.
    self._observation = self.env.observation()
    return from_pickle

  def _get_observation(self):
    return MultiAgentToSingleAgent.get_observation(self._observation)

  @staticmethod
  def get_observation(
      observation: Sequence[Mapping[str, Any]]) -> list[Mapping[str, Any]]:
    assert 'designated' in observation[
        0], 'Only raw observations can be converted'
    result = []
    for obs in observation:
      if obs['designated'] == obs['active']:
        result.append(obs)
    return result

  @staticmethod
  def get_action(actions: Any,
                 orginal_observation: Sequence[Mapping[str, Any]]) -> list[Any]:
    assert 'designated' in orginal_observation[
        0], 'Only raw observations can be converted'
    if isinstance(actions, np.ndarray):
      actions = actions.tolist()
    if np.ndim(actions) == 0:
      # One controlled player: the action space is Discrete and the action is
      # one number, not a list.
      actions = [actions]
    result: list[Any] = (
        [football_action_set.action_builtin_ai] * len(orginal_observation))
    action_idx = 0
    for idx, obs in enumerate(orginal_observation):
      if obs['designated'] == obs['active']:
        assert action_idx < len(actions)
        result[idx] = actions[action_idx]
        action_idx += 1
    return result
