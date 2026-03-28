from abc import ABC, abstractmethod

class BaseConverter(ABC):
    @abstractmethod
    def convert(self, source_path: str, destination_path: str) -> bool:
        """Converts a file from one format to another."""
        pass

    @property
    @abstractmethod
    def source_extension(self) -> str:
        """The input file extension for this converter."""
        pass

    @property
    @abstractmethod
    def destination_extension(self) -> str:
        """The output file extension for this converter."""
        pass
