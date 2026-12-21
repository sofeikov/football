#!/bin/bash
set -e
docker build . -t gfootball_docker_test
docker run --rm --gpus all -v /tmp/.X11-unix:/tmp/.X11-unix:rw -e UNITTEST_IN_DOCKER=1 gfootball_docker_test python3 run_tests.py

docker build . -t gfootball_docker_test_examples --target examples
docker run --rm gfootball_docker_test_examples bash -c 'set -e; python3 gfootball/examples/sb3_ppo_test.py; python3 -m gfootball.examples.run_ppo --level=academy_empty_goal_close --num_timesteps=10000'
echo "Test successful!!!"
