import random
from django.core.management.base import BaseCommand
from faker import Faker
from apps.products.models import Category, Product
from apps.stores.models import Store, Inventory

fake = Faker()


CATEGORY_NAMES = [
    'Electronics', 'Clothing', 'Food & Beverages', 'Home & Garden',
    'Sports & Outdoors', 'Books & Media', 'Toys & Games', 'Health & Beauty',
    'Automotive', 'Office Supplies', 'Pet Supplies', 'Jewelry & Accessories',
    'Tools & Hardware', 'Music & Instruments', 'Baby & Kids',
]


class Command(BaseCommand):
    help = 'Seed the database with categories, products, stores, and inventory'

    def add_arguments(self, parser):
        parser.add_argument('--categories', type=int, default=15)
        parser.add_argument('--products', type=int, default=1000)
        parser.add_argument('--stores', type=int, default=20)
        parser.add_argument('--inventory-per-store', type=int, default=300)

    def handle(self, *args, **options):
        num_categories = options['categories']
        num_products = options['products']
        num_stores = options['stores']
        inv_per_store = options['inventory_per_store']

        self.stdout.write('Seeding categories...')
        categories = []
        for i, name in enumerate(CATEGORY_NAMES[:num_categories]):
            cat, _ = Category.objects.get_or_create(name=name)
            categories.append(cat)
        while len(categories) < num_categories:
            name = fake.unique.word().capitalize() + ' Goods'
            cat, created = Category.objects.get_or_create(name=name)
            if created:
                categories.append(cat)
        self.stdout.write(self.style.SUCCESS(f'  Created {len(categories)} categories'))

        self.stdout.write('Seeding products...')
        existing_count = Product.objects.count()
        products_to_create = []
        for _ in range(max(0, num_products - existing_count)):
            products_to_create.append(Product(
                title=fake.catch_phrase() + ' ' + fake.word().capitalize(),
                description=fake.text(max_nb_chars=300) if random.random() > 0.2 else None,
                price=round(random.uniform(1.99, 9999.99), 2),
                category=random.choice(categories),
            ))
        Product.objects.bulk_create(products_to_create, batch_size=200)
        all_products = list(Product.objects.all())
        self.stdout.write(self.style.SUCCESS(f'  Created {len(products_to_create)} products (total: {len(all_products)})'))

        self.stdout.write('Seeding stores...')
        existing_stores = Store.objects.count()
        stores_to_create = []
        for _ in range(max(0, num_stores - existing_stores)):
            stores_to_create.append(Store(
                name=fake.company(),
                location=fake.city() + ', ' + fake.state(),
            ))
        Store.objects.bulk_create(stores_to_create, batch_size=50)
        all_stores = list(Store.objects.all())
        self.stdout.write(self.style.SUCCESS(f'  Created {len(stores_to_create)} stores (total: {len(all_stores)})'))

        self.stdout.write('Seeding inventory...')
        total_inv = 0
        for store in all_stores:
            existing_pids = set(
                Inventory.objects.filter(store=store).values_list('product_id', flat=True)
            )
            available = [p for p in all_products if p.id not in existing_pids]
            chosen = random.sample(available, min(inv_per_store, len(available)))
            inv_batch = [
                Inventory(
                    store=store,
                    product=product,
                    quantity=random.randint(0, 500),
                )
                for product in chosen
            ]
            Inventory.objects.bulk_create(inv_batch, batch_size=200)
            total_inv += len(inv_batch)

        self.stdout.write(self.style.SUCCESS(f'  Created {total_inv} inventory records'))
        self.stdout.write(self.style.SUCCESS('Database seeded successfully!'))
