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



"""Tests for the Python module of the game engine (gfootball_engine)."""

import enum
import pickle
import unittest

import gfootball_engine as libgame


class EngineBindingTest(unittest.TestCase):

  def test_enumerations_are_int_enums(self):
    for cls in (libgame.e_BackendAction, libgame.e_PlayerRole,
                libgame.e_GameMode, libgame.e_Team, libgame.e_RenderingMode,
                libgame.GameState):
      self.assertTrue(issubclass(cls, enum.IntEnum), cls)
    self.assertEqual(libgame.e_BackendAction.shot, 12)
    self.assertEqual(int(libgame.e_GameMode.e_GameMode_Penalty), 6)
    self.assertLess(libgame.e_BackendAction.idle, libgame.e_BackendAction.left)

  def test_enumeration_pickle(self):
    action = libgame.e_BackendAction.builtin_ai
    self.assertIs(pickle.loads(pickle.dumps(action)), action)

  def test_config_has_no_public_constructor(self):
    with self.assertRaises(TypeError):
      libgame.ScenarioConfig()
    with self.assertRaises(TypeError):
      libgame.GameConfig()

  def test_team_list_is_a_reference(self):
    config = libgame.ScenarioConfig.make()
    self.assertEqual(len(config.left_team), 0)
    config.left_team.append(
        libgame.FormationEntry(-1.0, 0.25, libgame.e_PlayerRole.e_PlayerRole_GK,
                               True, False))
    self.assertEqual(len(config.left_team), 1)
    player = config.left_team[0]
    self.assertIs(player.role, libgame.e_PlayerRole.e_PlayerRole_GK)
    self.assertAlmostEqual(player.position[0], -1.0)
    self.assertAlmostEqual(player.position[1], 0.25)
    self.assertTrue(player.lazy)
    self.assertFalse(player.controllable)
    config.left_team[0].lazy = False
    self.assertFalse(config.left_team[0].lazy)

  def test_ball_position_is_a_reference(self):
    config = libgame.ScenarioConfig.make()
    config.ball_position[0] = 0.5
    config.ball_position[1] = -0.25
    self.assertAlmostEqual(config.ball_position[0], 0.5)
    self.assertAlmostEqual(config.ball_position[1], -0.25)

  def test_coordinate_index_out_of_range(self):
    vector = libgame.Vector3(1.0, 2.0, 3.0)
    self.assertEqual([vector[0], vector[1], vector[2]], [1.0, 2.0, 3.0])
    for index in (-1, 3):
      with self.assertRaises(IndexError):
        vector[index]
      with self.assertRaises(IndexError):
        vector[index] = 0.0
      with self.assertRaises(IndexError):
        libgame.Position()[index]

  def test_enumeration_argument_needs_the_enumeration_type(self):
    with self.assertRaises(TypeError):
      libgame.FormationEntry(0.0, 0.0, 0, False, True)


if __name__ == '__main__':
  unittest.main()
