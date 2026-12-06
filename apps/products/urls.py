from django.urls import path

from .views import product_detail, store

app_name = 'products'

urlpatterns = [
    path('', store, name='store'),
    path('<slug:slug>/', product_detail, name='product_detail'),
]
