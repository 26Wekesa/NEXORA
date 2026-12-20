import uuid
from urllib.parse import urlsplit

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import (
    FileExtensionValidator,
    MaxValueValidator,
    MinValueValidator,
)
from django.db import models
from django.db.models import Q
from django.utils import timezone

from .storage import PrivateProjectUpdateStorage
from .validators import validate_project_attachment, validate_project_update_image


class ProjectRequest(models.Model):
    class Status(models.TextChoices):
        SUBMITTED = 'submitted', 'Submitted'
        REVIEWING = 'reviewing', 'Under review'
        QUOTED = 'quoted', 'Quotation sent'
        APPROVED = 'approved', 'Approved'
        IN_PROGRESS = 'in_progress', 'In progress'
        ON_HOLD = 'on_hold', 'On hold'
        COMPLETED = 'completed', 'Completed'
        DECLINED = 'declined', 'Declined'

    class Stage(models.TextChoices):
        REQUESTED = 'requested', 'Requested'
        APPROVED = 'approved', 'Approved'
        DESIGN = 'design', 'Design'
        DEVELOPMENT = 'development', 'Development'
        TESTING = 'testing', 'Testing'
        DELIVERED = 'delivered', 'Delivered'

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='project_requests',
    )
    reference_number = models.CharField(max_length=30, unique=True, editable=False)
    title = models.CharField(max_length=180, blank=True)
    customer_name = models.CharField(max_length=120)
    email = models.EmailField()
    phone = models.CharField(max_length=30)
    organization = models.CharField(max_length=160, blank=True)
    project_type = models.CharField(max_length=100)
    description = models.TextField()
    required_features = models.TextField(blank=True)
    budget_estimate = models.CharField(max_length=100)
    preferred_timeline = models.CharField(max_length=100)
    reference_attachment = models.FileField(
        upload_to='project-requests/',
        blank=True,
        storage=PrivateProjectUpdateStorage(),
        validators=(
            FileExtensionValidator(('pdf', 'doc', 'docx', 'jpg', 'jpeg', 'png')),
            validate_project_attachment,
        ),
    )
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.SUBMITTED,
    )
    stage = models.CharField(
        max_length=20,
        choices=Stage.choices,
        default=Stage.REQUESTED,
    )
    progress_percent = models.PositiveSmallIntegerField(
        default=0,
        validators=(MinValueValidator(0), MaxValueValidator(100)),
    )
    auto_progress_from_milestones = models.BooleanField(default=True)
    staging_url = models.URLField(blank=True)
    related_order = models.ForeignKey(
        'orders.Order',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='project_requests',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']
        constraints = [
            models.CheckConstraint(
                condition=Q(progress_percent__gte=0) & Q(progress_percent__lte=100),
                name='project_progress_percent_valid',
            ),
        ]

    def save(self, *args, **kwargs):
        if not self.title:
            self.title = self.project_type or 'Project request'
            update_fields = kwargs.get('update_fields')
            if update_fields is not None:
                kwargs['update_fields'] = set(update_fields) | {'title'}
        if not self.reference_number:
            today = timezone.localdate().strftime('%Y%m%d')
            self.reference_number = f'NEX-{today}-{uuid.uuid4().hex[:13].upper()}'
        super().save(*args, **kwargs)

    def clean(self):
        super().clean()
        if self.related_order_id and (
            not self.user_id or self.related_order.user_id != self.user_id
        ):
            raise ValidationError({
                'related_order': 'The linked order must belong to this project client.',
            })
        if self.staging_url:
            if urlsplit(self.staging_url).scheme not in {'http', 'https'}:
                raise ValidationError({
                    'staging_url': 'The preview link must use HTTP or HTTPS.',
                })

    def calculate_progress_percent(self):
        total = self.milestones.count()
        if not total:
            return 0
        completed = self.milestones.filter(is_done=True).count()
        return round(completed * 100 / total)

    def sync_progress_from_milestones(self):
        if not self.auto_progress_from_milestones:
            return
        progress = self.calculate_progress_percent()
        if progress == self.progress_percent:
            return
        updated_at = timezone.now()
        type(self).objects.filter(pk=self.pk).update(
            progress_percent=progress,
            updated_at=updated_at,
        )
        self.progress_percent = progress
        self.updated_at = updated_at

    def __str__(self):
        return f'{self.reference_number} - {self.title or self.customer_name}'


class ProjectUpdate(models.Model):
    class Kind(models.TextChoices):
        STATUS = 'status', 'Status change'
        UPDATE = 'update', 'Project update'

    project = models.ForeignKey(
        ProjectRequest,
        on_delete=models.CASCADE,
        related_name='updates',
    )
    kind = models.CharField(
        max_length=10,
        choices=Kind.choices,
        default=Kind.UPDATE,
    )
    message = models.TextField()
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='authored_project_updates',
    )
    image = models.ImageField(
        upload_to='project-updates/',
        blank=True,
        storage=PrivateProjectUpdateStorage(),
        validators=(
            FileExtensionValidator(('jpg', 'jpeg', 'png', 'webp')),
            validate_project_update_image,
        ),
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-pk']

    def __str__(self):
        return f'{self.project.reference_number} update at {self.created_at:%Y-%m-%d %H:%M}'


class ProjectMilestone(models.Model):
    project = models.ForeignKey(
        ProjectRequest,
        on_delete=models.CASCADE,
        related_name='milestones',
    )
    title = models.CharField(max_length=160)
    due_date = models.DateField(blank=True, null=True)
    is_done = models.BooleanField(default=False)
    completed_at = models.DateTimeField(blank=True, null=True)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ['order', 'due_date', 'pk']

    def save(self, *args, **kwargs):
        completed_at = self.completed_at
        if self.is_done and self.completed_at is None:
            self.completed_at = timezone.now()
        elif not self.is_done:
            self.completed_at = None
        update_fields = kwargs.get('update_fields')
        if update_fields is not None and completed_at != self.completed_at:
            kwargs['update_fields'] = set(update_fields) | {'completed_at'}
        super().save(*args, **kwargs)
        ProjectRequest.objects.get(pk=self.project_id).sync_progress_from_milestones()

    def delete(self, *args, **kwargs):
        project_id = self.project_id
        result = super().delete(*args, **kwargs)
        ProjectRequest.objects.get(pk=project_id).sync_progress_from_milestones()
        return result

    def __str__(self):
        return f'{self.project.reference_number} - {self.title}'


class ProjectComment(models.Model):
    project = models.ForeignKey(
        ProjectRequest,
        on_delete=models.CASCADE,
        related_name='comments',
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='project_comments',
    )
    update = models.ForeignKey(
        ProjectUpdate,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='comments',
    )
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', '-pk']

    def clean(self):
        super().clean()
        if self.update_id and self.project_id and self.update.project_id != self.project_id:
            raise ValidationError({
                'update': 'The selected update must belong to this project.',
            })

    def __str__(self):
        return f'Comment on {self.project.reference_number} by {self.user}'
