from django.contrib.messages import constants as django_messages
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from django.shortcuts import render
from django.http import JsonResponse

from django.views.generic.list import ListView
from django.views.generic.detail import DetailView
from django.views import View

from utils.mixins import MessageMixin
from utils.validator.address import get_user_default_address
from utils.validator.cep import validate_cep, clean_data

from cart.service.cart import CartService
from order.service.freight.factory import FreightFactory
from . import models
import json

class ProductListView(ListView):
    model = models.Product
    template_name = 'product/list.html'
    context_object_name = 'products'
    paginate_by = 20

    def get_queryset(self):
        queryset = models.Product.objects.all()
        return queryset

class DetailProduct(DetailView):
    model = models.Product
    template_name = 'product/detail.html'
    context_object_name = 'product'
    slug_url_kwarg = 'slug'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        product = self.object # acessa o produto atual do contexto
        main_variation = product.get_main_variation # obtém a variação principal do produto
        default_address = self._get_user_default_address() # obtém o endereço padrão do usuário logado, se houver
        zip_code = default_address.zip_code if default_address else None # obtém o CEP do endereço padrão, se houver

        context['main_variation'] = main_variation
        context['default_address'] = default_address

        # Calcula o frete inicial com base na variação principal e no CEP do endereço padrão do usuário, se disponível
        context['initial_shipping'] = self._build_initial_shipping(product, zip_code)
        return context

    def _get_user_default_address(self):
        """Busca o endereço padrão do usuário logado."""
        if self.request.user.is_authenticated:
            return get_user_default_address(self.request.user)
        return None

    @staticmethod
    def _build_initial_shipping(product, zip_code: str | None) -> dict | None:
        main_variation = product.get_main_variation
        if not main_variation or not zip_code:
            return None
        
        # payload para o cálculo do frete, considerando apenas a variação principal do produto
        items = [
            {
                "weight": main_variation.weight,
                "volumetric_weight": main_variation.volumetric_weight,
                "quantity": 1,
            }
        ]

        try:
            service = FreightFactory.get_freight_service()
            shipping_info = service.calculate_freight(items, zip_code)[0]
        except ValidationError as e:
            message = e.messages[0] if hasattr(e, "messages") else str(e)
            return {"error": message}
        
        days = shipping_info.get("estimated_delivery_days")
        days_label = f"{days} dia útil" if days == 1 else f"{days} dias úteis"

        return {
            "zip_code": shipping_info.get("destination_zip"),
            "estimated_delivery_days": f"até {days_label}",
            "freight_cost": shipping_info.get("freight"),
        }
 
class VariationFreightView(View):
    def post(self, request, *args, **kwargs):
        try:
            payload = json.loads(request.body.decode("utf-8") or "{}")
        except (UnicodeDecodeError, json.JSONDecodeError):
            return JsonResponse({"error": "JSON inválido."}, status=400)

        variation_id = payload.get("variation_id")
        if not variation_id:
            return JsonResponse({"error": "Variação não informada."}, status=400)

        try:
            quantity = max(1, int(payload.get("quantity", 1)))
        except (TypeError, ValueError):
            return JsonResponse({"error": "Quantidade inválida."}, status=400)

        zip_code = self._resolve_zip_code(request, payload.get("zip_code"))
        if not zip_code:
            return JsonResponse(
                {"error": "CEP não disponível. Cadastre um endereço ou informe um CEP."},
                status=400,
            )

        variation = get_object_or_404(models.Variation, pk=variation_id)
        items = [
            {
                "weight": variation.weight,
                "volumetric_weight": variation.volumetric_weight,
                "quantity": quantity,
            }
        ]

        try:
            service = FreightFactory.get_freight_service()
            result = service.calculate_freight(items, zip_code)[0]
        except ValidationError as exc:
            message = exc.messages[0] if hasattr(exc, "messages") else str(exc)
            return JsonResponse({"error": message}, status=400)

        request.session["shipping_zip"] = result["destination_zip"]
        days = result["estimated_delivery_days"]
        days_label = f"{days} dia útil" if days == 1 else f"{days} dias úteis"

        return JsonResponse(
            {
                "zip_code": result["destination_zip"],
                "freight_cost": f"{result['freight']:.2f}",
                "estimated_delivery_days": f"até {days_label}",
            }
        )
    
    @staticmethod
    def _resolve_zip_code(request, payload_zip: str | None) -> str | None:
        if payload_zip and validate_cep(payload_zip):
            return payload_zip
        
        if request.user.is_authenticated:
            default_address = get_user_default_address(request.user)
            if default_address and default_address.zip_code and validate_cep(default_address.zip_code):
                return clean_data(default_address.zip_code)
        
        session_zip = request.session.get("shipping_zip")
        if session_zip and validate_cep(session_zip): 
            return clean_data(session_zip)
    
        return None

class CartDetailView(View):
    def get(self, request, *args, **kwargs):
        cart = CartService.get_cart_instance(request)
        variation_ids = cart.items.keys()
        variations = models.Variation.objects.filter(
            id__in=variation_ids
        ).select_related('product').order_by('product__name')  # Ordena por nome do produto para exibição mais amigável
        
        cart_items = []
        for variation in variations:
            quantity = CartService.data_normalization(cart.items.get(str(variation.id), {}))['qty']
            is_selected = CartService.data_normalization(cart.items.get(str(variation.id), {}))['selected']
    
            cart_items.append({
                'variation': variation,
                'quantity': quantity,
                'selected': is_selected,  # Adiciona o estado de seleção ao contexto do item
            })

        totals = CartService.get_full_calculations(cart, variations)

        context = {
            'cart_items': cart_items,
            **totals 
        }
        return render(request, 'product/cart.html', context)

class AddToCartView(View, MessageMixin):
    def post(self, request, *args, **kwargs):
        if request.headers.get('x-requested-with') != 'XMLHttpRequest':
            return self.render_message(
                request,
                message='Acesso negado',
                level=django_messages.ERROR,
                status=400
            )

        # Garante que o ID seja tratado como String para a Sessão
        variation_id = request.POST.get('variation_id')
        if not variation_id:
            return self.render_message(
                request,
                message='ID da variação ausente',
                level=django_messages.ERROR,
                status=400
            )

        # Validação de quantidade requerida    
        try:
            quantity = int(request.POST.get('quantity', 1))
        except (ValueError, TypeError):
            quantity = 0

        variation = get_object_or_404(models.Variation, id=variation_id)

        if variation.stock <= 0:
            return self.render_message(
                request,
                message='Produto fora de estoque.',
                level=django_messages.ERROR,
                status=400
            )

        if quantity <= 0:
            return self.render_message(
                request,
                message='Quantidade inválida. Por favor, insira um valor positivo.',
                level=django_messages.ERROR,
                status=400
            )

        if variation.stock < quantity:
            return self.render_message(
                request,
                message=f'Estoque insuficiente ({variation.stock} disponíveis).',
                level=django_messages.ERROR,
                extra_data={'available_stock': variation.stock},
                status=400
            )

        cart = CartService.get_cart_instance(request) # Instancia Classe Cart a partir da sessão
        cart.add_or_update_item(quantity, variation)  # Add ou atualiza o item no carrinho

        CartService.save(request, cart) # Salvando o carrinho atualizado na sessão

        # Calcular os totais atualizados para retornar na resposta AJAX
        variations = models.Variation.objects.filter(id__in=cart.items.keys())
        full_data = CartService.get_full_calculations(cart, variations)

        return self.render_message(
            request,
            message=f'Adicionado: {variation.product.name} ({variation.name})',
            level=django_messages.SUCCESS,
            extra_data={'total_items_count': full_data['total_items_count']},
            status=200
        )

class RemoveFromCartView(View, MessageMixin):
    def post(self, request, *args, **kwargs):
        if request.headers.get('x-requested-with') != 'XMLHttpRequest':
            return self.render_message(
                request,
                message='Acesso negado',
                level=django_messages.ERROR,
                status=400
            )

        variation_id = request.POST.get('variation_id')
        
        # se não houver ID ou se o ID for a string 'null'
        if not variation_id or variation_id == 'null':
            return self.render_message(
                request,
                message='ID da variação inválido',
                level=django_messages.ERROR,
                status=400
            )

        cart = CartService.get_cart_instance(request) # Instancia Classe Cart a partir da sessão

        # Tenta remover o item do carrinho usando o método remove_item da classe Cart, 
        # que retorna True se o item foi removido com sucesso.
        try:
            if cart.remove_item(variation_id):
                # Salva o carrinho atualizado na sessão do user
                CartService.save(request, cart)

                # Busca as variações restantes para recalcular os totais
                remaining_ids = cart.items.keys()
                # Evita consulta desnecessária ao banco de dados se o carrinho estiver vazio após a remoção
                variations = models.Variation.objects.filter(id__in=remaining_ids) if remaining_ids else []
                
                # Recalcula os totais atualizados para retornar na resposta AJAX
                totals = CartService.get_full_calculations(cart, variations)

                return self.render_message(
                    request,
                    message='Produto removido do carrinho',
                    level=django_messages.SUCCESS,
                    extra_data=totals,
                    status=200
                )

            return self.render_message(
                request,
                message='Produto não encontrado no carrinho',
                level=django_messages.ERROR,
                status=404
            )
        
        except Exception as e:
            # return JsonResponse({'status': 'error', 'message': 'Message: ' + str(e)}, status=500)
            return self.render_message(
                request,
                message='Ocorreu um erro ao remover o produto: ' + str(e),
                level=django_messages.ERROR,
                status=500
            )    

class UpdateItemSelectionCartView(View, MessageMixin):
    def post(self, request):
        # 'scope' define se a ação é em um item ('single'), em todos ('all') ou promocionais ('discounted')
        scope = request.POST.get('scope', 'single')
        is_selected = request.POST.get('selected') == 'true' # Convertendo string para booleano
        variation_id = request.POST.get('variation_id')      # 'variation_id' só é relevante quando o scope é 'single'
        
        cart = CartService.get_cart_instance(request)
        CartService.update_selection_by_scope(cart, scope, is_selected, variation_id)
        CartService.save(request, cart)

        variations = models.Variation.objects.filter(id__in=cart.items.keys())
        totals = CartService.get_full_calculations(cart, variations)

        return self.render_message(
            request,
            level=django_messages.SUCCESS,
            extra_data=totals,
            status=200
        )

class UpdateItemQuantityCartView(View, MessageMixin):
    def post(self, request):
        variation_id = request.POST.get('variation_id')
        try:
            new_qty = int(request.POST.get('new_qty', 1))
        except ValueError:
            return self.render_message(
                request,
                message='Quantidade inválida',
                level=django_messages.ERROR,
                status=400
            )

        # Validação de Estoque
        variation = get_object_or_404(models.Variation, id=variation_id)
        if new_qty > variation.stock:
            return self.render_message(
                request,
                message=f'Estoque insuficiente ({variation.stock} disponíveis)',
                level=django_messages.ERROR,
                status=400
            )

        # Atualização da Sessão
        cart = CartService.get_cart_instance(request)
        if variation_id in cart.items:
            # Sobrescreve a quantidade do item existente com a nova quantidade
            cart.add_or_update_item(new_qty, variation, overwrite=True)

        CartService.save(request, cart)
        variations = models.Variation.objects.filter(id__in=cart.items.keys())
        totals = CartService.get_full_calculations(cart, variations)

        return self.render_message(
            request,
            level=django_messages.SUCCESS,
            extra_data=totals,
            status=200
        )
