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

"""Feature extractors for Stable-Baselines3 (PyTorch) policies.

gfootball_impala_cnn is the architecture used in the paper
(https://arxiv.org/pdf/1907.11180.pdf). It is illustrated in the appendix.
It is similar to the Large architecture from the IMPALA paper, but it has 4 big
blocks instead of 3.
"""

from stable_baselines3.common.torch_layers import BaseFeaturesExtractor
import torch
from torch import nn


class _ResidualBlock(nn.Module):
  """Two 3x3 convolutions with a skip connection."""

  def __init__(self, channels):
    super().__init__()
    self.conv0 = nn.Conv2d(channels, channels, 3, padding=1)
    self.conv1 = nn.Conv2d(channels, channels, 3, padding=1)

  def forward(self, x):
    out = self.conv0(torch.relu(x))
    out = self.conv1(torch.relu(out))
    return out + x


class ImpalaCNN(BaseFeaturesExtractor):
  """IMPALA residual CNN.

  Each entry of `depths` adds one block: a 3x3 convolution, a 3x3 max pool
  with stride 2, and two residual blocks. A linear layer with `features_dim`
  units follows the last block.

  Stable-Baselines3 gives the observations as float tensors in the
  (batch, channels, height, width) layout, already divided by 255.
  """

  def __init__(self, observation_space, features_dim=256,
               depths=(16, 32, 32)):
    super().__init__(observation_space, features_dim)
    layers = []
    in_channels = observation_space.shape[0]
    for depth in depths:
      layers += [
          nn.Conv2d(in_channels, depth, 3, padding=1),
          nn.MaxPool2d(3, stride=2, padding=1),
          _ResidualBlock(depth),
          _ResidualBlock(depth),
      ]
      in_channels = depth
    layers += [nn.ReLU(), nn.Flatten()]
    self.cnn = nn.Sequential(*layers)
    with torch.no_grad():
      sample = torch.zeros((1,) + tuple(observation_space.shape))
      flat_size = self.cnn(sample).shape[1]
    self.linear = nn.Sequential(nn.Linear(flat_size, features_dim), nn.ReLU())

  def forward(self, observations):
    return self.linear(self.cnn(observations))


# Maps the --policy flag of run_ppo.py to `policy_kwargs` of the
# Stable-Baselines3 'CnnPolicy'. `net_arch=[]` puts the policy and value heads
# directly on the extracted features, as OpenAI Baselines did.
POLICY_KWARGS = {
    # Nature CNN (the Stable-Baselines3 default for image observations).
    'cnn': {},
    'impala_cnn': {
        'features_extractor_class': ImpalaCNN,
        'features_extractor_kwargs': {'depths': (16, 32, 32)},
        'net_arch': [],
    },
    'gfootball_impala_cnn': {
        'features_extractor_class': ImpalaCNN,
        'features_extractor_kwargs': {'depths': (16, 32, 32, 32)},
        'net_arch': [],
    },
}
