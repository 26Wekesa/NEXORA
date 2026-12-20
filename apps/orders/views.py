from decimal import Decimal
import uuid

from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render

from apps.cart.views import get_cart
from apps.cart.models import CartItem

from .models import Order, OrderItem


@login_required
def checkout(request):
    cart = get_cart(request, create=False)
    items = cart.items.select_related('product')
    checkout_token = ''

    if request.method == 'POST':
        checkout_token = request.POST.get('checkout_token', '')
        try:
            parsed_token = uuid.UUID(hex=checkout_token)
            if len(checkout_token) != 32:
                raise ValueError
            checkout_token = parsed_token.hex
        except (ValueError, AttributeError):
            messages.error(request, 'Your checkout session expired. Please try again.')
            return render(request, 'orders/checkout.html', {
                'cart': cart,
                'items': items,
                'checkout_token': uuid.uuid4().hex,
            })

        existing_order = Order.objects.filter(
            user=request.user,
            checkout_token=checkout_token,
        ).first()
        if existing_order:
            return redirect('orders:order_detail', order_number=existing_order.order_number)

    if not items.exists():
        return render(request, 'orders/checkout.html', {'cart': cart, 'items': []})

    if request.method == 'POST':
        with transaction.atomic():
            cart = type(cart).objects.select_for_update().get(pk=cart.pk)
            existing_order = Order.objects.filter(
                user=request.user,
                checkout_token=checkout_token,
            ).first()
            if existing_order:
                return redirect('orders:order_detail', order_number=existing_order.order_number)
            items = list(
                cart.items.select_for_update().select_related('product'),
            )
            unavailable = [item.product.title for item in items if not item.product.is_active]
            if unavailable:
                messages.error(
                    request,
                    'Some products are no longer available. Remove them from your cart before checkout: '
                    + ', '.join(unavailable),
                )
                return render(request, 'orders/checkout.html', {
                    'cart': cart,
                    'items': items,
                    'checkout_token': uuid.uuid4().hex,
                })

            total = sum(
                (item.product.price * item.quantity for item in items),
                start=Decimal('0.00'),
            )
            order = Order.objects.create(
                user=request.user,
                subtotal=total,
                total=total,
                customer_email=request.user.email,
                customer_phone=request.POST.get('phone', '').strip(),
                checkout_token=checkout_token,
            )
            for item in items:
                OrderItem.objects.create(
                    order=order,
                    product=item.product,
                    product_title=item.product.title,
                    unit_price=item.product.price,
                    quantity=item.quantity,
                )
            CartItem.objects.filter(pk__in=[item.pk for item in items]).delete()
        return redirect('orders:order_detail', order_number=order.order_number)

    return render(request, 'orders/checkout.html', {
        'cart': cart,
        'items': items,
        'checkout_token': uuid.uuid4().hex,
    })


@login_required
def order_detail(request, order_number):
    order = get_object_or_404(
        Order.objects.prefetch_related('items__product__versions', 'payments'),
        order_number=order_number,
        user=request.user,
    )
    return render(request, 'orders/order_detail.html', {'order': order})
