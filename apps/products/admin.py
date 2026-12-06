from django.contrib import admin

from .models import Product, ProductCategory, ProductImage, ProductLicense, ProductVersion


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1


class ProductVersionInline(admin.TabularInline):
    model = ProductVersion
    extra = 1


@admin.register(ProductCategory)
class ProductCategoryAdmin(admin.ModelAdmin):
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('title', 'category', 'price', 'is_featured', 'is_active')
    list_filter = ('category', 'is_featured', 'is_active')
    search_fields = ('title', 'description', 'technologies')
    prepopulated_fields = {'slug': ('title',)}
    inlines = (ProductImageInline, ProductVersionInline)


@admin.register(ProductLicense)
class ProductLicenseAdmin(admin.ModelAdmin):
    search_fields = ('name', 'summary')
