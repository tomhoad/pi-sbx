"""Check host prerequisites before replacing the installed launcher."""
import json
import os
from pathlib import Path
import runpy
import shutil
import subprocess
import sys

try:
    app = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'pi-sbx'))
    refs = app['references'](app['SECRETS']['references'], os.environ)
    app['config'](app['AGENT'], refs)
    if refs and not shutil.which('op'):
        sys.exit('Install the 1Password CLI for configured secret references.')
    app['host_checks']()
    local = app['sbx']('settings', 'get', 'kit.allowLocalKits', '--json', capture=True)
    if json.loads(local)['value'] is not True:
        sys.exit('This installation needs local sbx kits. Check kit.allowLocalKits with your administrator.')
    app['check_policy'](None, 'registry.npmjs.org', 'deny')
except subprocess.CalledProcessError as error:
    sys.exit(f'{error.cmd[0]} {error.cmd[1]} failed. Check sbx login and the deny-all policy before installing.')
except (OSError, ValueError, KeyError, RuntimeError) as error:
    sys.exit(f'Host setup: {error}')
