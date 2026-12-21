#!/bin/bash
set -e
docker build . -t gfootball_docker_test
docker run --rm gfootball_docker_test python3 -m pytest -n auto

docker build . -t gfootball_docker_test_examples --target examples
docker run --rm gfootball_docker_test_examples bash -c 'set -e; python3 -m pytest -n auto gfootball/examples; python3 -m gfootball.examples.run_ppo --level=academy_empty_goal_close --num_timesteps=10000'

docker build . -t gfootball_docker_test_rllib --target rllib
docker run --rm gfootball_docker_test_rllib bash -c 'set -e; python3 -m pytest -n auto gfootball/examples; python3 -m gfootball.examples.run_multiagent_rllib --num-iters=1 --num-env-runners=1 --train-batch-size=200'
echo "Test successful!!!"
