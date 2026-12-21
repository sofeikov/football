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

import ast
import enum
import os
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
      # The role argument has an incorrect type for this test.
      libgame.FormationEntry(0.0, 0.0, 0, False, True)

  def test_type_stub_has_the_names_of_the_module(self):
    """_gameplayfootball.pyi must change together with ai.cpp.

    The test compares the names of the classes and of their public members.
    It does not compare the types.
    """
    stub_path = os.path.join(
        os.path.dirname(libgame.__file__), '_gameplayfootball.pyi')
    with open(stub_path) as stub_file:
      tree = ast.parse(stub_file.read())
    stub_names = {}
    for node in tree.body:
      if not isinstance(node, ast.ClassDef):
        continue
      members = set()
      for item in node.body:
        if isinstance(item, ast.FunctionDef):
          members.add(item.name)
        elif isinstance(item, ast.AnnAssign):
          assert isinstance(item.target, ast.Name)
          members.add(item.target.id)
      stub_names[node.name] = {m for m in members if not m.startswith('_')}

    module_names = {}
    for name, cls in vars(libgame._gameplayfootball).items():
      if not isinstance(cls, type) or name.startswith('_'):
        continue
      if issubclass(cls, enum.Enum):
        members = set(cls.__members__)
      else:
        members = {m for m in vars(cls) if not m.startswith('_')}
      module_names[name] = members

    self.assertEqual(sorted(module_names), sorted(stub_names))
    for name, members in module_names.items():
      self.assertEqual(sorted(members), sorted(stub_names[name]), name)


if __name__ == '__main__':
  unittest.main()
