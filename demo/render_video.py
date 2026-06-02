"""Level 2: render a real 3D episode to a video file (headless via xvfb).

Run under a virtual display:  xvfb-run -a python3 /demo/render_video.py
The engine renders the pitch + players; GRF writes an .avi (and a trace dump)
into /out/video when an episode dump is triggered.
"""
import os
import numpy as np
from gfootball.env import create_environment

LOGDIR = '/out/video'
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
