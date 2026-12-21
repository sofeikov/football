#!/bin/bash
set -e
docker build --build-arg DOCKER_BASE=ubuntu:24.04 . -t gfootball_docker_test
docker run --gpus all -v /tmp/.X11-unix:/tmp/.X11-unix:rw --entrypoint bash -it gfootball_docker_test -c 'set -e; for x in `find gfootball/env -name *_test.py`; do UNITTEST_IN_DOCKER=1 PYTHONPATH=/ python3 $x; done'

docker build --build-arg DOCKER_BASE=ubuntu:24.04 . -t gfootball_docker_test -f Dockerfile_examples
docker run --entrypoint bash -it gfootball_docker_test -c 'set -e; python3 gfootball/examples/sb3_ppo_test.py; python3 -m gfootball.examples.run_ppo --level=academy_empty_goal_close --num_timesteps=10000'
echo "Test successful!!!"
