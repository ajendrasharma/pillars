from typing import Dict, Any


class ServiceLocator:
    """
    Singleton for accessing global services (Registry, EventBus, Config, etc.) 
    as a centralized dependency injector.
    """

    _instance = None
    _services: Dict[str, Any] = {}

    def __new__(cls):
        """Single instance of ServiceLocator."""
        if cls._instance is None:
            cls._instance = super(ServiceLocator, cls).__new__(cls)
        return cls._instance

    @classmethod
    def register(cls, name: str, service: Any):
        """Register a service under a unique name."""
        cls._services[name] = service

    @classmethod
    def get(cls, name: str) -> Any:
        """Retrieve a service by its name."""
        return cls._services.get(name)

    @classmethod
    def reset(cls):
        """Clear the localized services dictionary (useful for testing)."""
        cls._services.clear()
        cls._instance = None
