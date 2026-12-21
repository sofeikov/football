"""Level 1: dump the headless observation representations.

Writes:
  /out/simple115v2.txt   - the 115-float state vector (human readable)
  /out/smm_{i}_{name}.png - each of the 4 SMM (super-mini-map) planes, upscaled
  /out/smm_composite.png  - planes overlaid in colour (left=green, right=red, ball=white)

No GUI/X needed - these are pure numpy tensors the env produces.
To use another directory than /out, give it as the first argument.
"""
import os
import numpy as np
import cv2
from gfootball.env import create_environment
from output_dir import output_dir

OUT = output_dir()

# --- simple115v2 vector ---------------------------------------------------
env = create_environment('11_vs_11_easy_stochastic', representation='simple115v2')
vec = np.asarray(env.reset()[0]).reshape(-1)
print('simple115v2 shape:', vec.shape)
with open(os.path.join(OUT, 'simple115v2.txt'), 'w') as f:
    f.write(f'shape: {vec.shape}\n\n')
    for i, x in enumerate(vec.tolist()):
        f.write(f'{i:3d}: {x: .4f}\n')
env.close()

# --- SMM 'extracted' 4-plane minimap -------------------------------------
env = create_environment('11_vs_11_easy_stochastic', representation='extracted')
obs, _ = env.reset()
for _ in range(50):                       # step so players spread out
    obs, _, terminated, truncated, _ = env.step(env.action_space.sample())
    if terminated or truncated:
        obs, _ = env.reset()
smm = np.asarray(obs)
print('SMM (extracted) shape:', smm.shape)  # (72, 96, 4) uint8

names = ['left_team', 'right_team', 'ball', 'active_player']
scale = 6
for i, name in enumerate(names):
    plane = cv2.resize(smm[..., i], None, fx=scale, fy=scale,
                       interpolation=cv2.INTER_NEAREST)
    cv2.imwrite(os.path.join(OUT, f'smm_{i}_{name}.png'), plane)

h, w, _ = smm.shape
comp = np.zeros((h, w, 3), np.uint8)        # BGR
comp[..., 1] = smm[..., 0]                  # left team -> green
comp[..., 2] = smm[..., 1]                  # right team -> red
ball = smm[..., 2:3]
comp = np.maximum(comp, np.repeat(ball, 3, axis=2))  # ball -> white
comp = cv2.resize(comp, None, fx=scale, fy=scale, interpolation=cv2.INTER_NEAREST)
cv2.imwrite(os.path.join(OUT, 'smm_composite.png'), comp)
env.close()

print('WROTE representation artifacts to', OUT, '->', sorted(os.listdir(OUT)))
