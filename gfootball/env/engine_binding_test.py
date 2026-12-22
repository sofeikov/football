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
import numpy as np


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

  def _entry(self, x):
    return libgame.FormationEntry(
        x, 0.0, libgame.e_PlayerRole.e_PlayerRole_CB, False, True)

  def test_team_element_stays_valid_after_append(self):
    team = libgame.ScenarioConfig.make().left_team
    team.append(self._entry(0.5))
    first = team[0]
    for _ in range(5000):
      team.append(self._entry(0.0))
    self.assertEqual(first.position[0], 0.5)
    first.lazy = True
    self.assertTrue(team[0].lazy)

  def test_team_list_functions(self):
    team = libgame.ScenarioConfig.make().left_team
    team.extend([self._entry(0.0), self._entry(0.25)])
    team.extend(team)
    self.assertEqual([entry.position[0] for entry in team],
                     [0.0, 0.25, 0.0, 0.25])
    team[-1] = self._entry(0.5)
    self.assertEqual(team[3].position[0], 0.5)
    for index in (4, -5):
      with self.assertRaises(IndexError):
        team[index]
    with self.assertRaises((TypeError, RuntimeError)):
      # The second element has an incorrect type for this test.
      team.extend([self._entry(0.0), None])  # ty: ignore[invalid-argument-type]
    self.assertEqual(len(team), 4)
    # A function that removes or moves elements makes the references of
    # Python to them invalid.
    for name in ('clear', 'pop', 'insert', '__delitem__'):
      self.assertFalse(hasattr(team, name), name)

  def test_team_list_grows_during_iteration(self):
    team = libgame.ScenarioConfig.make().left_team
    team.append(self._entry(0.5))
    for count, entry in enumerate(team):
      self.assertEqual(entry.position[0], 0.5)
      if count < 1000:
        team.append(self._entry(0.5))
    self.assertEqual(len(team), 1001)

  def test_mark_points(self):
    image = np.zeros((4, 8, 3), dtype=np.uint8)
    # The last two points are outside the image: the marks are on the border.
    points = np.array([-1.0, -0.5, 0.0, 0.0, 5.0, 5.0, -5.0, 0.0])
    libgame.mark_points(image[:, :, 1], points, 255, -1.0, 1.0, -0.5, 0.5)
    marks = [tuple(int(i) for i in mark) for mark in np.argwhere(image)]
    self.assertEqual(marks, [(0, 0, 1), (2, 0, 1), (2, 4, 1), (3, 7, 1)])
    self.assertEqual(int(image.max()), 255)
    # Coordinates that do not fit in an integer.
    image[:] = 0
    libgame.mark_points(image[:, :, 1], np.array([1e30, -1e30]), 255, -1.0, 1.0,
                        -0.5, 0.5)
    self.assertEqual(np.argwhere(image).tolist(), [[0, 7, 1]])
    with self.assertRaises(TypeError):
      # A copy of an image with a different type would lose the marks.
      libgame.mark_points(image[:, :, 1].astype(np.float32), points, 255, -1.0,
                          1.0, -0.5, 0.5)
    for value in (np.nan, np.inf):
      with self.assertRaises(ValueError):
        libgame.mark_points(image[:, :, 1], np.array([value, 0.0]), 255, -1.0,
                            1.0, -0.5, 0.5)

  def test_state_functions_need_a_started_game(self):
    env = libgame.GameEnv()
    with self.assertRaises(RuntimeError):
      env.get_state(b'')
    with self.assertRaises(RuntimeError):
      env.set_state(b'')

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
      libgame.FormationEntry(0.0, 0.0, 0, False, True)  # ty: ignore[invalid-argument-type]

  def test_type_stub_has_the_names_of_the_module(self):
    """_gameplayfootball.pyi must change together with ai.cpp.

    The test compares the names of the classes, the names of their members
    (special functions such as __init__ and __getitem__ included) and which
    attributes can be set. It does not compare the types of the arguments
    and of the results.
    """
    stub_path = os.path.join(
        os.path.dirname(libgame.__file__), '_gameplayfootball.pyi')
    with open(stub_path) as stub_file:
      tree = ast.parse(stub_file.read())
    stub_members = {}
    stub_writable = {}
    for node in tree.body:
      if not isinstance(node, ast.ClassDef):
        continue
      members = set()
      writable = set()
      for item in node.body:
        if isinstance(item, ast.FunctionDef):
          members.add(item.name)
          if any(isinstance(d, ast.Attribute) and d.attr == 'setter'
                 for d in item.decorator_list):
            writable.add(item.name)
        elif isinstance(item, ast.AnnAssign):
          assert isinstance(item.target, ast.Name)
          members.add(item.target.id)
          if not item.target.id.startswith('_'):
            writable.add(item.target.id)
      stub_members[node.name] = members
      stub_writable[node.name] = writable

    def public(names):
      return sorted(name for name in names if not name.startswith('_'))

    module_classes = {
        name: cls for name, cls in vars(libgame._gameplayfootball).items()
        if isinstance(cls, type) and not name.startswith('_')}
    self.assertEqual(sorted(module_classes), sorted(stub_members))
    for name, cls in module_classes.items():
      if issubclass(cls, enum.Enum):
        # The other members of an enumeration come from enum.IntEnum.
        self.assertEqual(sorted(cls.__members__), public(stub_members[name]),
                         name)
        continue
      # Names that Python and pybind11 add to each class.
      members = {
          member for member in vars(cls)
          if member not in ('__doc__', '__module__') and
          'pybind11' not in member}
      # A class with no constructor in ai.cpp has an __init__ that raises
      # TypeError. The stub does not declare it.
      if not (cls.__init__.__doc__ or '').startswith('__init__('):
        members.discard('__init__')
      self.assertEqual(sorted(members), sorted(stub_members[name]), name)
      writable = {
          member for member, value in vars(cls).items()
          if isinstance(value, property) and value.fset is not None}
      self.assertEqual(sorted(writable), sorted(stub_writable[name]), name)


if __name__ == '__main__':
  unittest.main()
