from django.db import models

class StoreConfig(models.Model):
    class Meta:
        verbose_name = "Configuração da Loja"
        verbose_name_plural = "Configurações da Loja"

    store_name = models.CharField(max_length=100, dafault="Lua Store")
    origin_cep = models.CharField(max_length=9, default="80000-000", verbose_name="CEP de origem (Expedição)")
    contact_email = models.CharField(default="lua@smartretail.com", verbose_name="E-mail de contato")

    def save(self, *args, **kwargs):
        # Garante apenas 1 registro no BD (Padrão Singleton)
        self.pk = 1
        super().save(*args, **kwargs)

    @classmethod
    def get_config(cls):
        config, _ = cls.objects.get_or_create(pk=1)
        return config