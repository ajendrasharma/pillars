import sys
import os

# Add root to sys.path
sys.path.append(os.getcwd())

from PySide6.QtWidgets import QApplication, QWidget
from themes.theme_manager import ThemeManager

def test_theme_logic():
    # Setup offline app
    app = QApplication.instance() or QApplication(sys.argv)
    widget = QWidget()
    
    theme_mgr = ThemeManager("themes")
    
    # Verify dark_neon
    theme_mgr.load_theme("dark_neon")
    theme_mgr.apply_theme(app)
    print(f"Theme loaded: {theme_mgr.current_theme_name}")
    assert theme_mgr.current_theme_name == "dark_neon"
    assert "background" in theme_mgr.tokens
    
    # Verify gray
    theme_mgr.load_theme("gray")
    theme_mgr.apply_theme(app)
    print(f"Theme loaded: {theme_mgr.current_theme_name}")
    assert theme_mgr.current_theme_name == "gray"
    assert theme_mgr.tokens["primary"] == "#6c757d"
    
    # Verify light
    theme_mgr.load_theme("light")
    theme_mgr.apply_theme(app)
    print(f"Theme loaded: {theme_mgr.current_theme_name}")
    assert theme_mgr.current_theme_name == "light"
    
    print("\n[SUCCESS] Theme manager logic and token loading validated.")

if __name__ == "__main__":
    try:
        test_theme_logic()
    except Exception as e:
        print(f"Test Failed: {e}")
        sys.exit(1)
