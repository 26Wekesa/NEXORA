from django.urls import path

from .views import (
    my_projects,
    project_detail,
    project_reference_attachment,
    project_update_image,
    request_project,
)

app_name = 'projects'

urlpatterns = [
    path('request/', request_project, name='request_project'),
    path('my/', my_projects, name='my_projects'),
    path('updates/<int:update_id>/image/', project_update_image, name='update_image'),
    path('attachments/<int:project_id>/', project_reference_attachment, name='attachment'),
    path('<str:reference_number>/', project_detail, name='project_detail'),
]
