# Running in Docker #
In order to build Docker image you have to checkout GFootball git repository first:

```
git clone https://github.com/sofeikov/football.git
cd football
```

For **rendering** the game on macOS and Windows, we recommend installing the game according to
the instructions for your platform in [Compiling Engine](compile_engine.md).

## Configure Docker for Rendering (Linux only)
In order to see rendered game you need to allow Docker containers access X server:

```
xhost +"local:docker@"
```

This command has to be executed after each reboot. Alternatively you can add this
command to `/etc/profile` to not worry about it in the future.

## Build Docker image

Both images come from the same `Dockerfile`. The build needs BuildKit, which
is the default builder since Docker Engine 23.0. The C++ engine is compiled one
time and both images use it. Docker compiles the engine again only when the
C++ source of the engine, its CMake files, the build script or the system
packages change. After a change of a Python file, the build takes seconds.

### Environment only

```
docker build . -t gfootball
```

### Environment with the PyTorch training example

This image also has PyTorch and Stable-Baselines3, which the example PPO
training (`gfootball/examples/run_ppo.py`) and the `sb3_ppo` player need.

```
docker build . -t gfootball-examples --target examples
```

### Environment with the multi-agent Ray RLlib example

This image has PyTorch and Ray RLlib, which the multi-agent example
(`gfootball/examples/run_multiagent_rllib.py`) needs. It does not have
Stable-Baselines3, and its Gymnasium version is the one that Ray RLlib needs.

```
docker build . -t gfootball-rllib --target rllib
```

By default the `gfootball-examples` and `gfootball-rllib` images get CPU-only
PyTorch wheels. To get the PyPI wheels, which include CUDA support on Linux,
add `--build-arg TORCH_INDEX_URL=https://pypi.org/simple`.

## Content of the images

The images have the installed environment, the Python source with the tests
(in `/gfootball`), `uv`, and Xvfb for a virtual display. They do not have a
compiler or the development packages: the engine is compiled in a build
stage, and the images get the compiled library. `/gfootball` is not the full
repository: it has no `third_party` directory and no `setup.py`, so the
package cannot be built or installed again from it.

## User in the container

The container runs as the user `gfootball` (user ID 1000), not as root.

- To write to a directory of the host, mount it and run the container with
  your user ID: `docker run --user "$(id -u):$(id -g)" -v "$PWD/out:/out" ...`.
  The output files then belong to you. Make the directory before the run.
  If the directory does not exist, Docker makes it as root and the container
  cannot write to it.
- To install system packages or Python packages, run the container as root
  (`docker run --user root ...`), or make an image `FROM gfootball` with
  `USER root` before the install commands.

## Start the Docker image

```
docker run --gpus all -e DISPLAY=$DISPLAY -it -v /tmp/.X11-unix:/tmp/.X11-unix:rw gfootball bash
```

If you get errors related to `--gpus all` flag, you can replace it with `--device /dev/dri/[X]`
adding this flag for every file in the `/dev/dri/` directory. It makes sure that GPU is
visible inside the Docker image. You can also drop it altogether (environment
will try to perform software rendering).

## Run environment

Inside the Docker image you can interact with the environment the same way as in case of local installation.
For example, to play the game yourself you can run:

```
python3 -m gfootball.play_game --action_set=full
```

To run the example PPO training, start the `gfootball-examples` image (the
`examples` target of the `Dockerfile`) in place of `gfootball`:

```
python3 -m gfootball.examples.run_ppo --level=academy_empty_goal_close
```

## Building a docker image under MacOS

You may need to increase memory for building. Go to the docker menu, then
Preferences, then Advanced/Memory and set memory to the 4GB.
