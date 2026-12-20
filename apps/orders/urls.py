from django.urls import path

from .views import checkout, order_detail

app_name = 'orders'

urlpatterns = [
    path('checkout/', checkout, name='checkout'),
    path('<str:order_number>/', order_detail, name='order_detail'),
]
