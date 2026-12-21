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

"""Google Research Football."""

from gfootball.env import scenario_builder

from gymnasium.envs.registration import register


# The environments accept render_mode ('human' or 'rgb_array'), and
# gymnasium.make adds the passive environment checker. With more than one
# controlled player (number_of_left_players_agent_controls > 1) the reward is
# an array, and the checker gives a warning. With representation='raw' the
# environment has no observation space, and the checker raises an exception.
# Pass disable_env_checker=True to gymnasium.make to turn the checker off.
for env_name in scenario_builder.all_scenarios():
  register(
      id=f'GFootball-{env_name}-SMM-v0',
      entry_point='gfootball.env:create_environment',
      kwargs={
          'env_name': env_name,
          'representation': 'extracted'
      },
  )

  register(
      id=f'GFootball-{env_name}-Pixels-v0',
      entry_point='gfootball.env:create_environment',
      kwargs={
          'env_name': env_name,
          'representation': 'pixels'
      },
  )

  register(
      id=f'GFootball-{env_name}-simple115-v0',
      entry_point='gfootball.env:create_environment',
      kwargs={
          'env_name': env_name,
          'representation': 'simple115'
      },
  )

  register(
      id=f'GFootball-{env_name}-simple115v2-v0',
      entry_point='gfootball.env:create_environment',
      kwargs={
          'env_name': env_name,
          'representation': 'simple115v2'
      },
  )
