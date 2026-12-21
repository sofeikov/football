"""Level 2: render a real 3D episode to a video file (headless via Xvfb).

Run under a virtual display that has the GLX extension. Start Xvfb manually
(see "Render a match to video" in the README); xvfb-run stops responding in
containers.
The engine renders the pitch + players; GRF writes an .avi (and a trace dump)
into /out/video when an episode dump is triggered. To use another directory
than /out, give it as the first argument.
"""
import os
import numpy as np
from gfootball.env import create_environment
from output_dir import output_dir

LOGDIR = os.path.join(output_dir(), 'video')
os.makedirs(LOGDIR, exist_ok=True)

env = create_environment(
    env_name='academy_run_to_score_with_keeper',
    representation='extracted',
    render=True,                 # engine must render frames for video
    write_video=True,
    write_full_episode_dumps=True,
    dump_frequency=1,
    logdir=LOGDIR,
)

obs, _ = env.reset()
np.random.seed(0)
for _ in range(400):
    obs, reward, terminated, truncated, info = env.step(env.action_space.sample())
    if terminated or truncated:
        break
env.close()

print('Contents of', LOGDIR, ':')
for f in sorted(os.listdir(LOGDIR)):
    print('  ', f, os.path.getsize(os.path.join(LOGDIR, f)), 'bytes')
