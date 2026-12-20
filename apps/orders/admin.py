from django.contrib import admin

from .models import Order, OrderItem, OrderStatusHistory


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    fields = ('product_title', 'unit_price', 'quantity', 'line_total')
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


class OrderStatusHistoryInline(admin.TabularInline):
    model = OrderStatusHistory
    fields = ('actor', 'previous_status', 'new_status', 'created_at')
    readonly_fields = fields
    extra = 0
    can_delete = False

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        'order_number',
        'user',
        'status',
        'total',
        'currency',
        'created_at',
    )
    list_filter = ('status', 'currency', 'created_at')
    search_fields = ('order_number', 'customer_email', 'user__username', 'user__email')
    readonly_fields = (
        'order_number',
        'user',
        'subtotal',
        'total',
        'currency',
        'customer_email',
        'customer_phone',
        'created_at',
        'paid_at',
        'status',
    )
    fields = readonly_fields
    inlines = (OrderItemInline, OrderStatusHistoryInline)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
