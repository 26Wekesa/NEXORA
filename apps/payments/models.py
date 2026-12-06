from django.db import models
from django.utils import timezone

from apps.orders.models import Order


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

    def mark_successful(self):
        if self.status == self.Status.SUCCESSFUL:
            return False
        self.status = self.Status.SUCCESSFUL
        self.completed_at = timezone.now()
        self.save(update_fields=['status', 'completed_at'])
        if self.order.status != self.order.Status.PAID:
            self.order.status = self.order.Status.PAID
            self.order.paid_at = timezone.now()
            self.order.save(update_fields=['status', 'paid_at'])
        return True
