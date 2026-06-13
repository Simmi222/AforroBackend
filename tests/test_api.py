from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework import status
from apps.products.models import Category, Product
from apps.stores.models import Store, Inventory
from apps.orders.models import Order, OrderItem


class OrderCreationTest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.category = Category.objects.create(name='Electronics')
        self.store = Store.objects.create(name='Test Store', location='Test City')
        self.product1 = Product.objects.create(
            title='Laptop', price=999.99, category=self.category
        )
        self.product2 = Product.objects.create(
            title='Mouse', price=29.99, category=self.category
        )
        Inventory.objects.create(store=self.store, product=self.product1, quantity=10)
        Inventory.objects.create(store=self.store, product=self.product2, quantity=5)

    def test_order_confirmed_when_stock_sufficient(self):
        url = reverse('order-create')
        payload = {
            'store_id': self.store.id,
            'items': [
                {'product_id': self.product1.id, 'quantity_requested': 2},
                {'product_id': self.product2.id, 'quantity_requested': 1},
            ],
        }
        response = self.client.post(url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data['status'], 'CONFIRMED')

        self.product1.refresh_from_db()
        inv1 = Inventory.objects.get(store=self.store, product=self.product1)
        inv2 = Inventory.objects.get(store=self.store, product=self.product2)
        self.assertEqual(inv1.quantity, 8)
        self.assertEqual(inv2.quantity, 4)

    def test_order_rejected_when_stock_insufficient(self):
        url = reverse('order-create')
        payload = {
            'store_id': self.store.id,
            'items': [
                {'product_id': self.product1.id, 'quantity_requested': 100},
            ],
        }
        response = self.client.post(url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['status'], 'REJECTED')

        inv1 = Inventory.objects.get(store=self.store, product=self.product1)
        self.assertEqual(inv1.quantity, 10)

    def test_order_rejected_if_any_item_insufficient(self):
        url = reverse('order-create')
        payload = {
            'store_id': self.store.id,
            'items': [
                {'product_id': self.product1.id, 'quantity_requested': 1},
                {'product_id': self.product2.id, 'quantity_requested': 999},
            ],
        }
        response = self.client.post(url, payload, format='json')
        self.assertEqual(response.data['status'], 'REJECTED')

        inv1 = Inventory.objects.get(store=self.store, product=self.product1)
        inv2 = Inventory.objects.get(store=self.store, product=self.product2)
        self.assertEqual(inv1.quantity, 10)
        self.assertEqual(inv2.quantity, 5)

    def test_order_with_invalid_store(self):
        url = reverse('order-create')
        payload = {
            'store_id': 9999,
            'items': [{'product_id': self.product1.id, 'quantity_requested': 1}],
        }
        response = self.client.post(url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_order_with_invalid_product(self):
        url = reverse('order-create')
        payload = {
            'store_id': self.store.id,
            'items': [{'product_id': 9999, 'quantity_requested': 1}],
        }
        response = self.client.post(url, payload, format='json')
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class StoreOrderListTest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.category = Category.objects.create(name='Books')
        self.store = Store.objects.create(name='Book Store', location='Library City')
        self.product = Product.objects.create(
            title='Django Book', price=49.99, category=self.category
        )
        Inventory.objects.create(store=self.store, product=self.product, quantity=50)

    def test_list_store_orders_empty(self):
        url = reverse('store-orders', kwargs={'store_id': self.store.id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 0)

    def test_list_store_orders_sorted_newest_first(self):
        import time
        order1 = Order.objects.create(store=self.store, status=Order.STATUS_CONFIRMED)
        time.sleep(0.01)
        order2 = Order.objects.create(store=self.store, status=Order.STATUS_CONFIRMED)

        url = reverse('store-orders', kwargs={'store_id': self.store.id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        ids = [r['id'] for r in response.data]
        self.assertIn(order1.id, ids)
        self.assertIn(order2.id, ids)
        self.assertEqual(ids[0], max(ids))


class InventoryListTest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.category = Category.objects.create(name='Tools')
        self.store = Store.objects.create(name='Hardware Store', location='Builder City')
        self.product_a = Product.objects.create(title='Hammer', price=15.99, category=self.category)
        self.product_b = Product.objects.create(title='Drill', price=89.99, category=self.category)
        Inventory.objects.create(store=self.store, product=self.product_a, quantity=20)
        Inventory.objects.create(store=self.store, product=self.product_b, quantity=5)

    def test_inventory_returns_products_alphabetically(self):
        url = reverse('store-inventory', kwargs={'store_id': self.store.id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        titles = [item['product_title'] for item in response.data]
        self.assertEqual(titles, sorted(titles))

    def test_inventory_includes_price_and_category(self):
        url = reverse('store-inventory', kwargs={'store_id': self.store.id})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        item = response.data[0]
        self.assertIn('product_title', item)
        self.assertIn('price', item)
        self.assertIn('category_name', item)
        self.assertIn('quantity', item)


class ProductSearchTest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.category = Category.objects.create(name='Gadgets')
        Product.objects.create(title='Bluetooth Speaker', price=59.99, category=self.category)
        Product.objects.create(title='Wireless Headphones', price=129.99, category=self.category)
        Product.objects.create(title='Smart Watch', price=299.99, category=self.category)

    def test_search_by_keyword(self):
        url = reverse('product-search')
        response = self.client.get(url, {'q': 'bluetooth'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['count'], 1)
        self.assertEqual(response.data['results'][0]['title'], 'Bluetooth Speaker')

    def test_search_price_filter(self):
        url = reverse('product-search')
        response = self.client.get(url, {'price_max': '100'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        for result in response.data['results']:
            self.assertLessEqual(float(result['price']), 100)

    def test_search_returns_pagination_metadata(self):
        url = reverse('product-search')
        response = self.client.get(url)
        self.assertIn('count', response.data)
        self.assertIn('next', response.data)
        self.assertIn('previous', response.data)
        self.assertIn('results', response.data)


class AutocompleteTest(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.category = Category.objects.create(name='Tech')
        Product.objects.create(title='Apple AirPods', price=199.99, category=self.category)
        Product.objects.create(title='Apple iPhone', price=999.99, category=self.category)
        Product.objects.create(title='Samsung Galaxy', price=799.99, category=self.category)

    def test_suggest_requires_minimum_3_chars(self):
        url = reverse('product-suggest')
        response = self.client.get(url, {'q': 'ap'})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_suggest_returns_results(self):
        url = reverse('product-suggest')
        response = self.client.get(url, {'q': 'app'})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('suggestions', response.data)
        self.assertGreater(len(response.data['suggestions']), 0)

    def test_suggest_prefix_matches_first(self):
        url = reverse('product-suggest')
        response = self.client.get(url, {'q': 'app'})
        suggestions = response.data['suggestions']
        apple_titles = [s for s in suggestions if s.startswith('Apple')]
        self.assertTrue(len(apple_titles) > 0)

    def test_suggest_max_10_results(self):
        category = Category.objects.get(name='Tech')
        for i in range(15):
            Product.objects.create(
                title=f'Apple Product {i}', price=99.99, category=category
            )
        url = reverse('product-suggest')
        response = self.client.get(url, {'q': 'app'})
        self.assertLessEqual(len(response.data['suggestions']), 10)
