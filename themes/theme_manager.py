import os
import json
import re
from PySide6.QtWidgets import QApplication


class ThemeManager:
    """
    Manages loading theme tokens from JSON files and injecting them 
    into QSS templates to apply consistent styling across the platform.
    """

    def __init__(self, theme_dir: str):
        self.theme_dir = theme_dir
        self.current_theme_name = "dark_neon"
        self.tokens = {}

    def load_theme(self, theme_name: str):
        """Load tokens for the specified theme from the tokens directory."""
        token_file = os.path.join(self.theme_dir, "tokens", f"{theme_name}.json")
        if not os.path.exists(token_file):
            print(f"Theme tokens not found for: {theme_name}")
            return

        try:
            with open(token_file, 'r') as f:
                data = json.load(f)
                self.tokens = data.get("tokens", {})
                self.current_theme_name = theme_name
        except (json.JSONDecodeError, IOError) as e:
            print(f"Error loading theme tokens: {e}")

    def apply_theme(self, app: QApplication):
        """Inject tokens into the style template and apply to the whole app."""
        template_file = os.path.join(self.theme_dir, "base.qss.template")
        if not os.path.exists(template_file):
            print(f"Style template not found at {template_file}")
            return

        try:
            with open(template_file, 'r') as f:
                qss_content = f.read()

            # Replace {{token_name}} with actual hex values from the loaded tokens
            def replace_token(match):
                token_name = match.group(1)
                return self.tokens.get(token_name, f"MISSING_{token_name}")

            rendered_qss = re.sub(r'\{\{([a-zA-Z0-9_]+)\}\}', replace_token, qss_content)
            app.setStyleSheet(rendered_qss)
        except IOError as e:
            print(f"Error applying theme: {e}")

    def get_token(self, token_name: str, default: str = "#ff00ff") -> str:
        """Retrieve a specific color token value for manual styling if needed."""
        return self.tokens.get(token_name, default)
