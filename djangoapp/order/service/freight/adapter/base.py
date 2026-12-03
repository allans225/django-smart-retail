from abc import ABC, abstractmethod

class BaseFreightService(ABC):
    @abstractmethod
    def calculate_freight(self, items: list, destination_zip: str) -> list:
        raise NotImplementedError("Subclasses must implement calculate_freight.")
    