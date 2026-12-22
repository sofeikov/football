# Google Research Football (modernized fork)

Google Research Football (GRF) is a reinforcement-learning environment in which
agents play football in a 3D physics-based simulator. The Google Brain team
released it in 2019 ([paper](https://arxiv.org/abs/1907.11180)). The game engine
is a modified version of the open-source game Gameplay Football by
Bastiaan Konings Schuiling.

This repository is a fork of
[google-research/football](https://github.com/google-research/football). The
upstream project has had no code changes since 2022 and does not install on
current Python versions. This fork makes it build and run on current tools.

| | Upstream | This fork |
|---|---|---|
| Python | Old versions only (needs `gym` 0.21 or older) | 3.10 and later (tested on 3.10 to 3.14) |
| Environment API | OpenAI `gym` 0.x | [Gymnasium](https://gymnasium.farama.org/) 1.x |
| Packaging | `pip`, `setup.py`, `requirements.txt` | [uv](https://docs.astral.sh/uv/), `pyproject.toml`, `uv.lock`, [scikit-build-core](https://scikit-build-core.readthedocs.io/) |
| Training example | TensorFlow 1.15, OpenAI Baselines | PyTorch, [Stable-Baselines3](https://stable-baselines3.readthedocs.io/) |
| Python 2 code (`six`, `__future__`) | present | removed |
| Continuous integration | macOS build only | Linux: lint, environment tests, training example. macOS build. |

The game engine, the scenarios, the observations and the actions are the same
as in upstream version 2.10.3. This fork continues the version numbers at
3.0.0, because the Python API changed. The [CHANGELOG](CHANGELOG) lists the
changes.

## Contents

- [Quick start (Docker)](#quick-start-docker)
- [Install from source](#install-from-source)
- [Use the environment](#use-the-environment)
- [Render a match to video (no GPU, no display)](#render-a-match-to-video-no-gpu-no-display)
- [Train an agent (PyTorch)](#train-an-agent-pytorch)
- [Train more than one agent (Ray RLlib)](#train-more-than-one-agent-ray-rllib)
- [Play the game](#play-the-game)
- [Tests](#tests)
- [Documentation](#documentation)
- [Known limitations](#known-limitations)
- [Citation, credits and license](#citation-credits-and-license)

## Quick start (Docker)

Docker is the recommended method on Linux. It needs no packages on the host,
no GPU and no display. Run all commands from the repository root.

```shell
git clone https://github.com/sofeikov/football.git
cd football

# Build the image (Ubuntu 24.04). The first build compiles the C++ engine and
# takes a few minutes. The build needs BuildKit, which is the default builder
# since Docker Engine 23.0.
docker build . -t gfootball

# Run 3 episodes with random actions.
docker run --rm -v "$PWD/demo:/demo" gfootball python3 /demo/smoke_test.py
# -> action_space Discrete(19), observation_space Box(115,), ... SMOKE OK
```

## Install from source

The supported platform is Linux. This fork is tested on Ubuntu 24.04 with
Python 3.10 to 3.14. The macOS and Windows build instructions in
[compile_engine.md](gfootball/doc/compile_engine.md) come from upstream and
were not tested again for this fork.

1. Install the system packages and uv:

   ```shell
   sudo apt-get install git cmake build-essential libgl1-mesa-dev libsdl2-dev \
     libsdl2-image-dev libsdl2-ttf-dev libsdl2-gfx-dev \
     libdirectfb-dev libst-dev xvfb python3 python3-dev

   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

2. Build the engine and install the package into a virtual environment. The
   install compiles the C++ engine and takes a few minutes.

   ```shell
   git clone https://github.com/sofeikov/football.git
   cd football
   uv venv
   source .venv/bin/activate
   uv pip install .
   ```

3. The package has two optional extras. Use them in place of the last
   command of step 2.

   | Extra | Adds | Needed for |
   |---|---|---|
   | `play` | pygame | The `keyboard` and `gamepad` players, which `play_game` uses by default |
   | `examples` | PyTorch, Stable-Baselines3 | The training example and the `sb3_ppo` player |

   ```shell
   uv pip install ".[play,examples]"
   ```

The `gfootball` package on PyPI is the upstream release. It does not contain
the changes of this fork.

## Use the environment

The environment follows the Gymnasium API.

```python
import gfootball.env as football_env

env = football_env.create_environment(
    env_name='academy_empty_goal_close',  # scenario
    representation='simple115v2',         # observation type
    rewards='scoring,checkpoints')

obs, info = env.reset()
for _ in range(1000):
  action = env.action_space.sample()
  obs, reward, terminated, truncated, info = env.step(action)
  if terminated or truncated:
    obs, info = env.reset()
env.close()
```

- `step()` returns 5 values. `truncated` is always `False`, because the
  environment has no time limit of its own. An episode ends with `terminated`.
- The environments are also registered with Gymnasium:
  `gymnasium.make('gfootball:GFootball-11_vs_11_easy_stochastic-SMM-v0')`.
- To get a rendered frame as an array, create the environment with
  `render_mode='rgb_array'` and call `env.render()`. This also works with
  `gymnasium.make(..., render_mode='rgb_array')`. Rendering needs a display;
  see the next section for a virtual display.
- `env.reset(seed=N)` starts a reproducible sequence of episodes. See
  [Seeding](gfootball/doc/api.md#seeding).
- To let the built-in AI control a player, use the `v2` action set and send the
  `builtin_ai` action. See [demo/bots_video.py](demo/bots_video.py).

More information:
[environment API](gfootball/doc/api.md),
[observations and actions](gfootball/doc/observation.md),
[scenarios](gfootball/doc/scenarios.md),
[multi-agent support](gfootball/doc/multi_agent.md).

## Render a match to video (no GPU, no display)

The engine draws with OpenGL. On a machine with no GPU and no display (for
example a remote server), use Mesa software rendering on a virtual display.
The helper scripts are in [demo/](demo/).

1. Render an episode. The virtual display must have the GLX extension. Start
   `Xvfb` manually, because the `xvfb-run` wrapper stops responding in
   containers.

   ```shell
   mkdir -p demo/out
   docker run --rm -e LIBGL_ALWAYS_SOFTWARE=1 --user "$(id -u):$(id -g)" \
     -v "$PWD/demo:/demo" -v "$PWD/demo/out:/out" gfootball \
     bash -c 'Xvfb :1 -screen 0 1280x1024x24 +extension GLX +render -noreset >/tmp/x.log 2>&1 & \
              export DISPLAY=:1; sleep 2; python3 /demo/render_video.py'
   # -> demo/out/video/episode_done_*.avi (approximately 800x450, 10 fps) and a .dump trace
   ```

2. Convert the output to `.mp4`.

   ```shell
   docker run --rm --user "$(id -u):$(id -g)" \
     -v "$PWD/demo:/demo" -v "$PWD/demo/out:/out" gfootball \
     python3 /demo/transcode.py
   # -> demo/out/**/*.mp4
   ```

`--user "$(id -u):$(id -g)"` makes the container run with your user ID, so
that it can write to the mounted directory and the output files belong to
you. Without it, the container runs as the user `gfootball` with the ID 1000.
Make the output directory before the run (`mkdir -p`): Docker makes a missing
directory as root, and then the container cannot write to it.

Other scripts that use the same `docker run` command:

| Script | Result |
|---|---|
| [demo/smoke_test.py](demo/smoke_test.py) | Runs 3 episodes with random actions. No rendering. |
| [demo/render_video.py](demo/render_video.py) | Video of one episode with random actions. |
| [demo/bots_video.py](demo/bots_video.py) | Video of the built-in AI playing. |
| [demo/dump_repr.py](demo/dump_repr.py) | The 115-float observation as a text file, and the 4 minimap (SMM) planes as PNG files. No rendering. |

Troubleshooting:

- **The render stops at 0% CPU.** The display has no GLX extension, or
  `xvfb-run` was used. Start `Xvfb` as shown in step 1 and set
  `LIBGL_ALWAYS_SOFTWARE=1`.
- **"Permission denied" when the container writes a file.** The mounted
  directory does not belong to the user of the container. Add
  `--user "$(id -u):$(id -g)"`. If Docker made the directory (as root), remove
  it and make it again with `mkdir -p`.

To show the game window on a Linux desktop from Docker, see
[docker.md](gfootball/doc/docker.md).

## Train an agent (PyTorch)

[gfootball/examples/run_ppo.py](gfootball/examples/run_ppo.py) trains a PPO
agent with Stable-Baselines3 on the minimap (SMM) observation.

With Docker, build the image that has PyTorch and Stable-Baselines3:

```shell
docker build . -t gfootball-examples --target examples

mkdir -p demo/out/ppo
docker run --rm --user "$(id -u):$(id -g)" \
  -v "$PWD/demo/out/ppo:/logs" gfootball-examples \
  python3 -m gfootball.examples.run_ppo \
    --level=academy_empty_goal_close --num_timesteps=50000 --logdir=/logs
```

In a test run with these settings on a 28-core CPU with no GPU, the mean
episode reward rose from approximately 0.3 to more than 0.9 in 40,000 steps.
The training speed was approximately 350 to 400 steps per second.

Without Docker, install the `examples` extra and run the same
`python3 -m gfootball.examples.run_ppo ...` command.

The log directory gets:

- `progress.csv`: training statistics for each epoch,
- `N.monitor.csv`: reward and length of each episode of environment `N`,
- `checkpoints/ppo_*_steps.zip`: one checkpoint for each `--save_interval`
  epochs. With the default settings that is one checkpoint for each 102,400
  steps, so the 50,000-step run above writes none.
- `final_model.zip`: the model at the end of training.

Use a different `--logdir` for each run. A run overwrites the files of an
earlier run in the same directory.

Important flags (`--helpfull` shows all of them):

| Flag | Default | Meaning |
|---|---|---|
| `--level` | `academy_empty_goal_close` | Scenario. |
| `--policy` | `cnn` | `cnn` (Nature CNN), `impala_cnn`, or `gfootball_impala_cnn` (the network from the paper). |
| `--state` | `extracted_stacked` | `extracted_stacked` stacks the last 4 frames. `extracted` uses 1 frame. |
| `--reward_experiment` | `scoring` | `scoring` or `scoring,checkpoints`. |
| `--num_envs` | `8` | Number of parallel environments. |
| `--num_timesteps` | `2000000` | Total number of environment steps. |
| `--nsteps` | `128` | Environment steps for each epoch, in each environment. |
| `--save_interval` | `100` | Number of epochs between checkpoints. `0` writes no checkpoints. |
| `--logdir` | new directory in the system temp directory | Directory for logs, checkpoints and the final model. |
| `--load_path` | none | Checkpoint to continue from. |
| `--device` | `auto` | PyTorch device. |

`gfootball/examples/repro_scoring_easy.sh` and
`gfootball/examples/repro_checkpoint_easy.sh` have the PPO hyperparameters
from the paper. The results of the paper were not reproduced with this
PyTorch port.

Differences from the upstream TensorFlow example (`run_ppo2.py`): the `lstm`
and `mlp` policies are not available, and the value update is not clipped.

### Training check (1,000,000 steps)

Two runs show what the example does with its default settings (8
environments, `scoring` reward, `cnn` policy, seed 0) in 1,000,000 steps:

```shell
python3 -m gfootball.examples.run_ppo \
  --level=academy_empty_goal --num_timesteps=1000000 --logdir=/logs
```

| Scenario | First log row | 100,000 steps | 500,000 steps | Last 20 log rows (mean) | Maximum |
|---|---|---|---|---|---|
| `academy_empty_goal` | 0.14 | 0.71 | 0.86 | 0.86 | 0.97 |
| `academy_run_to_score_with_keeper` | -0.20 | 0.00 | -0.02 | -0.06 | 0.00 |

The values are the mean episode reward (`rollout/ep_rew_mean` in
`progress.csv`: the mean of the last 100 episodes), from the log row nearest
to the given number of steps. In these scenarios an episode stops after a
goal, thus the maximum is 1.

- The agent learns `academy_empty_goal`.
- The agent does not learn `academy_run_to_score_with_keeper` in 1,000,000
  steps with these settings.
- This is one run for each scenario, with one seed. It is not a reproduction
  of the paper. The paper used 16 environments, 512 steps for each epoch,
  other hyperparameters and 5 seeds, and it gives the Football Academy
  results only as bar charts. Its text says that PPO solves the empty goal
  scenarios in 1,000,000 steps and that the other scenarios need 5,000,000
  to 50,000,000 steps.
- The runs took 68 and 70 minutes on a 28-core CPU with no GPU. Other
  work ran on the machine at the same time, thus this is not a speed
  measurement.

### Use a trained agent

The `sb3_ppo` player loads a checkpoint from `run_ppo.py`. It needs the
`examples` extra. In the commands below, `$CHECKPOINT` is the path of a
checkpoint, for example `CHECKPOINT=demo/out/ppo/final_model.zip`.

- Watch the agent play. This opens a game window. On a machine with no
  display, add `--render=False --real_time=False`; the scores then show in the
  log.

  ```shell
  python3 -m gfootball.play_game --level=academy_empty_goal_close \
    --players "sb3_ppo:left_players=1,checkpoint=$CHECKPOINT"
  ```

- Play against the agent with the keyboard (this also needs the `play`
  extra):

  ```shell
  python3 -m gfootball.play_game \
    --players "keyboard:left_players=1;sb3_ppo:right_players=1,checkpoint=$CHECKPOINT"
  ```

  The game must use the action set the agent was trained with (`default`),
  so do not use `--action_set=full` here. The `default` action set has no
  actions for the Q key and for the "without the ball" column of the S, D and
  W keys in the table of [Play the game](#play-the-game), so these do nothing.

- Train against the agent. Give the player to `create_environment`:

  ```python
  env = football_env.create_environment(
      env_name='11_vs_11_easy_stochastic',
      extra_players=['sb3_ppo:right_players=1,checkpoint=/path/to/final_model.zip'])
  ```

## Train more than one agent (Ray RLlib)

[gfootball/examples/run_multiagent_rllib.py](gfootball/examples/run_multiagent_rllib.py)
trains PPO policies for more than one player of the same team with
[Ray RLlib](https://docs.ray.io/en/latest/rllib/index.html). Each controlled
player is one RLlib agent. Agent `N` uses the policy `N` modulo
`--num-policies`. The scenario is `test_example_multiagent` and the
observation is the minimap (SMM) at 42 x 42.

The example needs Ray RLlib and PyTorch. Ray RLlib is not a dependency of
this package and is not in `uv.lock`. PyTorch is only in the `examples`
extra. The example was tested with Ray 2.61.0. With Docker, make an image
that adds the two packages to the `gfootball` image:

```shell
docker build -t gfootball-rllib - <<'EOF'
FROM gfootball
USER root
RUN uv pip install --system --break-system-packages --no-cache \
      torch --index-url https://download.pytorch.org/whl/cpu \
 && uv pip install --system --break-system-packages --no-cache \
      "ray[rllib]==2.61.0"
USER gfootball
EOF

# Quick check: 2 iterations.
docker run --rm gfootball-rllib \
  python3 -m gfootball.examples.run_multiagent_rllib \
    --num-iters=2 --num-env-runners=1 --train-batch-size=400
# -> iteration 1: 400 environment steps, mean episode return ...
#    Saved a checkpoint to /tmp/gfootball_rllib/iteration_000002
```

The checkpoint of this command is lost when the container stops. To keep the
checkpoints, mount a directory and run the container with your user ID:

```shell
mkdir -p demo/out/rllib
docker run --rm --user "$(id -u):$(id -g)" \
  -v "$PWD/demo/out/rllib:/checkpoints" gfootball-rllib \
  python3 -m gfootball.examples.run_multiagent_rllib \
    --num-iters=2 --num-env-runners=1 --train-batch-size=400 \
    --checkpoint-dir=/checkpoints
```

Without Docker, install the two packages into the environment that has
gfootball (`uv pip install torch "ray[rllib]==2.61.0"`, Python 3.11 or later)
and run the same `python3 -m gfootball.examples.run_multiagent_rllib ...`
command.

| Flag | Default | Meaning |
|---|---|---|
| `--num-agents` | `3` | Number of players of the left team that the agents control. |
| `--num-policies` | `3` | Number of policies. |
| `--num-iters` | `100000` | Number of training iterations. |
| `--num-env-runners` | `10` | Number of processes that collect samples. `0`: the main process collects them. |
| `--num-gpus` | `0` | Number of GPUs for the learner. |
| `--train-batch-size` | `2000` | Environment steps for each iteration. |
| `--checkpoint-freq` | `50` | Number of iterations between checkpoints. `0`: only at the end. |
| `--checkpoint-dir` | `gfootball_rllib` in the system temp directory | Directory for the checkpoints. Each checkpoint gets a subdirectory `iteration_N`. |

Notes:

- Ray RLlib 2.61 needs `gymnasium==1.2.2`, so the install of Ray replaces
  the Gymnasium version of the environment (the one that `uv.lock` records)
  with 1.2.2. The environment tests pass with Gymnasium 1.2.2.
- No automatic check runs this example. Its tests
  (`gfootball/examples/run_multiagent_rllib_test.py`) are skipped when Ray is
  not installed. To run them:
  `docker run --rm gfootball-rllib python3 -m pytest gfootball/examples`.
- Ray 2.61 has no wheel for Python 3.10.
- Only short runs were made (see the quick check above). No training result
  is available for this example.

## Play the game

`play_game` opens a game window, so it needs a display. The keyboard and
gamepad players need pygame: install the package with the `play` extra
(`uv pip install ".[play]"`). The Docker images include it.

```shell
python3 -m gfootball.play_game --action_set=full
```

By default the keyboard controls the left team in the `11_vs_11_stochastic`
scenario. The `--players` flag sets who controls the players. The player types
are the modules in `gfootball/env/players/`: `keyboard`, `gamepad`, `bot`,
`lazy`, `replay` and `sb3_ppo`. `python3 -m gfootball.play_game --helpfull`
shows all flags. Press Ctrl+C in the terminal to stop the game.

The environment gets one action for each 100 ms, so the controls can feel slow.

| Key | With the ball | Without the ball |
|---|---|---|
| Arrow keys | Run | Run |
| `S` | Short pass | Pressure |
| `A` | High pass | Sliding tackle |
| `D` | Shot | Team pressure |
| `W` | Long pass | Goalkeeper pressure |
| `Q` | | Switch the active player |
| `C` | Dribble | |
| `E` | Sprint | Sprint |

## Tests

The tests use [pytest](https://docs.pytest.org/). `-n auto` runs them in
parallel processes (pytest-xdist). If the container has a CPU limit
(`docker run --cpus=N`), `-n auto` uses that number of processes. All Docker
images contain the test tools.

```shell
# Environment tests. The tests of the training example are skipped, because
# this image has no PyTorch.
docker run --rm gfootball python3 -m pytest -n auto

# Environment tests and the tests of the training example and the sb3_ppo
# player.
docker run --rm gfootball-examples python3 -m pytest -n auto

# One file, one test, and the reasons of the skipped tests.
docker run --rm gfootball python3 -m pytest gfootball/env/wrappers_test.py
docker run --rm gfootball python3 -m pytest -k test_setstate
docker run --rm gfootball python3 -m pytest -n auto -rs

# All environment tests, with the tests that render, on a virtual display.
docker run --rm -e LIBGL_ALWAYS_SOFTWARE=1 gfootball bash -c '
  Xvfb :1 -screen 0 1280x1024x24 +extension GLX +render -noreset &
  export DISPLAY=:1
  for i in $(seq 100); do [ -e /tmp/.X11-unix/X1 ] && break; sleep 0.1; done
  python3 -m pytest -n auto'
```

pytest skips the tests that it cannot run, and shows them as skipped:

- The tests that render need a display. A container has none by default. The
  last command above starts a virtual display in the container.
- `test___render` compares a hash of the rendered pixels with recorded
  values. Values are recorded only for Windows and macOS, so it is skipped on
  Linux. On Linux, `test___render_agrees_with_reference` compares the frame
  with a recorded image
  ([render_reference.png](gfootball/env/testdata/render_reference.png)) with
  a tolerance. It passes with Mesa software rendering and with a GPU.

Each test file is also a script: `python3 gfootball/env/wrappers_test.py`.

### Development

- **Fast builds.** The `Dockerfile` has one stage for each input: system
  packages, the compiled engine, the Python dependencies, the Python source.
  Docker builds a stage again only when its input changes. A change of a
  Python file does not compile the engine again. All images use the same
  compiled engine. A change of the engine source compiles only the files that
  the change affects, because the compiler cache (ccache) stays on the machine
  between builds. `docker builder prune` deletes this cache. Continuous
  integration does not have it: there, a change of the engine source compiles
  all files.
- **Tests without a new image.** After a change of Python files only, mount
  the source into an image that exists:

  ```shell
  docker run --rm -v "$PWD:/gfootball" gfootball python3 -m pytest -n auto
  ```

  Add `--fast` for a quick check: the two long tests then run 10 steps, not
  3000. Continuous integration runs the full tests.
  pytest puts the repository root first in the import path, so the tests use
  the mounted source. For other commands, add `-e PYTHONPATH=/gfootball`.
  The engine comes from the image. Build the image again after a change of
  the engine or of the dependencies.
- **Speed.** [demo/benchmark.py](demo/benchmark.py) measures the environment
  steps per second, the time of the Python part of a step and the time of a
  reset. The steps per second of version 3.0.0 on one CPU core (Intel
  i7-13850HX, Docker, random actions), before and after the speed work:

  | Scenario, observation | Before | After |
  |---|---|---|
  | `11_vs_11_stochastic`, `raw` | 272 | 1297 |
  | `11_vs_11_stochastic`, `extracted`, stacked | 263 | 1247 |
  | `11_vs_11_stochastic`, `raw`, 22 controlled players | 187 | 913 |
  | `academy_empty_goal_close`, `extracted`, stacked | 906 | 4168 |

  Without rendering, the observations and rewards did not change. With
  rendering, they can change after some set pieces, because the speed work
  corrected an old player position there. If you change the engine for
  more speed, compare them with those of the version before the change: the
  order of floating-point operations can change the course of a match.
- **Debug symbols.** The engine is compiled without debug symbols. To compile
  it with them, use `docker build --build-arg GFOOTBALL_DEBUG_SYMBOLS=ON .`
  for an image, or
  `uv pip install -C cmake.define.GFOOTBALL_DEBUG_SYMBOLS=ON .` for an
  install from source.
- **Dependency versions.** The Docker images install the versions that
  `uv.lock` pins, also for the build tools (scikit-build-core, pybind11:
  the dependency group `build`). There is one exception. PyTorch comes from
  the index that `TORCH_INDEX_URL` in the `Dockerfile` sets, at the version
  in `uv.lock`; the packages that only PyTorch needs are not pinned. An
  install from source outside Docker (`uv pip install .`) uses the newest
  build tools that `[build-system]` of `pyproject.toml` permits.
  After a change of the dependencies in `pyproject.toml`, run `uv lock`.
  To move all dependencies to their newest versions, run `uv lock --upgrade`.
- **Lint.** `uv run --only-group dev ruff check .` runs
  [ruff](https://docs.astral.sh/ruff/) with the rules in `pyproject.toml`.
  This command does not build the engine.
- **Type check.** [ty](https://docs.astral.sh/ty/) is the type checker of
  the project. The public API has type hints (`create_environment`,
  `FootballEnv`, the wrappers, `PlayerBase`, the scenario builder), and the
  engine module has a type stub (`_gameplayfootball.pyi`). Run:

  ```shell
  uv sync --inexact --no-install-project --group dev --group test
  uv run --no-sync ty check
  ```

  The first command installs the dependencies and does not build the engine.
  `--inexact` keeps the packages that are in `.venv` already (an installed
  gfootball, the optional dependencies); without it, `uv sync` removes them.
  The configuration is in `[tool.ty]` of `pyproject.toml`. ty does not check
  the scenario files with a name that starts with a digit
  (`11_vs_11_stochastic.py` and others). It does not need the optional
  dependencies (PyTorch, Stable-Baselines3, Ray, pygame): without them, it
  gives their names the type `Unknown`.
- **Checks before a commit.** `uv tool install pre-commit`, then
  `pre-commit install`, installs a git hook that runs the lint, the type
  check and the lock file check before each commit
  ([.pre-commit-config.yaml](.pre-commit-config.yaml)).
  `pre-commit run --all-files` runs them on all files.
- **Continuous integration.** `.github/workflows/linux-tests.yml` runs the
  lint, the type check, a lock file check, an install from source
  (`uv pip install .`) with the short tests on Python 3.10 to 3.14, the
  environment tests (without and with a virtual
  display) and the tests of the training example (each in its image)
  on each push to `master` and on each pull request. It does not run
  for changes that touch only `gfootball/doc/`, `CONTRIBUTING.md` or
  `.gitignore`.
  `.github/dependabot.yml` makes Dependabot open pull requests for new
  versions of the dependencies each month.

## Documentation

- [Environment API](gfootball/doc/api.md)
- [Observations and actions](gfootball/doc/observation.md)
- [Scenarios](gfootball/doc/scenarios.md)
- [Multi-agent support](gfootball/doc/multi_agent.md)
- [Running in Docker with a display](gfootball/doc/docker.md)
- [Saving replays, logs and traces](gfootball/doc/saving_replays.md)
- [Imitation learning](gfootball/doc/imitation.md)
- [Compiling the engine](gfootball/doc/compile_engine.md)

Repository layout:

| Path | Content |
|---|---|
| `gfootball/env/` | The Python environment, wrappers, observations and player types. |
| `gfootball/scenarios/` | Scenario definitions. |
| `gfootball/examples/` | Training examples. |
| `third_party/gfootball_engine/` | The C++ game engine. |
| `demo/` | Scripts for headless runs and rendering. |

## Known limitations

- **Pre-trained checkpoints.** The download links of the upstream PPO
  checkpoints return HTTP 403. They were TensorFlow 1.15 checkpoints, and this
  fork has no code to load them.
- **Evaluation server.** The Google evaluation server is not available now
  (its address file returns HTTP 404). This fork removed the client code
  (`gfootball/eval_server/`, `create_remote_environment`).
- **Paper results.** The PPO results of the paper were not reproduced with the
  PyTorch training example.
- **macOS and Windows.** Not tested for this fork.

## Citation, credits and license

If you use the environment in your research, cite the paper:

```bibtex
@article{kurach2019google,
  title   = {Google Research Football: A Novel Reinforcement Learning Environment},
  author  = {Kurach, Karol and Raichuk, Anton and Sta{\'n}czyk, Piotr and Zaj{\k{a}}c, Micha{\l} and Bachem, Olivier and Espeholt, Lasse and Riquelme, Carlos and Vincent, Damien and Michalski, Marcin and Bousquet, Olivier and Gelly, Sylvain},
  journal = {arXiv preprint arXiv:1907.11180},
  year    = {2019}
}
```

Google Research Football was made by the Google Brain team. The game engine is
based on Gameplay Football by Bastiaan Konings Schuiling.

The Python code is released under the [Apache License 2.0](LICENSE). The
game engine in `third_party/gfootball_engine` is released under the
[Unlicense](third_party/gfootball_engine/LICENSE). The font in
`third_party/fonts` is released under the
[SIL Open Font License 1.1](third_party/fonts/LICENSE).
