#!/usr/bin/env python3
"""Configure OpenCode V2 for home (llm-hub router) + on-the-road (local llama-swap)."""
import copy
import datetime
import json
import os
from pathlib import Path
import re
import shutil


def read_config(path):
    """Read JSONC without changing comment-like content inside strings."""
    text = path.read_text()
    strings = r'"(?:[^"\\]|\\.)*"'
    text = re.sub(
        rf'({strings})|//[^\n]*|/\*.*?\*/',
        lambda match: match.group(1) or '',
        text,
        flags=re.DOTALL,
    )
    text = re.sub(
        rf'({strings})|,\s*(?=[}}\]])',
        lambda match: match.group(1) or '',
        text,
    )
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError(f'{path}: expected a config object')
    return data


def _load_router_key(repo_root):
    env_path = repo_root / 'config/router/router.env'
    if not env_path.exists():
        return None
    for line in env_path.read_text().splitlines():
        line = line.strip()
        if line.startswith('LITELLM_MASTER_KEY='):
            value = line.split('=', 1)[1].strip().strip('"').strip("'")
            if value and value != 'sk-change-me':
                return value
    return None


def _find_existing_llmhub_key(paths):
    placeholder = '<set LITELLM_MASTER_KEY from config/router/router.env>'
    for path in paths:
        if not path.exists():
            continue
        try:
            data = read_config(path)
        except Exception:
            continue
        key = (((data.get('providers') or {}).get('llm-hub') or {}).get('settings') or {}).get('apiKey')
        if key and key != placeholder:
            return key
    return None


def setup(home, config_dir):
    repo_root = Path(__file__).resolve().parent.parent
    template = json.loads((repo_root / 'config/opencode/m4pro-local.json').read_text())

    global_paths = [config_dir / name for name in ('opencode.json', 'opencode.jsonc')]
    global_paths = [path for path in global_paths if path.exists()] or [config_dir / 'opencode.json']
    inherited_paths = [
        home / '.opencode' / name for name in ('opencode.json', 'opencode.jsonc')
        if (home / '.opencode' / name).exists()
    ]

    router_key = _load_router_key(repo_root) or _find_existing_llmhub_key(global_paths + inherited_paths)
    if router_key:
        template['providers']['llm-hub']['settings']['apiKey'] = router_key
    else:
        template['providers']['llm-hub']['settings']['apiKey'] = '<set LITELLM_MASTER_KEY from config/router/router.env>'
        print('Warning: LITELLM_MASTER_KEY not found; llm-hub provider left with placeholder key.')

    updates = []
    # Parse and validate every affected file before writing any of them.
    for path in global_paths + inherited_paths:
        data = read_config(path) if path.exists() else {}
        updated = copy.deepcopy(data)
        updated.setdefault('$schema', template['$schema'])
        updated['model'] = template['model']
        providers = updated.setdefault('providers', {})
        # Repeat in inherited configs so an older home-level override cannot
        # replace these provider endpoint/model definitions.
        for name, provider in template['providers'].items():
            providers[name] = provider
        if updated != data:
            updates.append((path, updated))
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S-%f')
    for path, data in updates:
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.exists():
            backup = path.with_name(path.name + '.bak-' + stamp)
            shutil.copy2(path, backup)
            backup.chmod(0o600)
            print(f'Backup: {backup}')
        # Normalize JSONC to JSON; the original comments remain in the backup.
        with open(path, 'w', opener=lambda name, flags: os.open(name, flags, 0o600)) as stream:
            json.dump(data, stream, indent=2)
            stream.write('\n')
        path.chmod(0o600)
        print(f'Updated: {path}')
    print('Default: llm-hub/auto -> http://imac-thunder:4000/v1 (home, via iMac router)')
    print('Local fallback: m4pro-local/* -> http://127.0.0.1:8082/v1 (on the road, direct llama-swap)')
    print('Models: qwen35/qwen36/gemma4/qwen4 (+ auto, small) at home; qwen35-35b/qwen36-35b-q6/gemma4-31b-q5/qwen4-35b-q4 locally.')
    print('Existing providers and MCPs preserved. Project model overrides still take precedence.')
    print('Start local models separately when offline: ./scripts/start-models.sh m4pro')
    print('In OpenCode: /reload, then /models. Pick llm-hub/* at home or m4pro-local/* on the road.')


if __name__ == '__main__':
    home = Path.home()
    try:
        setup(home, Path(os.environ.get('XDG_CONFIG_HOME', home / '.config')) / 'opencode')
    except (OSError, ValueError, TypeError) as error:
        raise SystemExit(f'Cannot configure local OpenCode: {error}')
