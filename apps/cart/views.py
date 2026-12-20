from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from apps.products.models import Product

from .models import MAX_CART_QUANTITY, Cart, CartItem


def get_cart(request, create=True):
    if request.user.is_authenticated:
        if create:
            cart, _ = Cart.objects.get_or_create(user=request.user)
            return cart
        return Cart.objects.filter(user=request.user).first() or Cart(user=request.user)

    if not request.session.session_key and create:
        request.session.create()
    session_key = request.session.session_key
    cart = (
        Cart.objects.filter(session_key=session_key, user__isnull=True).first()
        if session_key else
        None
    )
    if cart or not create:
        return cart or Cart(session_key=session_key or '')
    return Cart.objects.create(session_key=session_key)


@require_POST
def add_to_cart(request, product_id):
    product = get_object_or_404(Product, pk=product_id, is_active=True)
    cart = get_cart(request)
    item, created = CartItem.objects.get_or_create(cart=cart, product=product)
    added = True
    if created:
        item.quantity = 1
    elif item.quantity >= MAX_CART_QUANTITY:
        added = False
        messages.error(request, f'A maximum of {MAX_CART_QUANTITY} units is allowed per product.')
    else:
        item.quantity += 1
        item.save(update_fields=['quantity'])
    if added:
        messages.success(request, f'{product.title} was added to your cart.')

    if request.headers.get('x-requested-with') == 'XMLHttpRequest':
        return JsonResponse({
            'success': added,
            'message': (
                f'{product.title} was added to your cart.'
                if added else
                f'A maximum of {MAX_CART_QUANTITY} units is allowed per product.'
            ),
            'cart_count': sum(cart.items.values_list('quantity', flat=True)),
        })
    next_url = request.POST.get('next', '')
    if next_url and url_has_allowed_host_and_scheme(
        next_url,
        allowed_hosts={request.get_host()},
        require_https=request.is_secure(),
    ):
        return redirect(next_url)
    return redirect(reverse('products:product_detail', kwargs={'slug': product.slug}))


@require_POST
def update_cart_item(request, item_id):
    cart = get_cart(request, create=False)
    if not cart.pk:
        return redirect('cart:cart')
    item = get_object_or_404(CartItem, pk=item_id, cart=cart)
    try:
        quantity = int(request.POST.get('quantity', ''))
    except (TypeError, ValueError):
        quantity = 0
    if quantity < 1:
        messages.error(request, 'Enter a quantity of at least one.')
    elif quantity > MAX_CART_QUANTITY:
        messages.error(request, f'A maximum of {MAX_CART_QUANTITY} units is allowed per product.')
    else:
        item.quantity = quantity
        item.save(update_fields=['quantity'])
        messages.success(request, 'Cart quantity updated.')
    return redirect('cart:cart')


@require_POST
def remove_cart_item(request, item_id):
    cart = get_cart(request, create=False)
    if cart.pk:
        item = get_object_or_404(CartItem, pk=item_id, cart=cart)
        item.delete()
        messages.success(request, 'Product removed from your cart.')
    return redirect('cart:cart')


def cart_detail(request):
    cart = get_cart(request, create=False)
    return render(request, 'cart/cart.html', {
        'cart': cart,
        'items': cart.items.select_related('product') if cart.pk else [],
        'max_cart_quantity': MAX_CART_QUANTITY,
    })
