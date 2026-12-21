"""Transcode every .avi under /out to .mp4 (MPEG-4) using OpenCV's bundled FFmpeg.

To use another directory than /out, give it as the first argument.
"""
import cv2
import glob
import os

from output_dir import output_dir

avis = sorted(glob.glob(os.path.join(output_dir(), '**', '*.avi'),
                        recursive=True))
print('found', len(avis), 'avi files')
for avi in avis:
    mp4 = avi[:-4] + '.mp4'
    cap = cv2.VideoCapture(avi)
    fps = cap.get(cv2.CAP_PROP_FPS) or 10.0
    w, h = int(cap.get(3)), int(cap.get(4))
    out = cv2.VideoWriter(mp4, cv2.VideoWriter.fourcc(*'mp4v'), fps, (w, h))
    n = 0
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        out.write(fr)
        n += 1
    out.release()
    cap.release()
    print(f'  wrote {mp4}  ({n} frames, {os.path.getsize(mp4)} bytes)')
