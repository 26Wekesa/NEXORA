from django.urls import path

from .views import add_to_cart, cart_detail, remove_cart_item, update_cart_item

app_name = 'cart'

urlpatterns = [
    path('', cart_detail, name='cart'),
    path('add/<int:product_id>/', add_to_cart, name='add'),
    path('item/<int:item_id>/update/', update_cart_item, name='update'),
    path('item/<int:item_id>/remove/', remove_cart_item, name='remove'),
]
