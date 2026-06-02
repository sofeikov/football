# Google Research Football

This repository contains an RL environment based on open-source game Gameplay
Football. <br> It was created by the Google Brain team for research purposes.

Useful links:

* [Run in Colab](https://colab.research.google.com/github/google-research/football/blob/master/gfootball/colabs/gfootball_example_from_prebuild.ipynb) - start training in less that 2 minutes.
* [Google Research Football Paper](https://arxiv.org/abs/1907.11180)
* [GoogleAI blog post](https://ai.googleblog.com/2019/06/introducing-google-research-football.html)
* [Google Research Football on Cloud](https://towardsdatascience.com/reproducing-google-research-football-rl-results-ac75cf17190e)
* [GRF Kaggle competition](https://www.kaggle.com/c/google-football) - take part in the competition playing games against others, win prizes and become the GRF Champion!


We'd like to thank Bastiaan Konings Schuiling, who authored and open-sourced the original version of this game.


## Run & render in Docker (headless — no GPU, no display)

A self-contained tutorial for building the engine and **rendering a football
match to video** on a machine with no GPU and no display (e.g. a remote server),
without installing anything on the host. Everything runs in one Docker image.
Helper scripts live in [`demo/`](demo/); run all commands from the repo root.

> The repo `Dockerfile` has been fixed to build against modern tooling — see
> [Troubleshooting](#troubleshooting-headless-docker) for the three issues it works around.

**1. Build the engine image** (compiles the C++ engine; a few minutes):

```shell
docker build --build-arg DOCKER_BASE=ubuntu:20.04 . -t gfootball
docker run --rm gfootball python3 -c "import gfootball_engine as g; print('engine OK:', hasattr(g,'GameEnv'))"
```

**2. Smoke-test the Gym loop** (headless, no graphics):

```shell
docker run --rm -v "$PWD/demo:/demo" gfootball python3 /demo/smoke_test.py
# -> action_space Discrete(19), observation_space Box(115,), ... SMOKE OK
```

**3. Render a 3D match to video.** With no GPU we use Mesa software rendering on a
virtual display. Two non-obvious requirements: the virtual display needs the GLX
extension, and we start `Xvfb` manually (the `xvfb-run` wrapper hangs in containers):

```shell
mkdir -p demo/out
docker run --rm -e LIBGL_ALWAYS_SOFTWARE=1 \
  -v "$PWD/demo:/demo" -v "$PWD/demo/out:/out" gfootball \
  bash -c 'Xvfb :1 -screen 0 1280x1024x24 +extension GLX +render -noreset >/tmp/x.log 2>&1 & \
           export DISPLAY=:1; sleep 2; python3 /demo/render_video.py'
# -> demo/out/video/episode_done_*.avi  (≈800x450, 10 fps) + a .dump trace
```

Other ready-made scripts (same wrapper): `demo/bots_video.py` renders the
**built-in AI** playing; `demo/dump_repr.py` writes the raw observations
(the 115-float vector + the 4-plane SMM minimap as PNGs, no rendering needed).

**4. Get readable `.mp4` files.** Docker runs as root, so outputs are root-owned
and `.avi`. This transcodes everything to `.mp4` and hands ownership back to you:

```shell
docker run --rm -v "$PWD/demo:/demo" -v "$PWD/demo/out:/out" gfootball bash -c "
  python3 /demo/transcode.py
  chown -R $(id -u):$(id -g) /out
  chmod -R a+rX,u+w /out"
# -> demo/out/**/*.mp4 (plays in VLC / mpv / any Linux player)
```

### Troubleshooting (headless Docker)

These are real issues hit running this 2019-era project today; all are already
handled by the fixed `Dockerfile` and the commands above.

- **Build fails: `'extras_require' must be a dictionary whose values are strings…`** —
  legacy `gym` sdists only build with **setuptools<66** (newer setuptools rejects
  their version specifiers). `pyproject.toml` pins this via `[build-system].requires`
  and `[tool.uv].build-constraint-dependencies`, so uv keeps its build environments
  pinned automatically (this replaces the old `PIP_CONSTRAINT` workaround).
- **`ModuleNotFoundError: No module named 'six'`** — `six` is now a declared
  dependency in `pyproject.toml`, so uv installs it alongside the package.
- **Render hangs at ~0% CPU** — `xvfb-run` deadlocks in containers and the default
  display lacks GLX. Start `Xvfb` manually with `+extension GLX +render` and set
  `LIBGL_ALWAYS_SOFTWARE=1` (as in step 3).
- **"You are not allowed to open the file"** — root-owned outputs; fix with the
  `chown`/`chmod` step (step 4).


## Quick Start

### In colab

Open our example [Colab](https://colab.research.google.com/github/google-research/football/blob/master/gfootball/colabs/gfootball_example_from_prebuild.ipynb), that will allow you to start training your model in less than 2 minutes.

This method doesn't support game rendering on screen - if you want to see the game running, please use the method below.

### Using Docker

This is the recommended way for Linux-based systems to avoid incompatible package versions.
Instructions are available [here](gfootball/doc/docker.md).

### On your computer

This project is managed with [uv](https://docs.astral.sh/uv/) — there is no
`pip` or `requirements.txt`. Dependencies and the build toolchain are declared
in `pyproject.toml`, and uv handles everything else.

#### 1. Install required packages
#### Linux
```shell
sudo apt-get install git cmake build-essential libgl1-mesa-dev libsdl2-dev \
libsdl2-image-dev libsdl2-ttf-dev libsdl2-gfx-dev libboost-all-dev \
libdirectfb-dev libst-dev mesa-utils xvfb x11vnc python3

# Install uv:
curl -LsSf https://astral.sh/uv/install.sh | sh
```

#### macOS
First install [brew](https://brew.sh/). It should automatically install Command Line Tools.
Next install required packages (uv is available from brew):

```shell
brew install git python3 cmake sdl2 sdl2_image sdl2_ttf sdl2_gfx boost boost-python3 uv
```


#### Windows
Install [Git](https://git-scm.com/download/win) and [Python 3](https://www.python.org/downloads/).
Install uv in the Command Line (here and for the **next steps** type `python` instead of `python3`):
```commandline
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```


#### 2. Install GFootball

Create and activate a virtual environment with uv:
```shell
uv venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
```

#### Option a. From PyPi package (recommended)
```shell
uv pip install gfootball
```

#### Option b. Installing from sources using GitHub repository 
(On Windows you have to install additional tools and set an environment variable, see 
[Compiling Engine](gfootball/doc/compile_engine.md#windows) for detailed instructions.)

```shell
git clone https://github.com/google-research/football.git
cd football
```

Next, build the game engine and install dependencies:

```shell
uv pip install .
```
This command can run for a couple of minutes, as it compiles the C++ environment in the background.
If you face any problems, first check [Compiling Engine](gfootball/doc/compile_engine.md) documentation and search GitHub issues.


#### 3. Time to play!
```shell
python3 -m gfootball.play_game --action_set=full
```
Make sure to check out the [keyboard mappings](#keyboard-mappings).
To quit the game press Ctrl+C in the terminal.

# Contents #

* [Running training](#training-agents-to-play-GRF)
* [Playing the game](#playing-the-game)
    * [Keyboard mappings](#keyboard-mappings)
    * [Play vs built-in AI](#play-vs-built-in-AI)
    * [Play vs pre-trained agent](#play-vs-pre-trained-agent)
    * [Trained checkpoints](#trained-checkpoints)
* [Environment API](gfootball/doc/api.md)
* [Observations & Actions](gfootball/doc/observation.md)
* [Scenarios](gfootball/doc/scenarios.md)
* [Multi-agent support](gfootball/doc/multi_agent.md)
* [Running in docker](gfootball/doc/docker.md)
* [Saving replays, logs, traces](gfootball/doc/saving_replays.md)
* [Imitation Learning](gfootball/doc/imitation.md)

## Training agents to play GRF

### Run training
In order to run TF training, you need to install additional dependencies into
your active environment with uv:

- TensorFlow: `uv pip install tensorflow==1.15.*` or
  `uv pip install tensorflow-gpu==1.15.*`, depending on whether you want CPU or
  GPU version;
- Sonnet and psutil: `uv pip install dm-sonnet==1.* psutil`;
- OpenAI Baselines:
  `uv pip install "git+https://github.com/openai/baselines.git@master"`.

Then:

- To run example PPO experiment on `academy_empty_goal` scenario, run
  `python3 -m gfootball.examples.run_ppo2 --level=academy_empty_goal_close`
- To run on `academy_pass_and_shoot_with_keeper` scenario, run
  `python3 -m gfootball.examples.run_ppo2 --level=academy_pass_and_shoot_with_keeper`

In order to train with nice replays being saved, run
`python3 -m gfootball.examples.run_ppo2 --dump_full_episodes=True --render=True`

In order to reproduce PPO results from the paper, please refer to:

- gfootball/examples/repro_checkpoint_easy.sh
- gfootball/examples/repro_scoring_easy.sh

## Playing the game

Please note that playing the game is implemented through an environment, so human-controlled players use the same interface as the agents.
One important implication is that there is a single action per 100 ms reported to the environment, which might cause a lag effect when playing.


### Keyboard mappings
The game defines following keyboard mapping (for the `keyboard` player type):

* `ARROW UP` - run to the top.
* `ARROW DOWN` - run to the bottom.
* `ARROW LEFT` - run to the left.
* `ARROW RIGHT` - run to the right.
* `S` - short pass in the attack mode, pressure in the defense mode.
* `A` - high pass in the attack mode, sliding in the defense mode.
* `D` - shot in the attack mode, team pressure in the defense mode.
* `W` - long pass in the attack mode, goalkeeper pressure in the defense mode.
* `Q` - switch the active player in the defense mode.
* `C` - dribble in the attack mode.
* `E` - sprint.

### Play vs built-in AI
Run `python3 -m gfootball.play_game --action_set=full`. By default, it starts
the base scenario and the left player is controlled by the keyboard. Different
types of players are supported (gamepad, external bots, agents...). For possible
options run `python3 -m gfootball.play_game -helpfull`.

### Play vs pre-trained agent

In particular, one can play against agent trained with `run_ppo2` script with
the following command (notice no action_set flag, as PPO agent uses default
action set):
`python3 -m gfootball.play_game --players "keyboard:left_players=1;ppo2_cnn:right_players=1,checkpoint=$YOUR_PATH"`

### Trained checkpoints
We provide trained PPO checkpoints for the following scenarios:

  - [11_vs_11_easy_stochastic](https://storage.googleapis.com/gfootball-public-bucket/trained_model_11_vs_11_easy_stochastic),
  - [academy_run_to_score_with_keeper](https://storage.googleapis.com/gfootball-public-bucket/trained_model_academy_run_to_score_with_keeper_v2).

In order to see the checkpoints playing, run
`python3 -m gfootball.play_game --players "ppo2_cnn:left_players=1,policy=gfootball_impala_cnn,checkpoint=$CHECKPOINT" --level=$LEVEL`,
where `$CHECKPOINT` is the path to downloaded checkpoint. Please note that the checkpoints were trained with Tensorflow 1.15 version. Using 
different Tensorflow version may result in errors. The easiest way to run these checkpoints is through provided `Dockerfile_examples` image.
See [running in docker](gfootball/doc/docker.md) for details (just override the default Docker definition with `-f Dockerfile_examples` parameter).

In order to train against a checkpoint, you can pass 'extra_players' argument to create_environment function.
For example extra_players='ppo2_cnn:right_players=1,policy=gfootball_impala_cnn,checkpoint=$CHECKPOINT'.
