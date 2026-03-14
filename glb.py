import os


def _resolve_cfg_folder():
    """Return writable config folder for any OS."""
    env_path = os.environ.get('SF_CFG_FOLDER')
    if env_path:
        return os.path.join(env_path, '')

    windows_default = 'C:\\Users\\Public\\sf\\'
    if os.path.isdir(windows_default):
        return windows_default

    local_fallback = os.path.join(os.path.dirname(__file__), 'tmp')
    os.makedirs(local_fallback, exist_ok=True)
    return os.path.join(local_fallback, '')


CFG_FOLDER = _resolve_cfg_folder()
