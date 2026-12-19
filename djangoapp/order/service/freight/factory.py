from .adapter.base import BaseFreightService
from .adapter.local import LocalFreightService

class FreightFactory:
    @staticmethod
    def get_freight_service(provider: str = "local") -> BaseFreightService:
        """Retorna a instância do serviço de frete para o provedor informado."""
        normalized_provider = (provider or "local").lower().strip()

        if normalized_provider == "local":
            return LocalFreightService()

        raise ValueError(f"Tipo de serviço de frete desconhecido: {provider}")
