from django.db import transaction
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import Order, OrderItem
from .serializers import OrderCreateSerializer, OrderSerializer, OrderListSerializer
from apps.stores.models import Store, Inventory
from apps.products.models import Product
from django.db.models import Count, Sum
from .tasks import send_order_confirmation


class OrderCreateView(APIView):
    def post(self, request):
        serializer = OrderCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data
        store_id = data['store_id']
        items = data['items']

        try:
            store = Store.objects.get(pk=store_id)
        except Store.DoesNotExist:
            return Response({'error': 'Store not found'}, status=status.HTTP_404_NOT_FOUND)

        product_ids = [item['product_id'] for item in items]
        products = {p.id: p for p in Product.objects.filter(id__in=product_ids)}

        missing = set(product_ids) - set(products.keys())
        if missing:
            return Response({'error': f'Products not found: {list(missing)}'}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            inventory_map = {
                inv.product_id: inv
                for inv in Inventory.objects.select_for_update().filter(
                    store=store, product_id__in=product_ids
                )
            }

            insufficient = []
            for item in items:
                pid = item['product_id']
                qty = item['quantity_requested']
                inv = inventory_map.get(pid)
                if inv is None or inv.quantity < qty:
                    available = inv.quantity if inv else 0
                    insufficient.append({
                        'product_id': pid,
                        'requested': qty,
                        'available': available,
                    })

            if insufficient:
                order = Order.objects.create(store=store, status=Order.STATUS_REJECTED)
                for item in items:
                    OrderItem.objects.create(
                        order=order,
                        product_id=item['product_id'],
                        quantity_requested=item['quantity_requested'],
                    )
                order_data = self._serialize_order(order)
                order_data['insufficient_items'] = insufficient
                return Response(order_data, status=status.HTTP_200_OK)

            order = Order.objects.create(store=store, status=Order.STATUS_CONFIRMED)
            for item in items:
                pid = item['product_id']
                qty = item['quantity_requested']
                OrderItem.objects.create(
                    order=order,
                    product_id=pid,
                    quantity_requested=qty,
                )
                inv = inventory_map[pid]
                inv.quantity -= qty
                inv.save(update_fields=['quantity'])

        send_order_confirmation.delay(order.id)

        return Response(self._serialize_order(order), status=status.HTTP_201_CREATED)

    def _serialize_order(self, order):
        order_with_count = Order.objects.annotate(total_items=Count('items')).get(pk=order.pk)
        serializer = OrderSerializer(order_with_count)
        return serializer.data


class StoreOrderListView(APIView):
    def get(self, request, store_id):
        try:
            store = Store.objects.get(pk=store_id)
        except Store.DoesNotExist:
            return Response({'error': 'Store not found'}, status=status.HTTP_404_NOT_FOUND)

        orders = (
            Order.objects.filter(store=store)
            .annotate(total_items=Count('items'))
            .order_by('-created_at')
        )

        serializer = OrderListSerializer(orders, many=True)
        return Response(serializer.data)
