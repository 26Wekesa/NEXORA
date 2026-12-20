from django.db import models

from apps.projects.storage import PrivateMediaStorage


class ProductCategory(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(unique=True)

    class Meta:
        ordering = ['name']
        verbose_name_plural = 'product categories'

    def __str__(self):
        return self.name


class Product(models.Model):
    title = models.CharField(max_length=180)
    slug = models.SlugField(unique=True)
    category = models.ForeignKey(
        ProductCategory,
        on_delete=models.PROTECT,
        related_name='products',
    )
    short_description = models.CharField(max_length=255)
    description = models.TextField()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    preview_image = models.ImageField(upload_to='products/previews/', blank=True)
    demo_url = models.URLField(blank=True)
    features = models.TextField(blank=True)
    technologies = models.CharField(max_length=255, blank=True)
    compatibility = models.CharField(max_length=255, blank=True)
    license_terms = models.TextField(blank=True)
    download_file = models.FileField(
        upload_to='products/',
        blank=True,
        storage=PrivateMediaStorage(),
    )
    is_featured = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title


class ProductImage(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='images')
    image = models.ImageField(upload_to='products/gallery/')
    caption = models.CharField(max_length=160, blank=True)


class ProductVersion(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name='versions')
    version = models.CharField(max_length=30)
    release_notes = models.TextField(blank=True)
    package_file = models.FileField(
        upload_to='product-versions/',
        storage=PrivateMediaStorage(),
    )
    released_at = models.DateField()

    class Meta:
        ordering = ['-released_at']

    def __str__(self):
        return f'{self.product.title} {self.version}'


class ProductLicense(models.Model):
    name = models.CharField(max_length=100)
    summary = models.CharField(max_length=255)
    terms = models.TextField()

    def __str__(self):
        return self.name
