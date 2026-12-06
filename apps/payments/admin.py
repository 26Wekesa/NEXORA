from django.contrib import admin

from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        'order',
        'method',
        'status',
        'amount',
        'currency',
        'initiated_at',
        'completed_at',
    )
    list_filter = ('status', 'method', 'currency', 'initiated_at')
    search_fields = ('provider_reference', 'order__order_number', 'order__customer_email')
    fields = (
        'order',
        'method',
        'status',
        'amount',
        'currency',
        'provider_reference',
        'initiated_at',
        'completed_at',
    )
    readonly_fields = fields

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
