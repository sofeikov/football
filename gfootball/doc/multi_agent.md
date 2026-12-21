# Multiagent support #

Using play_game script (see 'Playing game yourself' section for details)
it is possible to set up a game played between multiple agents.
`players` command line parameter is a comma-separated lists of players for both teams.
For example, to play yourself using a gamepad with two lazy bots on your team
against three bots you can run
`python3 -m gfootball.play_game --players=gamepad:left_players=1;lazy:left_players=2;bot:right_players=1;bot:right_players=1;bot:right_players=1`.

Notice the use of `left_players=2` for the lazy player, bot player does not support it.
The `gamepad` and `keyboard` players need pygame, which is in the `play` extra
(`uv pip install ".[play]"`).

You can implement your own player controlling multiple players by adding its implementation
to the env/players directory (no other changes are needed).
Have a look at existing players code for an example implementation.

To train a policy controlling multiple players, one has to do the following:
- pass `number_of_players_agent_controls` to the 'create_environment' defining how many players you want to control
- instead of calling '.step' function with a single action, call it with an array of actions, one action per player

It is up to the caller to unpack/postprocess it in a desirable way.

## Training example with Ray RLlib

[examples/run_multiagent_rllib.py](../examples/run_multiagent_rllib.py) trains
PPO policies for more than one player with Ray RLlib. It needs PyTorch and
Ray RLlib. Ray RLlib is not a dependency of this package, and PyTorch is only
in the `examples` extra. Install the two packages with
`uv pip install torch "ray[rllib]==2.61.0"` (Python 3.11 or later). For a
Docker image with them, see [docker.md](docker.md).

```
python3 -m gfootball.examples.run_multiagent_rllib --num-agents=3 --num-policies=3
```

The example has a wrapper class, `RllibGFootball`, that makes the environment
an RLlib `MultiAgentEnv`:
- each controlled player is one agent (`agent_0`, `agent_1`, ...),
- `reset` and `step` use dictionaries with one entry for each agent,
- the observation is changed from `uint8` (0 and 255) to `float32` (0.0 to 1.0),
- all agents stop at the same time (the `__all__` entry).

`--help` shows all flags. The README has a table of them.


