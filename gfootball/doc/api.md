# Environment API #
Google Research Football environment follows the Gymnasium (formerly OpenAI Gym) API design:

* `observation, info = reset(seed=None)` - resets environment to the initial state.
  A call with a seed starts a reproducible sequence of episodes: the same seed
  gives the same episodes in each environment with the same config. Later
  calls without a seed continue that sequence. See "Seeding" below.
* `observation, reward, terminated, truncated, info = step(action)` - performs a single step.
* `observation = observation()` - returns current observations.
* `render()` - returns the current frame as an RGB array if the environment
  was created with `render_mode='rgb_array'`, and `None` with
  `render_mode='human'`. This is the Gymnasium render API:
  `create_environment(..., render_mode='rgb_array')` or
  `gymnasium.make(..., render_mode='rgb_array')`.
  `render(mode=human|rgb_array)` with an explicit mode also works for an
  environment from `create_environment`, and can be called at any time to
  enable rendering, also in an environment that was created without a render
  mode. The wrappers that `gymnasium.make` adds do not accept the `mode`
  argument; there, use `env.unwrapped.render(mode=...)`.
  `create_environment(..., render=True)` enables rendering but does not set a
  render mode (`env.render_mode` is `None`).
  The main difference from the Gymnasium API is that calling `render` enables
  continuous rendering of the episode (no need to call the method on each step).
  Calling `render` enables pixels to be available in the observation.
  Both render modes need a display, because the engine renders with OpenGL.
  Only one environment in a process can render.
  Note - rendering slows down `step` method significantly.
  Note - with the same seed and actions, a match can be different after a stop
  (goal, foul, corner...) if rendering was on at the last `reset`: the engine
  then simulates the time of the stop. Without rendering it skips most of it.
* `disable_render()` - disables rendering previously enabled with `render` call.
* `close()` - releases environment object.

On top of the standard API, we provide a number of additional methods:

* `state = get_state()` - provides a current environment's state containing
  all values affecting environment's behavior (random number generator state,
  current players' mental model, physics etc.). The state returned is an opaque
  object to be consumed by `set_state(state)` API method in order to restore
  environment's state from the past.
* `set_state(state)` - restores environment's state to previously snapshoted
  state using `get_state()`. This method can be used to check outcome of executing
  sequences of different actions starting at a fixed state.
  The state can come from a different process, but both environments must use
  the same version of the engine, the same scenario, the same number of
  controlled players and the same arguments of `create_environment` (the
  wrappers also save data in the state).
  `set_state` raises a `ValueError`, and the environment does not change, if
  the state is damaged, if a different version of the engine made it, or if
  the ball position, the number of players or the rules of the scenario are
  different. It does not find all differences: some scenarios differ only in
  the positions of the players (for example `academy_run_to_score` and
  `academy_run_to_score_with_keeper`), and `set_state` accepts such a state.
  The state does not contain the values that a `bot` or `sb3_ppo` player keeps
  between two steps (for example the last action). With such a player, the
  steps after `set_state` can be different from the original steps.
  Load only states from a source that you trust: a state contains data in the
  `pickle` format, which can run code.
* `write_dump(name)` - writes a dump of the current scenario to the disk. Dump
  contains a snapshot of observations for each step of the episode and can be used
  to analyze episode's trajectory offline.

## Seeding

`reset(seed=N)` seeds the random number generator of the environment
(`env.unwrapped.np_random`). From that call on, the game engine gets the seed
of each episode from this generator. The call also sets the episode number
back to its first value, because some scenarios use the episode number to
select the team that kicks off. Thus `reset(seed=N)` gives the same sequence
of episodes in a new environment and in a used environment.

The order in which the engine processes the two teams
(`reverse_team_processing`) is derived from the engine seed of the first
episode after `reset(seed=N)`, and stays until the next call with a seed. A
value in the config has priority. `get_state` puts the order into the state,
and `set_state` restores it until the next `reset`. Thus an environment with
the other order can load the state.

- If no call of `reset` had a seed, the engine seed of each episode comes from
  the `random` module of Python, as in the versions before 3.0.0.
- A `game_engine_random_seed` value in the config
  (`other_config_options={'game_engine_random_seed': N}`) has priority over
  the seed of `reset`. Each episode then uses that value.
- Scenarios with `deterministic = True` do not use a seed.

## Environment checker

The registered environments with the `SMM`, `simple115` and `simple115v2`
representations pass `gymnasium.utils.env_checker.check_env`. The `Pixels`
environments are not checked: they need rendering, and `check_env` makes more
than one environment, but only one environment in a process can render.

`gymnasium.make` adds the passive environment checker.
- If an agent controls more than one player, the reward is an array and the
  checker gives a warning.
- With `representation='raw'` the environment has no observation space, and
  the checker raises an exception.

To turn the checker off, use `gymnasium.make(..., disable_env_checker=True)`.

For example API usage have a look at [play_game.py](../play_game.py).
