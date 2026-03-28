import os
import json
from typing import Any, Dict


class DotNotationDict(dict):
    """
    A dictionary subclass that allows nested dot-notation access 
    to its keys (e.g., config.app.version).
    """

    def __getattr__(self, key: str) -> Any:
        try:
            value = self[key]
            if isinstance(value, dict):
                return DotNotationDict(value)
            return value
        except KeyError:
            raise AttributeError(f"Key '{key}' not found in configuration.")

    def __setattr__(self, key: str, value: Any):
        self[key] = value


class ConfigManager:
    """
    Handles versioned JSON settings with dot-notation access 
    and handles file-based persistence for platform-wide configurations.
    """

    def __init__(self, config_path: str):
        self.config_path = config_path
        self._settings = DotNotationDict({})
        self.version = "0.1.0"
        self._load_defaults()

    def _load_defaults(self):
        """Set fallback configuration values if the config file is missing."""
        self._settings = DotNotationDict({
            "platform": {
                "version": self.version,
                "theme": "dark_neon",
                "hidpi_scaling": True,
            },
            "para": {
                "base_dir": os.path.join(os.path.expanduser("~"), "PILLARS_PARA")
            },
            "apps": {}
        })

    def load(self):
        """Read settings from the JSON file and apply basic version checks."""
        if not os.path.exists(self.config_path):
            self.save()  # Create initial file
            return

        try:
            with open(self.config_path, 'r') as f:
                data = json.load(f)
                self._migrate(data)
                self._settings = DotNotationDict(data)
        except (json.JSONDecodeError, IOError) as e:
            print(f"Error reading config: {e}. Falling back to defaults.")
            self._load_defaults()

    def save(self):
        """Persist the current settings to the JSON file."""
        os.makedirs(os.path.dirname(self.config_path), exist_ok=True)
        try:
            with open(self.config_path, 'w') as f:
                json.dump(self._settings, f, indent=4)
        except IOError as e:
            print(f"Error saving config: {e}")

    def get(self, key_path: str, default: Any = None) -> Any:
        """
        Retrieve a nested setting using a dot-separated path (e.g., 'platform.theme').
        """
        keys = key_path.split('.')
        current = self._settings
        try:
            for key in keys:
                current = current[key]
            return current
        except (KeyError, TypeError):
            return default

    def set(self, key_path: str, value: Any):
        """Set a nested value in the configuration."""
        keys = key_path.split('.')
        current = self._settings
        for key in keys[:-1]:
            if key not in current or not isinstance(current[key], dict):
                current[key] = {}
            current = current[key]
        current[keys[-1]] = value

    @property
    def settings(self) -> DotNotationDict:
        return self._settings

    def _migrate(self, data: Dict[str, Any]):
        """Placeholder for version-to-version migration logic."""
        file_version = data.get("platform", {}).get("version", "0.0.0")
        if file_version != self.version:
            # Add migration steps if necessary
            data["platform"]["version"] = self.version
            print(f"Migrated config from {file_version} to {self.version}")
            self.save()
