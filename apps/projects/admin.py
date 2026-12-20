from django.contrib import admin
from django import forms
from django.db import models

from .models import ProjectComment, ProjectMilestone, ProjectRequest, ProjectUpdate


class ProjectMilestoneInline(admin.TabularInline):
    model = ProjectMilestone
    fields = ('title', 'due_date', 'is_done', 'completed_at', 'order')
    readonly_fields = ('completed_at',)
    extra = 1


class ProjectUpdateInline(admin.TabularInline):
    model = ProjectUpdate
    fields = ('kind', 'message', 'image', 'created_at', 'author')
    readonly_fields = ('created_at', 'author')
    extra = 1
    can_delete = False


class ProjectCommentInline(admin.TabularInline):
    model = ProjectComment
    fields = ('user', 'update', 'message', 'created_at')
    readonly_fields = ('created_at',)
    extra = 0


@admin.register(ProjectRequest)
class ProjectRequestAdmin(admin.ModelAdmin):
    list_display = (
        'reference_number',
        'title',
        'customer_name',
        'project_type',
        'status',
        'stage',
        'progress_percent',
        'created_at',
        'updated_at',
    )
    list_filter = ('stage', 'user', 'status', 'project_type', 'created_at')
    search_fields = (
        'reference_number',
        'title',
        'customer_name',
        'email',
        'organization',
        'user__first_name',
        'user__last_name',
        'user__email',
    )
    readonly_fields = ('reference_number', 'created_at', 'updated_at')
    formfield_overrides = {
        models.FileField: {'widget': forms.FileInput},
    }
    list_select_related = ('user', 'related_order')
    inlines = (ProjectMilestoneInline, ProjectUpdateInline, ProjectCommentInline)

    def save_model(self, request, obj, form, change):
        previous_status = None
        previous_stage = None
        if change:
            previous = ProjectRequest.objects.only('status', 'stage').get(pk=obj.pk)
            previous_status = previous.status
            previous_stage = previous.stage

        super().save_model(request, obj, form, change)

        changes = []
        if previous_status and previous_status != obj.status:
            changes.append(
                f'Status changed from {ProjectRequest.Status(previous_status).label} '
                f'to {obj.get_status_display()}.'
            )
        if previous_stage and previous_stage != obj.stage:
            changes.append(
                f'Project stage changed from {ProjectRequest.Stage(previous_stage).label} '
                f'to {obj.get_stage_display()}.'
            )
        if changes:
            ProjectUpdate.objects.create(
                project=obj,
                kind=ProjectUpdate.Kind.STATUS,
                message=' '.join(changes),
                author=request.user,
            )

    def save_formset(self, request, form, formset, change):
        instances = formset.save(commit=False)
        for deleted_object in formset.deleted_objects:
            deleted_object.delete()
        for instance in instances:
            if not instance.pk:
                if isinstance(instance, ProjectUpdate):
                    instance.author = request.user
            instance.save()
        formset.save_m2m()


@admin.register(ProjectMilestone)
class ProjectMilestoneAdmin(admin.ModelAdmin):
    list_display = ('title', 'project', 'due_date', 'is_done', 'completed_at', 'order')
    list_filter = ('is_done', 'due_date')
    search_fields = ('title', 'project__title', 'project__reference_number')
    list_select_related = ('project',)


@admin.register(ProjectUpdate)
class ProjectUpdateAdmin(admin.ModelAdmin):
    list_display = ('project', 'kind', 'author', 'created_at')
    list_filter = ('kind', 'created_at')
    search_fields = ('project__title', 'project__reference_number', 'message')
    list_select_related = ('project', 'author')
    readonly_fields = ('created_at',)


@admin.register(ProjectComment)
class ProjectCommentAdmin(admin.ModelAdmin):
    list_display = ('project', 'user', 'update', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('project__title', 'project__reference_number', 'user__username', 'message')
    list_select_related = ('project', 'user', 'update')
    readonly_fields = ('created_at',)
