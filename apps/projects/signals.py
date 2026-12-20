import logging
import smtplib

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver
from django.urls import reverse

from .models import ProjectRequest, ProjectUpdate

logger = logging.getLogger(__name__)


def _send_project_email(project, subject, message):
    if not project.user_id or not project.user.email:
        return
    project_url = (
        f'{settings.SITE_URL.rstrip("/")}'
        f'{reverse("projects:project_detail", args=[project.reference_number])}'
    )
    try:
        sent_count = send_mail(
            subject,
            f'{message}\n\nView your project: {project_url}',
            settings.DEFAULT_FROM_EMAIL,
            [project.user.email],
            fail_silently=False,
        )
        if sent_count != 1:
            logger.error(
                'Email backend did not send a project notification for project %s.',
                project.pk,
            )
    except (OSError, smtplib.SMTPException):
        logger.exception(
            'Could not send project notification for project %s.',
            project.pk,
        )


@receiver(pre_save, sender=ProjectRequest)
def capture_previous_project_stage(sender, instance, **kwargs):
    if instance.pk:
        instance._previous_stage = (
            sender.objects.filter(pk=instance.pk)
            .values_list('stage', flat=True)
            .first()
        )
    else:
        instance._previous_stage = None


@receiver(post_save, sender=ProjectRequest)
def notify_client_of_stage_change(sender, instance, created, update_fields=None, **kwargs):
    if created or not instance.user_id:
        return
    if update_fields is not None and 'stage' not in update_fields:
        return
    previous_stage = getattr(instance, '_previous_stage', None)
    if previous_stage == instance.stage:
        return
    stage_label = instance.get_stage_display()
    transaction.on_commit(lambda: _send_project_email(
        instance,
        f'Project stage updated: {instance.title}',
        f'Your project has moved to the {stage_label} stage.',
    ))


@receiver(post_save, sender=ProjectUpdate)
def notify_client_of_project_update(sender, instance, created, **kwargs):
    if not created or instance.kind != ProjectUpdate.Kind.UPDATE:
        return
    if not instance.author_id or not instance.author.is_staff:
        return
    transaction.on_commit(lambda: _send_project_email(
        instance.project,
        f'New update for your project: {instance.project.title}',
        instance.message,
    ))
