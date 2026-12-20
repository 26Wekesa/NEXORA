import mimetypes
from pathlib import PurePath

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Prefetch, Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render

from .forms import ProjectCommentForm, ProjectRequestForm
from .models import ProjectComment, ProjectRequest, ProjectUpdate


def request_project(request):
    if request.method == 'POST':
        form = ProjectRequestForm(request.POST, request.FILES)
        if form.is_valid():
            with transaction.atomic():
                project_request = form.save(commit=False)
                if request.user.is_authenticated:
                    project_request.user = request.user
                project_request.save()
                ProjectUpdate.objects.create(
                    project=project_request,
                    kind=ProjectUpdate.Kind.UPDATE,
                    message=(
                        'We received your project request. Our team will review '
                        'the details and post updates here.'
                        if request.user.is_authenticated
                        else (
                            'We received your project request. Our team will '
                            'review it and contact you using the details provided.'
                        )
                    ),
                )
            messages.success(
                request,
                f'Your project request was submitted successfully. Reference: {project_request.reference_number}',
            )
            if request.user.is_authenticated:
                return redirect(
                    'projects:project_detail',
                    reference_number=project_request.reference_number,
                )
            return redirect('projects:request_project')
    else:
        initial = {}
        if request.user.is_authenticated:
            profile = getattr(request.user, 'customer_profile', None)
            initial = {
                'customer_name': request.user.get_full_name(),
                'email': request.user.email,
                'phone': profile.phone if profile else '',
                'organization': profile.organization if profile else '',
            }
        form = ProjectRequestForm(initial=initial)

    return render(request, 'projects/request_project.html', {'form': form})


@login_required
def my_projects(request):
    search_query = request.GET.get('q', '').strip()
    project_requests = request.user.project_requests.prefetch_related(
        'milestones',
    ).order_by('-updated_at')
    if search_query:
        project_requests = project_requests.filter(
            Q(title__icontains=search_query)
            | Q(reference_number__icontains=search_query)
            | Q(project_type__icontains=search_query)
        )
    return render(
        request,
        'projects/my_projects.html',
        {
            'project_requests': project_requests,
            'search_query': search_query,
        },
    )


@login_required
def project_detail(request, reference_number):
    project_request = get_object_or_404(
        ProjectRequest.objects.select_related('related_order').prefetch_related(
            'milestones',
            Prefetch(
                'updates',
                queryset=ProjectUpdate.objects.select_related('author'),
            ),
            Prefetch(
                'comments',
                queryset=ProjectComment.objects.select_related('user', 'update'),
            ),
            'related_order__payments',
        ),
        reference_number=reference_number,
        user=request.user,
    )
    if request.method == 'POST':
        comment_form = ProjectCommentForm(request.POST, project=project_request)
        if comment_form.is_valid():
            comment = comment_form.save(commit=False)
            comment.project = project_request
            comment.user = request.user
            comment.save()
            messages.success(request, 'Your comment was added to the project discussion.')
            return redirect(
                'projects:project_detail',
                reference_number=project_request.reference_number,
            )
    else:
        comment_form = ProjectCommentForm(project=project_request)

    linked_order = project_request.related_order
    if linked_order and linked_order.user_id != request.user.pk:
        linked_order = None

    return render(
        request,
        'projects/project_detail.html',
        {
            'project_request': project_request,
            'comment_form': comment_form,
            'stage_choices': ProjectRequest.Stage.choices,
            'current_stage_index': [
                value for value, _ in ProjectRequest.Stage.choices
            ].index(project_request.stage),
            'linked_order': linked_order,
        },
    )


@login_required
def project_update_image(request, update_id):
    update = get_object_or_404(
        ProjectUpdate.objects.select_related('project__user'),
        pk=update_id,
    )
    is_project_staff = (
        request.user.is_superuser
        or request.user.has_perm('projects.view_projectrequest')
        or request.user.has_perm('projects.change_projectrequest')
    )
    if update.project.user_id != request.user.pk and not is_project_staff:
        raise Http404
    if not update.image:
        raise Http404
    content_type, _ = mimetypes.guess_type(update.image.name)
    if content_type not in {'image/jpeg', 'image/png', 'image/webp'}:
        raise Http404
    return FileResponse(
        update.image.open('rb'),
        as_attachment=False,
        filename=PurePath(update.image.name).name,
        content_type=content_type,
    )


@login_required
def project_reference_attachment(request, project_id):
    project = get_object_or_404(
        ProjectRequest.objects.select_related('user'),
        pk=project_id,
    )
    is_project_staff = (
        request.user.is_superuser
        or request.user.has_perm('projects.view_projectrequest')
    )
    if project.user_id != request.user.pk and not is_project_staff:
        raise Http404
    if not project.reference_attachment:
        raise Http404
    content_type = mimetypes.guess_type(project.reference_attachment.name)[0]
    return FileResponse(
        project.reference_attachment.open('rb'),
        as_attachment=True,
        filename=PurePath(project.reference_attachment.name).name,
        content_type=content_type or 'application/octet-stream',
    )
