#!/bin/bash

# PPO hyperparameters from the paper (https://arxiv.org/abs/1907.11180).
# The paper used OpenAI Baselines (TensorFlow). This script runs the
# Stable-Baselines3 (PyTorch) port. Differences from Baselines: the value
# update is not clipped, and the policies lstm and mlp are not available.
# The port was not checked against the results of the paper.

python3 -u -m gfootball.examples.run_ppo \
  --level 11_vs_11_easy_stochastic \
  --reward_experiment scoring \
  --policy impala_cnn \
  --cliprange 0.115 \
  --gamma 0.997 \
  --ent_coef 0.00155 \
  --num_timesteps 50000000 \
  --max_grad_norm 0.76 \
  --lr 0.00011879 \
  --num_envs 16 \
  --noptepochs 2 \
  --nminibatches 4 \
  --nsteps 512 \
  "$@"

# Needed to add: max_grad_norm

# Good but unsettable defaults:
# Optimizer: adam
# Value-function coefficient is 0.5
# GAE (lam): 0.95
