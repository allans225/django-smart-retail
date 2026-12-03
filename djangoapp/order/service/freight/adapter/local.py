from django.core.exceptions import ValidationError
from order.models import ShippingTable
from .base import BaseFreightService
from decimal import Decimal
from typing import Union
from utils.validator.cep import validate_cep, clean_data

"""
    Classe LocalFreightService implementa a lógica de cálculo de frete com base em uma tabela de frete estática.
"""
class LocalFreightService(BaseFreightService):
    def calculate_freight(self, items: Union[list, tuple], destination_zip: str) -> list:
        """
        Calcula o frete com base em uma tabela de frete estática,
        considerando o peso total dos itens e o CEP de destino.
        Retorna uma lista de dicionários com informações do frete calculado.
        """
        if not validate_cep(destination_zip):
            raise ValidationError("CEP de destino inválido.")

        cleaned_zip = clean_data(destination_zip)
        total_weight = Decimal('0.0')

        for item in items:
            total_weight += self._get_total_weight(
                item_weight=Decimal(str(item["weight"])),
                item_volumetric_weight=Decimal(str(item["volumetric_weight"])),
                quantity=item["quantity"],
            )

        shipping_table = self._get_shipping_table(cleaned_zip)
        excess_weight = self._get_excess_weight(total_weight, shipping_table)
        freight = ((excess_weight * shipping_table.additional_price_per_kg) + shipping_table.base_price).quantize(Decimal("0.01"))

        return [
            {
                "destination_zip": cleaned_zip,
                "total_weight": total_weight,
                "excess_weight": excess_weight,
                "freight": freight,
                "estimated_delivery_days": shipping_table.estimated_delivery_days,
            }
        ]
    
    def _get_shipping_table(self, destination_zip: str) -> ShippingTable:
        """
        Recupera o registro da tabela de frete correspondente ao CEP de destino.
        """
        shipping_table = (
            ShippingTable.objects.filter(
                cep_start__lte=destination_zip,
                cep_end__gte=destination_zip,
            )
            .order_by("base_price")
            .first()
        )

        if not shipping_table:
            raise ValidationError(
                f"Não há tabela de frete configurada para o CEP: {destination_zip}"
            )

        return shipping_table

    def _get_excess_weight(self, total_weight: Decimal, shipping_table: ShippingTable) -> Decimal:
        """
        Calcula o excesso de peso em relação ao limite definido.
        """
        if total_weight > shipping_table.weight_limit:
            return total_weight - shipping_table.weight_limit
        return Decimal('0.000')

    def _get_total_weight(self, item_weight: Decimal, item_volumetric_weight: Decimal, quantity: int) -> Decimal:
        """
        Calcula o peso total de um item considerando a quantidade e o maior valor entre peso real e peso volumétrico.
        """
        return self._get_taxable_weight(item_weight, item_volumetric_weight) * quantity

    def _get_taxable_weight(self, real_weight: Decimal, volumetric_weight: Decimal) -> Decimal:
        """
        Determina o peso tributável para cálculo do frete com base no maior valor (peso real ou peso volumétrico).
        """
        return max(real_weight, volumetric_weight)
