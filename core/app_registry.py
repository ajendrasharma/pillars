import os
import importlib.util
from typing import Dict, List, Type
from core.base_app import BaseApp


class AppRegistry:
    """
    Dynamic plugin loader that discovers, registers, and initializes 
    independent apps from the 'apps/' directory.
    """

    def __init__(self, apps_dir: str):
        self.apps_dir = apps_dir
        self.registered_apps: Dict[str, BaseApp] = {}
        self.failed_apps: List[str] = []

    def discover_and_load(self, service_locator):
        """
        Scans the 'apps/' directory for subdirectories containing an 'app.py' 
        file and registers them as BaseApp instances.
        """
        if not os.path.exists(self.apps_dir):
            os.makedirs(self.apps_dir)
            return

        for app_folder in os.listdir(self.apps_dir):
            if app_folder.startswith("_"):  # Ignore directories like _template
                continue

            app_path = os.path.join(self.apps_dir, app_folder)
            if not os.path.isdir(app_path):
                continue

            app_file = os.path.join(app_path, "app.py")
            if os.path.exists(app_file):
                self._load_app_from_file(app_file, service_locator)

    def _load_app_from_file(self, app_file: str, service_locator):
        """
        Dynamically imports the 'app.py' file and attempts to instantiate 
        the BaseApp subclass it contains.
        """
        module_name = f"apps.{os.path.basename(os.path.dirname(app_file))}.app"
        try:
            spec = importlib.util.spec_from_file_location(module_name, app_file)
            if spec is None or spec.loader is None:
                raise ImportError(f"Could not load module spec for {app_file}")

            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)

            # Find the BaseApp implementation within the module
            for attribute_name in dir(module):
                attribute = getattr(module, attribute_name)
                if (
                    isinstance(attribute, type) and
                    issubclass(attribute, BaseApp) and
                    attribute is not BaseApp
                ):
                    app_instance = attribute()
                    self._register_app(app_instance, service_locator)
                    return

            self.failed_apps.append(module_name)
        except Exception as e:
            print(f"Error loading app from {app_file}: {e}")
            self.failed_apps.append(module_name)

    def _register_app(self, app_instance: BaseApp, service_locator):
        """Initialize the app and add it to the internal registry."""
        app_instance.initialize(service_locator)
        self.registered_apps[app_instance.app_id] = app_instance

    def get_all_apps(self) -> List[BaseApp]:
        """Return a list of all successfully registered apps."""
        return list(self.registered_apps.values())

    def get_app(self, app_id: str) -> BaseApp:
        """Retrieve a specific app instance by its unique identifier."""
        return self.registered_apps.get(app_id)
