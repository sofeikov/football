# coding=utf-8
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


"""The game engine: the compiled module, the game data and the font."""

import logging
import os
import sys

gfootball_dir = os.path.dirname(os.path.abspath(__file__))
game_path = gfootball_dir
font_file = os.path.join(gfootball_dir, 'fonts/AlegreyaSansSC-ExtraBold.ttf')
if 'MESA_GL_VERSION_OVERRIDE' not in os.environ:
  os.environ['MESA_GL_VERSION_OVERRIDE'] = '3.2'
if 'MESA_GLSL_VERSION_OVERRIDE' not in os.environ:
  os.environ['MESA_GLSL_VERSION_OVERRIDE'] = '150'
if 'GFOOTBALL_FONT' not in os.environ:
  os.environ['GFOOTBALL_FONT'] = font_file
data_dir = os.path.join(gfootball_dir, 'data')
if 'GFOOTBALL_DATA_DIR' not in os.environ:
  os.environ['GFOOTBALL_DATA_DIR'] = data_dir

try:
  from . import _gameplayfootball
  from ._gameplayfootball import *
except ImportError:
  logging.warning(
      'Cannot import the game engine module (gfootball_engine.'
      '_gameplayfootball) from %s. Install the package to compile the '
      'engine: uv pip install .', gfootball_dir)
  raise

# Dump files that earlier versions wrote refer to the module with the name
# "_gameplayfootball" (it was a top-level module). This name keeps them
# readable.
sys.modules.setdefault('_gameplayfootball', _gameplayfootball)
