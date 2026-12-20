import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.utils import timezone

from apps.products.models import Product


class Order(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        PAID = 'paid', 'Paid'
        FULFILLED = 'fulfilled', 'Fulfilled'
        CANCELLED = 'cancelled', 'Cancelled'
        REFUNDED = 'refunded', 'Refunded'

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='orders',
    )
    order_number = models.CharField(max_length=30, unique=True, editable=False)
    checkout_token = models.CharField(max_length=32, unique=True, null=True, blank=True, editable=False)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    subtotal = models.DecimalField(max_digits=12, decimal_places=2)
    total = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default='KES')
    customer_email = models.EmailField()
    customer_phone = models.CharField(max_length=30, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    paid_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        ordering = ['-created_at']

    def save(self, *args, **kwargs):
        if not self.order_number:
            today = timezone.localdate().strftime('%Y%m%d')
            self.order_number = f'NEX-ORD-{today}-{uuid.uuid4().hex[:13].upper()}'
        super().save(*args, **kwargs)

    @transaction.atomic
    def transition_to(self, new_status, actor=None):
        order = type(self).objects.select_for_update().get(pk=self.pk)
        if new_status not in self.Status.values:
            raise ValidationError('Choose a valid order status.')
        if new_status == order.status:
            self.status = order.status
            self.paid_at = order.paid_at
            return False

        allowed_transitions = {
            self.Status.PENDING: {self.Status.PAID, self.Status.CANCELLED},
            self.Status.PAID: {self.Status.FULFILLED, self.Status.REFUNDED},
            self.Status.FULFILLED: {self.Status.REFUNDED},
            self.Status.CANCELLED: set(),
            self.Status.REFUNDED: set(),
        }
        if new_status not in allowed_transitions[order.status]:
            raise ValidationError(
                f'An order cannot transition from {order.get_status_display()} '
                f'to {dict(self.Status.choices)[new_status]}.',
            )

        previous_status = order.status
        order.status = new_status
        fields = ['status']
        if new_status == self.Status.PAID:
            order.paid_at = timezone.now()
            fields.append('paid_at')
        order.save(update_fields=fields)
        OrderStatusHistory.objects.create(
            order=order,
            actor=actor,
            previous_status=previous_status,
            new_status=new_status,
        )
        self.status = order.status
        self.paid_at = order.paid_at
        return True

    def __str__(self):
        return self.order_number


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    product_title = models.CharField(max_length=180)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    quantity = models.PositiveIntegerField(default=1)

    @property
    def line_total(self):
        return self.unit_price * self.quantity


class DownloadAccess(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='download_access',
    )
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='downloads')
    product = models.ForeignKey(Product, on_delete=models.PROTECT)
    download_count = models.PositiveIntegerField(default=0)
    granted_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('order', 'product')


class OrderStatusHistory(models.Model):
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='status_history',
    )
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='order_status_changes',
    )
    previous_status = models.CharField(max_length=20, choices=Order.Status.choices)
    new_status = models.CharField(max_length=20, choices=Order.Status.choices)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-pk']
