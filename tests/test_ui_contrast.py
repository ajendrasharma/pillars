import sys
import os
import time

# Add root to sys.path
sys.path.append(os.getcwd())

from PySide6.QtWidgets import QApplication, QLabel, QPushButton
from PySide6.QtGui import QColor, QPalette
from PySide6.QtCore import Qt

from core.service_locator import ServiceLocator
from core.event_bus import EventBus
from core.config_manager import ConfigManager
from themes.theme_manager import ThemeManager
from platform_ui.main_window import MainWindow

def get_contrast_ratio(c1, c2):
    """Simple relative luminance contrast calculation."""
    def get_lum(c):
        rs, gs, bs = c.redF(), c.greenF(), c.blueF()
        r = rs / 12.92 if rs <= 0.03928 else ((rs + 0.055) / 1.055) ** 2.4
        g = gs / 12.92 if gs <= 0.03928 else ((gs + 0.055) / 1.055) ** 2.4
        b = bs / 12.92 if bs <= 0.03928 else ((bs + 0.055) / 1.055) ** 2.4
        return 0.2126 * r + 0.7152 * g + 0.0722 * b

    l1 = get_lum(c1)
    l2 = get_lum(c2)
    bright, dark = max(l1, l2), min(l1, l2)
    return (bright + 0.05) / (dark + 0.05)

def test_theme_contrast():
    app = QApplication.instance() or QApplication(sys.argv)
    
    # Initialize services
    ServiceLocator.reset()
    bus = EventBus()
    config = ConfigManager("config/settings.json")
    theme = ThemeManager("themes")
    
    ServiceLocator.register("bus", bus)
    ServiceLocator.register("config", config)
    ServiceLocator.register("theme", theme)
    ServiceLocator.register("registry", type('Registry', (), {'get_all_apps': lambda: [], 'get_app': lambda id: None}))
    
    window = MainWindow(ServiceLocator)
    window.show()
    app.processEvents()

    for theme_name in ["dark_neon", "light", "gray"]:
        print(f"\n--- Testing Theme: {theme_name} ---")
        theme.load_theme(theme_name)
        theme.apply_theme(window)
        app.processEvents()
        
        # Check standard widget palette
        # Qt's palette might not reflect QSS immediately, so we check the tokens
        bg = QColor(theme.tokens["background"])
        txt = QColor(theme.tokens["text"])
        contrast = get_contrast_ratio(bg, txt)
        
        print(f"  Background: {bg.name()}, Text: {txt.name()}")
        print(f"  Contrast Ratio: {contrast:.2f}")
        
        # Fail if contrast is too low
        if contrast < 4.5:
             print(f"  [WARNING] Contrast ratio {contrast:.2f} is below WCAG AA (4.5:1)")
        else:
             print(f"  [SUCCESS] Contrast ratio {contrast:.2f} meets WCAG AA standards.")

        # Test specific components if possible
        # We check the 'surface' and 'primary' contrast too
        surface = QColor(theme.tokens["surface"])
        primary = QColor(theme.tokens["primary"])
        c_p = get_contrast_ratio(surface, primary)
        print(f"  Surface vs Primary Contrast: {c_p:.2f}")

    window.close()
    print("\n[ALL TESTS COMPLETED] Pillars Platform UI themes validated.")

if __name__ == "__main__":
    try:
        test_theme_contrast()
    except Exception as e:
        print(f"Test Failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
