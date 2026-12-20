from django.contrib import admin
from django import forms

from .models import Product, ProductCategory, ProductImage, ProductLicense, ProductVersion


class ProductAdminForm(forms.ModelForm):
    class Meta:
        model = Product
        fields = '__all__'
        widgets = {'download_file': forms.FileInput}


class ProductVersionInlineForm(forms.ModelForm):
    class Meta:
        model = ProductVersion
        fields = '__all__'
        widgets = {'package_file': forms.FileInput}


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1


class ProductVersionInline(admin.TabularInline):
    model = ProductVersion
    extra = 1
    form = ProductVersionInlineForm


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
    form = ProductAdminForm


@admin.register(ProductLicense)
class ProductLicenseAdmin(admin.ModelAdmin):
    search_fields = ('name', 'summary')
