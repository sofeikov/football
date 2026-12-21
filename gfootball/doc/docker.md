# Running in Docker #
In order to build Docker image you have to checkout GFootball git repository first:

```
git clone https://github.com/sofeikov/football.git
cd football
```

For **rendering** the game on macOS and Windows, we recommend installing the game according to
the instructions for your platform in [Compiling Engine](compile_engine.md).

## Build Docker image

All images come from the same `Dockerfile`. The build needs BuildKit, which
is the default builder since Docker Engine 23.0. The C++ engine is compiled one
time and all images use it. Docker compiles the engine again only when the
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

By default the `gfootball-examples` image gets CPU-only PyTorch wheels. To
get the PyPI wheels, which include CUDA support on Linux, add
`--build-arg TORCH_INDEX_URL=https://pypi.org/simple`.

### Environment with the multi-agent Ray RLlib example

The `Dockerfile` has no target for the multi-agent example
(`gfootball/examples/run_multiagent_rllib.py`). Make an image that adds
PyTorch and Ray RLlib to the `gfootball` image:

```
docker build -t gfootball-rllib - <<'EOF'
FROM gfootball
USER root
RUN uv pip install --system --break-system-packages --no-cache \
      torch --index-url https://download.pytorch.org/whl/cpu \
 && uv pip install --system --break-system-packages --no-cache \
      "ray[rllib]==2.61.0"
USER gfootball
EOF
```

The install of Ray replaces the Gymnasium version of the image with the
version that Ray needs.

## Content of the images

The images have the installed environment, the Python source with the tests
(in `/gfootball`), `uv`, and Xvfb for a virtual display. They do not have a
compiler or the development packages: the engine is compiled in a build
stage, and the images get the compiled library. `/gfootball` is not the full
repository: it has no `third_party` directory (the C++ source of the engine),
so the package cannot be built or installed again from it.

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

Without a game window (no display, software rendering only when a virtual
display is started in the container):

```
docker run --rm -it gfootball bash
```

### Show the game window (Linux only)

The container needs access to the X server of the host. For GPU rendering it
also needs the device files of the GPU.

```
docker run --rm -it --device /dev/dri --user "$(id -u):$(id -g)" \
  -e DISPLAY -e XAUTHORITY=/tmp/xauthority \
  -v /tmp/.X11-unix:/tmp/.X11-unix -v "$XAUTHORITY:/tmp/xauthority:ro" \
  gfootball bash
```

- `--user "$(id -u):$(id -g)"`: the container runs with your user ID. The X
  server accepts connections of your user, and in a desktop session your user
  can open the files in `/dev/dri`.
- `XAUTHORITY`: the file with the access key of the X server. If the variable
  is not set on the host, use `$HOME/.Xauthority`.
- `--device /dev/dri`: the GPU. Without it, Mesa uses software rendering.
  If the container cannot open the files in `/dev/dri` (for example when your
  user is not the user of the desktop session), add
  `--group-add "$(stat -c %g /dev/dri/renderD128)"`.
- If the X server refuses the connection, the access key in the `XAUTHORITY`
  file can be for the host name of your machine only. Then add
  `--hostname "$(hostname)"`. (This option was not necessary on the test
  machine and was not tested.)

This command was tested with an Intel GPU (Mesa driver) on an X.Org session:
the tests that render pass with GPU rendering. It was not tested with an
NVIDIA GPU. For the NVIDIA driver, Docker needs the NVIDIA Container Toolkit
and the option `--gpus all` in place of `--device /dev/dri`.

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
