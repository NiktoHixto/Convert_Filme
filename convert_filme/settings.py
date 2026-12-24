import json
from pathlib import Path

from PySide6.QtCore import QStandardPaths


def _settings_file():
    config_directory = Path(
        QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppConfigLocation)
    )
    config_directory.mkdir(parents=True, exist_ok=True)
    return config_directory / "settings.json"


def load_settings():
    path = _settings_file()
    try:
        with path.open("r", encoding="utf-8") as settings_file:
            data = json.load(settings_file)
    except FileNotFoundError:
        return {}

    if not isinstance(data, dict):
        raise ValueError("O arquivo de configuracao precisa conter um objeto JSON.")
    if any(
        not isinstance(data.get(key, ""), str)
        for key in ("origin", "destination")
    ):
        raise ValueError("Os caminhos salvos precisam ser textos.")
    return data


def save_settings(origin, destination):
    path = _settings_file()
    temporary_path = path.with_suffix(".tmp")
    data = {
        "origin": str(origin) if origin else "",
        "destination": str(destination) if destination else "",
    }
    with temporary_path.open("w", encoding="utf-8") as settings_file:
        json.dump(data, settings_file, ensure_ascii=False, indent=2)
    temporary_path.replace(path)
