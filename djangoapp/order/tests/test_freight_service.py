from django.test import TestCase, RequestFactory
from django.contrib.sessions.middleware import SessionMiddleware
from django.contrib.auth.models import User
from decimal import Decimal

from order.service.freight.factory import FreightFactory
from product.models import Category, Product, Variation
from cart.service.cart import CartService
from account.models import Profile, Address
from order.models import ShippingTable

class LocalFreightServiceTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.shipping_table = cls.create_shipping_table()
        cls.profile = cls.create_test_client()
        cls.products = cls.create_products()

    def setUp(self):
        self.service = FreightFactory.get_freight_service()
        self.request = self.create_mock_request(self.profile.user)
        self.cart = CartService.get_cart_instance(self.request)
        self._add_items_to_cart()

    # Testes para o serviço de frete local
    def test_cart_total_items(self):
        total_items = sum(item['qty'] for item in self.cart.items.values())
        self.assertEqual(total_items, 2)  # Espera-se que haja 2 itens no carrinho (1 de cada produto)

    def test_request_cart_instance(self):
        cart_instance = CartService.get_cart_instance(self.request)
        self.assertIsInstance(cart_instance, type(self.cart))

    def test_calculate_freight(self):
        items = self._build_freight_items_from_cart()
        zip_code = self.profile.addresses.first().zip_code
        freight_info = self.service.calculate_freight(items, zip_code)
        self.assertIsInstance(freight_info, list)
        self.assertGreater(len(freight_info), 0)
        self.assertIn('destination_zip', freight_info[0])
        self.assertIn('total_weight', freight_info[0])
        self.assertIn('excess_weight', freight_info[0])
        self.assertIn('freight', freight_info[0])
        self.assertIn('estimated_delivery_days', freight_info[0])

    def test_cart_full_calculations(self):
        db_variations = Variation.objects.filter(id__in=[item.variations.first().pk for item in self.products])
        totals = CartService.get_full_calculations(self.cart, db_variations)
        self.assertIn('selected_items_count', totals)
        self.assertIn('total_items_count', totals)
        self.assertIn('cart_subtotal', totals)
        self.assertIn('grand_total', totals)
        self.assertIn('total_discount', totals)
        self.assertIn('total_discount_percent', totals)

    def test_factory_invalid_provider_raises_value_error(self):
        with self.assertRaises(ValueError):
            FreightFactory.get_freight_service("unknown_provider")

    def test_calculate_freight_values(self):
        items = self._build_freight_items_from_cart()
        zip_code = self.profile.addresses.first().zip_code
        freight_info = self.service.calculate_freight(items, zip_code)

        self.assertEqual(freight_info[0]["destination_zip"], "12345678")
        self.assertEqual(freight_info[0]["total_weight"], Decimal("12.147"))
        self.assertEqual(freight_info[0]["excess_weight"], Decimal("7.147"))
        self.assertEqual(freight_info[0]["freight"], Decimal("24.29"))
        self.assertEqual(freight_info[0]["estimated_delivery_days"], 5)

    # Métodos auxiliares para construir itens de frete a partir do carrinho
    def _build_freight_items_from_cart(self):
        items = []
        for item in self.products:
            variation_quantity_in_cart = 0

            for variation_id, data in self.cart.items.items():
                if str(item.variations.first().id) == str(variation_id):
                    variation_quantity_in_cart = data['qty']
                    break
        
            variation = item.variations.first()
            items.append({
                "weight": variation.weight,
                "volumetric_weight": variation.volumetric_weight,
                "quantity": variation_quantity_in_cart
            })
        return items

    def _add_items_to_cart(self):
        for item in self.products:
            self.cart.add_or_update_item(1, item.variations.first())  # Adiciona 1 unidade de cada item ao carrinho

    # Métodos auxiliares para criar dados de teste
    @classmethod
    def create_test_client(cls):
        user = User.objects.create_user(username='testuser', password='testpassword')
        profile = Profile.objects.create(user=user, birth_date='1990-01-01', cpf='12345678901')
        address = Address.objects.create(
            profile=profile,
            street='Rua Teste',
            number='123',
            neighborhood='Bairro Teste',
            complement='Apto 1',
            city='Cidade Teste',
            zip_code='12345678'
        )
        return profile

    @classmethod
    def create_shipping_table(cls):
        shipping_table = ShippingTable.objects.create(
            region='Teste',
            cep_start='00000000',
            cep_end='99999999',
            weight_limit=Decimal('5.000'),
            base_price=Decimal('10.00'),
            additional_price_per_kg=Decimal('2.00'),
            estimated_delivery_days=5
        )
        return shipping_table


    @classmethod
    def create_products(cls):
        products = []
        category = Category.objects.create(name='Eletrônicos')

        product1 = Product.objects.create(
            name='Smartphone', 
            short_description='Descrição pequena p1', 
            long_description='Descrição longa p1',
            type='S'            
        )
        product2 = Product.objects.create(
            name='Smart TV', 
            short_description='Descrição pequena p2', 
            long_description='Descrição longa p2',
            type='S'
        )

        product1.categories.set([category])
        product2.categories.set([category])

        variation1 = Variation.objects.create(
            product=product1, name='XPTO 260GB', price=Decimal('1000.00'), stock=10, 
            weight=Decimal('0.230'), length=Decimal('15.0'), height=Decimal('7.0'), width=Decimal('0.8')
        )
        variation2 = Variation.objects.create(
            product=product2, name='50 polegadas', price=Decimal('2000.00'), promotional_price=Decimal('1800.00'), stock=5,
            weight=Decimal('8.000'), length=Decimal('110.0'), height=Decimal('65.0'), width=Decimal('10.0')
        )

        products.append(product1)
        products.append(product2)

        return products

    @classmethod
    def create_mock_request(cls, user):
        factory = RequestFactory()
        request = factory.get('/')
        request.user = user

        middleware = SessionMiddleware(lambda req: None)
        middleware.process_request(request)
        request.session.save()
        return request
