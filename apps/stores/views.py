from django.core.cache import cache
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import Store, Inventory
from .serializers import StoreSerializer, InventorySerializer
from django.conf import settings


class StoreInventoryView(APIView):
    def get(self, request, store_id):
        cache_key = f'inventory_store_{store_id}'
        cached = cache.get(cache_key)
        if cached is not None:
            return Response(cached)

        try:
            store = Store.objects.get(pk=store_id)
        except Store.DoesNotExist:
            return Response({'error': 'Store not found'}, status=status.HTTP_404_NOT_FOUND)

        inventory = (
            Inventory.objects.filter(store=store)
            .select_related('product', 'product__category')
            .order_by('product__title')
        )

        serializer = InventorySerializer(inventory, many=True)
        data = serializer.data
        cache.set(cache_key, data, settings.CACHE_TTL_INVENTORY)
        return Response(data)
