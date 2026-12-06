from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render

from apps.cart.views import get_cart

from .models import Order, OrderItem


@login_required
def checkout(request):
    cart = get_cart(request)
    items = cart.items.select_related('product')
    if not items.exists():
        return render(request, 'orders/checkout.html', {'cart': cart, 'items': []})

    if request.method == 'POST':
        order = Order.objects.create(
            user=request.user,
            subtotal=cart.total,
            total=cart.total,
            customer_email=request.user.email,
            customer_phone=request.POST.get('phone', '').strip(),
        )
        for item in items:
            OrderItem.objects.create(
                order=order,
                product=item.product,
                product_title=item.product.title,
                unit_price=item.product.price,
                quantity=item.quantity,
            )
        items.delete()
        return redirect('orders:order_detail', order_number=order.order_number)

    return render(request, 'orders/checkout.html', {
        'cart': cart,
        'items': items,
    })


@login_required
def order_detail(request, order_number):
    order = get_object_or_404(
        Order.objects.prefetch_related('items', 'payments'),
        order_number=order_number,
        user=request.user,
    )
    return render(request, 'orders/order_detail.html', {'order': order})
