from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('apps.products.urls')),
    path('', include('apps.stores.urls')),
    path('', include('apps.orders.urls')),
    path('', include('apps.search.urls')),
]
