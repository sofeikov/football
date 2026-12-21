"""Output directory of the demo scripts."""
import os
import sys


def output_dir(default='/out'):
    """Returns the directory for the output files and makes it.

    The directory is the first command-line argument. Without an argument it
    is `default`. If the directory is not writable, the script stops with a
    message.
    """
    path = sys.argv[1] if len(sys.argv) > 1 else default
    if path.startswith('-'):
        sys.exit(f'Usage: {sys.argv[0]} [OUTPUT_DIRECTORY]   '
                 f'(default: {default})')
    try:
        os.makedirs(path, exist_ok=True)
        writable = os.access(path, os.W_OK | os.X_OK)
    except OSError:
        writable = False
    if not writable:
        sys.exit(
            f'Cannot write to {path}.\n'
            'In Docker, mount a directory of the host there and run the '
            'container with your user ID:\n'
            '  docker run --user "$(id -u):$(id -g)" '
            '-v "$PWD/demo/out:/out" ...\n'
            'Or give a writable directory as the first argument of the script.')
    return path
