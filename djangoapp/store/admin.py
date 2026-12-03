from django.contrib import admin
from .models import StoreConfig

@admin.register(StoreConfig)
class StoreConfigAdmin(admin.ModelAdmin):
    list_display = ('store_name', 'origin_cep', 'contact_email')

    def has_add_permission(self, request):
        # Impede a criação de uma StoreConfig se já existir uma no banco de dados
        if StoreConfig.objects.exists():
            return False
        return super().has_add_permission(request)

    def has_delete_permission(self, request, obj = None):
        return False
