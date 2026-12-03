from django.db import models
from django.contrib.auth.models import User
from utils.validator import cep

class Order(models.Model):
    class Meta:
        verbose_name = "Pedido"
        verbose_name_plural = "Pedidos"

    class StatusChoices(models.TextChoices):
        PENDING = "P", "Aguardando Pagamento"
        APPROVED = "A", "Aprovado"
        SEPARATION = "S", "Em Separação"
        SHIPPED = "B", "A Caminho"
        DELIVERED = "E", "Entregue"
        CANCELED = "C", "Cancelado"
        REFUNDED = "R", "Reembolsado"

    user = models.ForeignKey(User, on_delete=models.CASCADE, verbose_name="Usuário")

    # Detalhes Financeiros
    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=0.00, verbose_name="Subtotal")
    shipping_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0.00, verbose_name="Valor de Frete")
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.00, verbose_name="Valor de Desconto")
    total = models.DecimalField(max_digits=10, decimal_places=2, default=0.00, verbose_name="Preço Total do Pedido")
    
    total_items = models.PositiveIntegerField(default=0, verbose_name="Total de Itens")
    status = models.CharField(
        max_length=1,
        choices=StatusChoices.choices,
        default=StatusChoices.PENDING,
        verbose_name="Status do Pedido"
    )

    # Rastreamento e Logística
    tracking_code = models.CharField(max_length=100, blank=True, null=True, verbose_name="Código de Rastreio")
    shipping_address_snapshot = models.JSONField(blank=True, null=True, verbose_name="Endereço de Entrega (Snapshot)")

    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Criado em")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Atualizado em")
    
    def __str__(self):
        return f"Pedido N. {self.pk}"

class OrderItem(models.Model):
    class Meta:
        verbose_name = "Item do Pedido"
        verbose_name_plural = "Itens do Pedido"

    order = models.ForeignKey(Order, related_name='items', on_delete=models.CASCADE, verbose_name="Pedido")
    product_name = models.CharField(max_length=100, verbose_name="Nome do Produto")
    product_id = models.PositiveIntegerField(verbose_name="ID do Produto")
    variation_name = models.CharField(max_length=100, blank=True, null=True, verbose_name="Variação")
    variation_id = models.PositiveIntegerField(verbose_name="ID da Variação")
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0.00, verbose_name="Preço")
    promotional_price = models.DecimalField(max_digits=10, decimal_places=2, default=0.00, verbose_name="Preço Promocional")
    quantity = models.PositiveIntegerField(default=1, verbose_name="Quantidade")
    image = models.CharField(max_length=2000, blank=True, null=True, verbose_name="Imagem")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Criado em")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Atualizado em")

    def __str__(self):
        return f"Item {self.product_name} do Pedido N. {self.order.pk}"

    def get_total_price(self):
        return self.price * self.quantity

class ShippingTable(models.Model):
    """
        Matriz de frete estática baseada em faixas de CEP e limites de peso e volume.
    """
    region = models.CharField(max_length=100, blank=True, null=True, verbose_name="Nome da Região")
    cep_start = models.CharField(max_length=8, verbose_name="CEP Inicial")
    cep_end = models.CharField(max_length=8, verbose_name="CEP Final")
    weight_limit = models.DecimalField(max_digits=10, decimal_places=3, verbose_name="Limite de Peso (kg)")
    base_price = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Preço Base (R$)")
    additional_price_per_kg = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Preço Adicional por Kg (R$)")
    estimated_delivery_days = models.PositiveIntegerField(verbose_name="Prazo Estimado de Entrega (dias úteis)")

    class Meta:
        verbose_name = "Tabela de Frete"
        verbose_name_plural = "Tabelas de Frete"
        indexes = [
            models.Index(fields=['cep_start', 'cep_end']),
        ]

    def clean(self):
        super().clean()

        cleaned_start = clean_data(self.cep_start or "")
        cleaned_end = clean_data(self.cep_end or "")

        if not cep.validate_cep(cleaned_start):
            raise ValidationError(f"CEP inicial inválido (digite apenas números): {self.cep_start}")

        if not cep.validate_cep(cleaned_end):
            raise ValidationError(f"CEP final inválido (digite apenas números): {self.cep_end}")

        if len(cleaned_start) != 8 or len(cleaned_end) != 8:
            raise ValidationError("Os CEPs devem ter exatamente 8 dígitos.")

        if cleaned_start > cleaned_end:
            raise ValidationError("O CEP inicial deve ser menor ou igual ao CEP final.")

        self.cep_start = cleaned_start
        self.cep_end = cleaned_end

    def __str__(self):
        region_label = f"{self.region} | " if self.region else ""
        return (
            f"{region_label}CEP: {self.cep_start}-{self.cep_end} | "
            f"Até {self.weight_limit}kg | Base: R$ {self.base_price} | "
            f"+/kg: R$ {self.additional_price_per_kg} | {self.estimated_delivery_days}d úteis"
        )