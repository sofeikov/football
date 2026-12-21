"""Level 4: watch the engine's built-in AI play, rendered to video.

Trick: with the 'v2' action set there is a `builtin_ai` action. Issuing it every
frame delegates the controlled player back to the engine's own AI, so the whole
match is bot-vs-bot. Run under a virtual display that has the GLX extension;
start Xvfb manually (see "Render a match to video" in the README).
The video goes to /out/bots. To use another directory than /out, give it as
the first argument.
"""
import os
from gfootball.env import create_environment, football_action_set
from output_dir import output_dir

LOGDIR = os.path.join(output_dir(), 'bots')
os.makedirs(LOGDIR, exist_ok=True)

env = create_environment(
    env_name='academy_3_vs_1_with_keeper',
    representation='extracted',
    render=True,
    write_video=True,
    write_full_episode_dumps=True,
    dump_frequency=1,
    logdir=LOGDIR,
    other_config_options={'action_set': 'v2'},
)

acts = football_action_set.get_action_set({'action_set': 'v2'})
builtin = next(i for i, a in enumerate(acts) if str(a) == 'builtin_ai')
print('v2 action set size:', len(acts), '| builtin_ai index:', builtin)

obs, _ = env.reset()
for _ in range(400):
    obs, reward, terminated, truncated, info = env.step(builtin)
    if terminated or truncated:
        break
env.close()

print('Contents of', LOGDIR, ':')
for f in sorted(os.listdir(LOGDIR)):
    print('  ', f, os.path.getsize(os.path.join(LOGDIR, f)), 'bytes')
