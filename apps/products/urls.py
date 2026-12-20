from django.urls import path

from .views import product_detail, product_download, store

app_name = 'products'

urlpatterns = [
    path('', store, name='store'),
    path('download/<int:product_id>/', product_download, name='download'),
    path(
        'download/<int:product_id>/version/<int:version_id>/',
        product_download,
        name='download_version',
    ),
    path('<slug:slug>/', product_detail, name='product_detail'),
]
