from django.urls import path

from .views import add_to_cart, cart_detail

app_name = 'cart'

urlpatterns = [
    path('', cart_detail, name='cart'),
    path('add/<int:product_id>/', add_to_cart, name='add'),
]
