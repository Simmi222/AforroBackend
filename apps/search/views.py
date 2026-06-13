import hashlib
from django.core.cache import cache
from django.db.models import Q, OuterRef, Subquery, IntegerField
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from apps.products.models import Product
from apps.stores.models import Inventory
from django.conf import settings


class ProductSearchPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = 'page_size'
    max_page_size = 100


class ProductSearchView(APIView):
    def get(self, request):
        params = request.query_params
        q = params.get('q', '').strip()
        category = params.get('category', '').strip()
        price_min = params.get('price_min')
        price_max = params.get('price_max')
        store_id = params.get('store_id')
        in_stock = params.get('in_stock')
        sort = params.get('sort', 'relevance')
        page = params.get('page', '1')
        page_size = params.get('page_size', '20')

        cache_key = 'search:' + hashlib.md5(
            f'{q}|{category}|{price_min}|{price_max}|{store_id}|{in_stock}|{sort}|{page}|{page_size}'.encode()
        ).hexdigest()

        cached = cache.get(cache_key)
        if cached is not None:
            return Response(cached)

        qs = Product.objects.select_related('category').all()

        if q:
            qs = qs.filter(
                Q(title__icontains=q) |
                Q(description__icontains=q) |
                Q(category__name__icontains=q)
            )

        if category:
            qs = qs.filter(category__name__icontains=category)

        if price_min:
            try:
                qs = qs.filter(price__gte=float(price_min))
            except ValueError:
                pass

        if price_max:
            try:
                qs = qs.filter(price__lte=float(price_max))
            except ValueError:
                pass

        if store_id:
            try:
                store_id_int = int(store_id)
                if in_stock and in_stock.lower() == 'true':
                    qs = qs.filter(
                        inventory_items__store_id=store_id_int,
                        inventory_items__quantity__gt=0
                    )
                else:
                    qs = qs.filter(inventory_items__store_id=store_id_int)
            except ValueError:
                pass
        elif in_stock and in_stock.lower() == 'true':
            qs = qs.filter(inventory_items__quantity__gt=0)

        if sort == 'price':
            qs = qs.order_by('price')
        elif sort == 'price_desc':
            qs = qs.order_by('-price')
        elif sort == 'newest':
            qs = qs.order_by('-created_at')
        else:
            if q:
                from django.db.models import Case, When, Value, IntegerField
                qs = qs.annotate(
                    title_match=Case(
                        When(title__icontains=q, then=Value(0)),
                        default=Value(1),
                        output_field=IntegerField()
                    )
                ).order_by('title_match', 'title')
            else:
                qs = qs.order_by('title')

        qs = qs.distinct()

        paginator = ProductSearchPagination()
        page_qs = paginator.paginate_queryset(qs, request)

        store_id_int = None
        if store_id:
            try:
                store_id_int = int(store_id)
            except ValueError:
                pass

        results = []
        if store_id_int and page_qs:
            product_ids = [p.id for p in page_qs]
            inv_map = {
                inv.product_id: inv.quantity
                for inv in Inventory.objects.filter(
                    store_id=store_id_int,
                    product_id__in=product_ids
                )
            }
            for product in page_qs:
                results.append({
                    'id': product.id,
                    'title': product.title,
                    'description': product.description,
                    'price': str(product.price),
                    'category': product.category.name,
                    'created_at': product.created_at,
                    'inventory_quantity': inv_map.get(product.id, 0),
                })
        else:
            for product in (page_qs or []):
                results.append({
                    'id': product.id,
                    'title': product.title,
                    'description': product.description,
                    'price': str(product.price),
                    'category': product.category.name,
                    'created_at': product.created_at,
                })

        response_data = {
            'count': paginator.page.paginator.count if page_qs is not None else 0,
            'next': paginator.get_next_link(),
            'previous': paginator.get_previous_link(),
            'results': results,
        }

        cache.set(cache_key, response_data, settings.CACHE_TTL_SEARCH)
        return Response(response_data)


class ProductSuggestView(APIView):
    def get(self, request):
        q = request.query_params.get('q', '').strip()

        if len(q) < 3:
            return Response(
                {'error': 'Minimum 3 characters required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        ip = request.META.get('HTTP_X_FORWARDED_FOR', request.META.get('REMOTE_ADDR', 'unknown'))
        if ',' in ip:
            ip = ip.split(',')[0].strip()

        rate_key = f'rate_suggest_{ip}'
        current = cache.get(rate_key, 0)
        if current >= settings.RATE_LIMIT_SUGGEST_PER_MINUTE:
            return Response(
                {'error': 'Rate limit exceeded. Max 20 requests per minute.'},
                status=status.HTTP_429_TOO_MANY_REQUESTS
            )
        if current == 0:
            cache.set(rate_key, 1, 60)
        else:
            cache.incr(rate_key)

        cache_key = f'suggest:{q.lower()}'
        cached = cache.get(cache_key)
        if cached is not None:
            return Response({'suggestions': cached})

        prefix_matches = list(
            Product.objects.filter(title__istartswith=q)
            .values_list('title', flat=True)[:10]
        )

        suggestions = list(prefix_matches)
        if len(suggestions) < 10:
            general_matches = list(
                Product.objects.filter(title__icontains=q)
                .exclude(title__istartswith=q)
                .values_list('title', flat=True)[:10 - len(suggestions)]
            )
            suggestions.extend(general_matches)

        cache.set(cache_key, suggestions, settings.CACHE_TTL_AUTOCOMPLETE)
        return Response({'suggestions': suggestions})
