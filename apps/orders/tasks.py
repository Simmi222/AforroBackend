from celery import shared_task
from django.core.cache import cache
import logging

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_order_confirmation(self, order_id):
    try:
        from apps.orders.models import Order
        order = Order.objects.select_related('store').prefetch_related('items__product').get(pk=order_id)

        logger.info(
            'Order confirmation: Order #%s for store "%s" is %s with %s item(s).',
            order.id, order.store.name, order.status, order.items.count()
        )
        return {
            'order_id': order.id,
            'store': order.store.name,
            'status': order.status,
        }
    except Exception as exc:
        raise self.retry(exc=exc)


@shared_task
def generate_daily_inventory_summary():
    from apps.stores.models import Store, Inventory
    from django.db.models import Sum, Count

    stores = Store.objects.all()
    summaries = []

    for store in stores:
        stats = Inventory.objects.filter(store=store).aggregate(
            total_products=Count('id'),
            total_stock=Sum('quantity'),
        )
        summaries.append({
            'store': store.name,
            'total_products': stats['total_products'] or 0,
            'total_stock': stats['total_stock'] or 0,
        })

    cache_key = 'daily_inventory_summary'
    cache.set(cache_key, summaries, 60 * 60 * 24)

    logger.info('Daily inventory summary generated for %s stores.', len(summaries))
    return summaries
