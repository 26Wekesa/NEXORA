from django.core.exceptions import ValidationError
from django.db import models, transaction
from django.utils import timezone

from apps.orders.models import DownloadAccess, Order


class Payment(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        SUCCESSFUL = 'successful', 'Successful'
        FAILED = 'failed', 'Failed'
        REFUNDED = 'refunded', 'Refunded'

    class Method(models.TextChoices):
        MPESA = 'mpesa', 'M-Pesa'
        CARD = 'card', 'Card'

    order = models.ForeignKey(Order, on_delete=models.PROTECT, related_name='payments')
    method = models.CharField(max_length=20, choices=Method.choices)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3, default='KES')
    provider_reference = models.CharField(max_length=100, blank=True, db_index=True)
    provider_payload = models.JSONField(default=dict, blank=True)
    initiated_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        ordering = ['-initiated_at']

    @transaction.atomic
    def mark_successful(self, actor=None):
        payment = type(self).objects.select_for_update().get(pk=self.pk)
        if payment.status == self.Status.SUCCESSFUL:
            return False
        if payment.status != self.Status.PENDING:
            raise ValidationError('Only pending payments can be marked successful.')

        order = Order.objects.select_for_update().get(pk=payment.order_id)
        if order.status == Order.Status.PENDING:
            order.transition_to(Order.Status.PAID, actor=actor)
        elif order.status not in (Order.Status.PAID, Order.Status.FULFILLED):
            raise ValidationError(
                f'A payment cannot succeed while the order is {order.get_status_display().lower()}.',
            )

        payment.status = self.Status.SUCCESSFUL
        payment.completed_at = timezone.now()
        payment.save(update_fields=['status', 'completed_at'])
        for product_id in order.items.values_list('product_id', flat=True).distinct():
            DownloadAccess.objects.get_or_create(
                user_id=order.user_id,
                order=order,
                product_id=product_id,
            )
        self.status = payment.status
        self.completed_at = payment.completed_at
        return True
