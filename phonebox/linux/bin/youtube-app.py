#!/usr/bin/python3
import json
import os
from pathlib import Path

LOCAL = Path.home() / '.config/workstation-setup/phonebox/local.json'


def command():
    settings = json.loads(LOCAL.read_text())
    directory = Path(settings['youtube_data_dir']).expanduser()
    if not directory.is_absolute():
        raise ValueError('youtube_data_dir must be an absolute path')
    directory.mkdir(parents=True, mode=0o700, exist_ok=True)
    return ['/usr/bin/google-chrome', '--user-data-dir=' + str(directory.resolve()),
            '--profile-directory=Default', '--no-first-run', '--no-default-browser-check',
            '--app=https://www.youtube.com/']


if __name__ == '__main__':
    try:
        arguments = command()
        os.execv(arguments[0], arguments)
    except (OSError, KeyError, ValueError) as error:
        raise SystemExit(str(error))
