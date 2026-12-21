#!/bin/bash

# PPO hyperparameters from the paper (https://arxiv.org/abs/1907.11180).
# The paper used OpenAI Baselines (TensorFlow). This script runs the
# Stable-Baselines3 (PyTorch) port. Differences from Baselines: the value
# update is not clipped, and the policies lstm and mlp are not available.
# The port was not checked against the results of the paper.

python3 -u -m gfootball.examples.run_ppo \
  --level 11_vs_11_easy_stochastic \
  --reward_experiment scoring,checkpoints \
  --policy impala_cnn \
  --cliprange 0.08 \
  --gamma 0.993 \
  --ent_coef 0.003 \
  --num_timesteps 50000000 \
  --max_grad_norm 0.64 \
  --lr 0.000343 \
  --num_envs 16 \
  --noptepochs 2 \
  --nminibatches 8 \
  --nsteps 512 \
  "$@"
