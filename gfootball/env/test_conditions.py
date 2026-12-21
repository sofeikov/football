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

"""Skip conditions for the tests that need rendering.

The decorators work with pytest and with unittest / absltest.
"""

import os
import sys
import unittest


def has_display():
  """Returns True if the game engine can open a window."""
  if 'UNITTEST_IN_DOCKER' in os.environ:
    # Old switch: it turns the rendering tests off.
    return False
  if sys.platform.startswith('linux'):
    return bool(os.environ.get('DISPLAY') or os.environ.get('WAYLAND_DISPLAY'))
  return True


def has_software_rendering():
  return os.environ.get('LIBGL_ALWAYS_SOFTWARE', '0') not in ('', '0')


# For tests that render. On Linux they need an X or Wayland display; a virtual
# display (Xvfb) is sufficient.
needs_display = unittest.skipUnless(
    has_display(), 'Rendering needs a display (DISPLAY is not set, or '
    'UNITTEST_IN_DOCKER is set).')

# For tests that compare rendered pixels with values that were recorded with
# GPU rendering. Software rendering (Mesa llvmpipe) gives other pixels.
needs_gpu_rendering = unittest.skipUnless(
    has_display() and not has_software_rendering(),
    'The expected pixels were recorded with GPU rendering (no display, or '
    'LIBGL_ALWAYS_SOFTWARE is set).')
