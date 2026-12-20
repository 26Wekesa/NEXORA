import base64
import smtplib
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.contrib import admin
from django.contrib.auth.models import User
from django.core import mail
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.test import RequestFactory
from django.urls import reverse

from .admin import ProjectRequestAdmin
from .models import ProjectComment, ProjectMilestone, ProjectRequest, ProjectUpdate
from .validators import MAX_PROJECT_UPDATE_IMAGE_SIZE, validate_project_update_image


class ProjectRequestTests(TestCase):
    def test_project_request_page_is_available(self):
        response = self.client.get(reverse('projects:request_project'))
        self.assertEqual(response.status_code, 200)

    def test_project_request_rejects_unapproved_attachment_type(self):
        response = self.client.post(
            reverse('projects:request_project'),
            {
                'customer_name': 'Test Customer',
                'email': 'customer@example.com',
                'phone': '+254700000000',
                'project_type': 'Corporate website',
                'description': 'Build a secure public website.',
                'budget_estimate': 'KES 100,000',
                'preferred_timeline': '8 weeks',
                'reference_attachment': SimpleUploadedFile(
                    'payload.html',
                    b'<script>alert(1)</script>',
                    content_type='text/html',
                ),
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(ProjectRequest.objects.exists())

    def test_valid_project_request_creates_reference(self):
        response = self.client.post(reverse('projects:request_project'), {
            'customer_name': 'Test Customer',
            'email': 'customer@example.com',
            'phone': '+254700000000',
            'organization': 'Example Org',
            'project_type': 'Corporate website',
            'description': 'Build a secure public website.',
            'required_features': 'Contact form and CMS',
            'budget_estimate': 'KES 100,000',
            'preferred_timeline': '8 weeks',
        })

        self.assertEqual(response.status_code, 302)
        self.assertEqual(ProjectRequest.objects.count(), 1)
        self.assertTrue(ProjectRequest.objects.get().reference_number.startswith('NEX-'))
        update = ProjectUpdate.objects.get()
        self.assertIn('contact you using the details provided', update.message)

    def test_authenticated_request_is_linked_and_opens_project_tracking(self):
        user = User.objects.create_user(
            username='customer',
            email='customer@example.com',
            password='test-password',
        )
        self.client.force_login(user)

        response = self.client.post(reverse('projects:request_project'), {
            'customer_name': 'Test Customer',
            'email': 'customer@example.com',
            'phone': '+254700000000',
            'organization': 'Example Org',
            'project_type': 'Corporate website',
            'description': 'Build a secure public website.',
            'required_features': 'Contact form and CMS',
            'budget_estimate': 'KES 100,000',
            'preferred_timeline': '8 weeks',
        })

        project = ProjectRequest.objects.get()
        self.assertEqual(project.user, user)
        self.assertRedirects(
            response,
            reverse('projects:project_detail', args=[project.reference_number]),
        )
        project_page = self.client.get(response.url)
        self.assertContains(project_page, 'We received your project request.')
        self.assertContains(project_page, 'client-workspace-shell')
        self.assertContains(project_page, 'client-workspace-sidebar')
        self.assertContains(project_page, 'client-workspace-topbar')
        self.assertContains(project_page, 'data-dashboard-theme="dark"')
        self.assertContains(project_page, 'Search projects')
        self.assertContains(project_page, 'data-dashboard-theme-toggle')
        self.assertContains(project_page, 'Log out')
        self.assertContains(project_page, 'Request another project')

    def test_project_list_requires_login(self):
        response = self.client.get(reverse('projects:my_projects'))

        self.assertRedirects(
            response,
            f'{reverse("accounts:login")}?next={reverse("projects:my_projects")}',
        )

    def test_customer_sees_only_their_own_project_requests(self):
        owner = User.objects.create_user(username='owner', password='test-password')
        other_user = User.objects.create_user(username='other', password='test-password')
        own_request = self.create_request(owner, 'OWN-REFERENCE')
        other_request = self.create_request(other_user, 'OTHER-REFERENCE')
        self.client.force_login(owner)

        response = self.client.get(reverse('projects:my_projects'))

        self.assertContains(response, own_request.reference_number)
        self.assertNotContains(response, other_request.reference_number)
        self.assertContains(response, 'client-workspace-shell')
        self.assertContains(response, 'client-workspace-page')
        self.assertContains(response, 'Log out')

    def test_project_search_only_returns_matching_projects_for_current_customer(self):
        owner = User.objects.create_user(username='owner', password='test-password')
        other_user = User.objects.create_user(username='other', password='test-password')
        own_request = self.create_request(owner, 'OWN-TENANT-REFERENCE')
        own_request.title = 'Tenant management platform'
        own_request.save()
        other_request = self.create_request(other_user, 'OTHER-TENANT-REFERENCE')
        other_request.title = 'Tenant management platform'
        other_request.save()
        self.client.force_login(owner)

        response = self.client.get(
            reverse('projects:my_projects'),
            {'q': 'Tenant management'},
        )

        self.assertContains(response, own_request.reference_number)
        self.assertNotContains(response, other_request.reference_number)
        self.assertEqual(response.context['search_query'], 'Tenant management')

    def test_customer_cannot_open_another_customers_project(self):
        owner = User.objects.create_user(username='owner', password='test-password')
        other_user = User.objects.create_user(username='other', password='test-password')
        project = self.create_request(other_user, 'PRIVATE-REFERENCE')
        self.client.force_login(owner)

        response = self.client.get(
            reverse('projects:project_detail', args=[project.reference_number]),
        )

        self.assertEqual(response.status_code, 404)

    def test_project_detail_shows_status_and_customer_updates(self):
        owner = User.objects.create_user(username='owner', password='test-password')
        project = self.create_request(owner, 'TRACKED-REFERENCE')
        project.status = ProjectRequest.Status.IN_PROGRESS
        project.save()
        ProjectUpdate.objects.create(
            project=project,
            message='Development has started.',
        )
        self.client.force_login(owner)

        response = self.client.get(
            reverse('projects:project_detail', args=[project.reference_number]),
        )

        self.assertContains(response, 'In progress')
        self.assertContains(response, 'Development has started.')
        self.assertContains(response, 'Project progress')
        self.assertContains(response, '0% complete')

    def test_client_can_comment_only_on_their_own_project(self):
        owner = User.objects.create_user(username='owner', password='test-password')
        other_user = User.objects.create_user(username='other', password='test-password')
        project = self.create_request(owner, 'COMMENT-REFERENCE')
        other_project = self.create_request(other_user, 'OTHER-COMMENT-REFERENCE')
        other_update = ProjectUpdate.objects.create(
            project=other_project,
            message='Private update.',
        )
        self.client.force_login(owner)

        response = self.client.post(
            reverse('projects:project_detail', args=[project.reference_number]),
            {'message': 'Please share an update.', 'update': other_update.pk},
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(ProjectComment.objects.filter(project=project).exists())
        self.assertEqual(
            self.client.post(
                reverse('projects:project_detail', args=[project.reference_number]),
                {'message': 'Please share an update.', 'update': ''},
            ).status_code,
            302,
        )
        comment = ProjectComment.objects.get(project=project)
        self.assertEqual(comment.user, owner)

    def test_milestones_set_completion_time_and_calculate_progress(self):
        project = self.create_request(None, 'MILESTONE-REFERENCE')
        first = ProjectMilestone.objects.create(project=project, title='Design')
        second = ProjectMilestone.objects.create(
            project=project,
            title='Development',
            is_done=True,
        )

        project.refresh_from_db()
        self.assertEqual(project.progress_percent, 50)
        self.assertIsNotNone(second.completed_at)

        first.is_done = True
        first.save()
        project.refresh_from_db()
        self.assertEqual(project.progress_percent, 100)
        self.assertIsNotNone(first.completed_at)

        second.is_done = False
        second.save()
        project.refresh_from_db()
        self.assertEqual(project.progress_percent, 50)
        self.assertIsNone(second.completed_at)

        project.auto_progress_from_milestones = False
        project.progress_percent = 73
        project.save(update_fields=('auto_progress_from_milestones', 'progress_percent'))
        ProjectMilestone.objects.create(project=project, title='Launch')
        project.refresh_from_db()
        self.assertEqual(project.progress_percent, 73)

    def test_staff_can_update_project_progress_and_post_client_update(self):
        owner = User.objects.create_user(
            username='owner',
            email='owner@example.com',
            password='test-password',
        )
        staff_user = User.objects.create_user(
            username='staff',
            password='test-password',
            is_staff=True,
            is_superuser=True,
        )
        project = self.create_request(owner, 'STAFF-PROGRESS-REFERENCE')
        self.client.force_login(staff_user)

        response = self.client.post(
            reverse('core:staff_project_detail', args=[project.reference_number]),
            {
                'status': ProjectRequest.Status.APPROVED,
                'stage': ProjectRequest.Stage.DEVELOPMENT,
                'progress_percent': 60,
                'auto_progress_from_milestones': 'on',
                'staging_url': 'https://preview.example.com/project',
                'update_message': 'Development is underway.',
            },
        )

        self.assertRedirects(
            response,
            reverse('core:staff_project_detail', args=[project.reference_number]),
        )
        project.refresh_from_db()
        self.assertEqual(project.stage, ProjectRequest.Stage.DEVELOPMENT)
        self.assertEqual(project.progress_percent, 60)
        self.assertEqual(project.staging_url, 'https://preview.example.com/project')
        self.assertTrue(ProjectUpdate.objects.filter(
            project=project,
            author=staff_user,
            kind=ProjectUpdate.Kind.UPDATE,
            message='Development is underway.',
        ).exists())

    @override_settings(
        EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
        SITE_URL='https://nexora.example/',
    )
    def test_stage_changes_and_staff_updates_email_the_project_client(self):
        owner = User.objects.create_user(
            username='owner',
            email='owner@example.com',
            password='test-password',
        )
        staff_user = User.objects.create_user(
            username='staff',
            password='test-password',
            is_staff=True,
        )
        project = self.create_request(owner, 'EMAIL-REFERENCE')

        with self.captureOnCommitCallbacks(execute=True):
            project.stage = ProjectRequest.Stage.DESIGN
            project.save()

        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('Project stage updated', mail.outbox[0].subject)
        self.assertIn(
            f'https://nexora.example{reverse("projects:project_detail", args=[project.reference_number])}',
            mail.outbox[0].body,
        )

        with self.captureOnCommitCallbacks(execute=True):
            ProjectUpdate.objects.create(
                project=project,
                author=staff_user,
                message='The first design is ready.',
            )

        self.assertEqual(len(mail.outbox), 2)
        self.assertIn('The first design is ready.', mail.outbox[1].body)

    @patch('apps.projects.signals.send_mail', side_effect=smtplib.SMTPException('mail unavailable'))
    def test_project_mail_failure_does_not_fail_saved_stage_change(self, send_mail_mock):
        owner = User.objects.create_user(
            username='owner',
            email='owner@example.com',
            password='test-password',
        )
        project = self.create_request(owner, 'MAIL-FAILURE-REFERENCE')

        with self.assertLogs('apps.projects.signals', level='ERROR'):
            with self.captureOnCommitCallbacks(execute=True):
                project.stage = ProjectRequest.Stage.DESIGN
                project.save()

        self.assertTrue(
            ProjectRequest.objects.filter(
                pk=project.pk,
                stage=ProjectRequest.Stage.DESIGN,
            ).exists(),
        )
        send_mail_mock.assert_called_once()

    def test_project_update_screenshot_size_is_limited(self):
        oversized_image = SimpleUploadedFile(
            'screenshot.png',
            b'x' * (MAX_PROJECT_UPDATE_IMAGE_SIZE + 1),
            content_type='image/png',
        )

        with self.assertRaises(ValidationError):
            validate_project_update_image(oversized_image)

    def test_only_project_owner_or_staff_can_view_update_screenshot(self):
        owner = User.objects.create_user(username='owner', password='test-password')
        other_user = User.objects.create_user(username='other', password='test-password')
        project = self.create_request(owner, 'IMAGE-REFERENCE')
        update = ProjectUpdate.objects.create(project=project, message='Screenshot.')
        image_bytes = base64.b64decode(
            'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/lfsAAAAASUVORK5CYII='
        )

        with TemporaryDirectory() as media_root:
            image_storage = ProjectUpdate._meta.get_field('image').storage
            previous_location = image_storage._location
            previous_cached_location = image_storage.__dict__.pop('location', None)
            image_storage._location = media_root
            try:
                update.image.save('screenshot.png', ContentFile(image_bytes))
                with self.assertRaises(ValueError):
                    update.image.url

                self.client.force_login(owner)
                response = self.client.get(
                    reverse('projects:update_image', args=[update.pk]),
                )
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response['Content-Type'], 'image/png')
                self.assertEqual(b''.join(response.streaming_content), image_bytes)
                response.close()

                staff_user = User.objects.create_user(
                    username='image-staff',
                    password='test-password',
                    is_staff=True,
                    is_superuser=True,
                )
                self.client.force_login(staff_user)
                response = self.client.get(
                    reverse('projects:update_image', args=[update.pk]),
                )
                self.assertEqual(response.status_code, 200)
                b''.join(response.streaming_content)
                response.close()

                self.client.force_login(other_user)
                response = self.client.get(
                    reverse('projects:update_image', args=[update.pk]),
                )
                self.assertEqual(response.status_code, 404)
            finally:
                image_storage._location = previous_location
                image_storage.__dict__.pop('location', None)
                if previous_cached_location is not None:
                    image_storage.__dict__['location'] = previous_cached_location

    def test_staff_status_change_is_recorded_in_customer_timeline(self):
        project = self.create_request(None, 'STATUS-REFERENCE')
        staff_user = User.objects.create_user(
            username='staff',
            password='test-password',
            is_staff=True,
            is_superuser=True,
        )
        request = RequestFactory().post('/admin/')
        request.user = staff_user
        project.status = ProjectRequest.Status.REVIEWING

        ProjectRequestAdmin(ProjectRequest, admin.site).save_model(
            request,
            project,
            form=None,
            change=True,
        )

        update = ProjectUpdate.objects.get(project=project)
        self.assertEqual(update.kind, ProjectUpdate.Kind.STATUS)
        self.assertEqual(update.author, staff_user)
        self.assertIn('Submitted to Under review', update.message)

    def test_staff_can_open_project_management_admin(self):
        project = self.create_request(None, 'ADMIN-REFERENCE')
        staff_user = User.objects.create_user(
            username='administrator',
            password='test-password',
            is_staff=True,
            is_superuser=True,
        )
        self.client.force_login(staff_user)

        response = self.client.get(
            reverse('admin:projects_projectrequest_change', args=[project.pk]),
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Status')
        self.assertContains(response, 'Stage')
        self.assertContains(response, 'Project milestones')
        self.assertContains(response, 'Project updates')

    @staticmethod
    def create_request(user, reference_number):
        customer_name = user.username if user else 'Guest customer'
        email = f'{user.username}@example.com' if user else 'guest@example.com'
        return ProjectRequest.objects.create(
            user=user,
            reference_number=reference_number,
            customer_name=customer_name,
            email=email,
            phone='+254700000000',
            project_type='Corporate website',
            description='Build a secure public website.',
            budget_estimate='KES 100,000',
            preferred_timeline='8 weeks',
        )
