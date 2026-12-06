from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import get_object_or_404, render

from .models import Product, ProductCategory


def store(request):
    products = Product.objects.filter(is_active=True).select_related('category')
    search = request.GET.get('q', '').strip()
    category = request.GET.get('category', '').strip()
    sort = request.GET.get('sort', 'featured')

    if search:
        products = products.filter(
            Q(title__icontains=search)
            | Q(short_description__icontains=search)
            | Q(description__icontains=search)
            | Q(technologies__icontains=search)
        )
    if category:
        products = products.filter(category__slug=category)

    if sort == 'price-low':
        products = products.order_by('price')
    elif sort == 'price-high':
        products = products.order_by('-price')
    elif sort == 'newest':
        products = products.order_by('-created_at')
    else:
        products = products.order_by('-is_featured', '-created_at')

    paginator = Paginator(products, 9)
    page = paginator.get_page(request.GET.get('page'))
    return render(request, 'store/store.html', {
        'page_obj': page,
        'categories': ProductCategory.objects.all(),
        'search': search,
        'selected_category': category,
        'sort': sort,
    })


def product_detail(request, slug):
    product = get_object_or_404(
        Product.objects.select_related('category').prefetch_related('images', 'versions'),
        slug=slug,
        is_active=True,
    )
    related = Product.objects.filter(
        category=product.category,
        is_active=True,
    ).exclude(pk=product.pk)[:3]
    return render(request, 'store/product_detail.html', {
        'product': product,
        'related': related,
    })
