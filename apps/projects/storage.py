from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.utils.deconstruct import deconstructible


@deconstructible
class PrivateProjectUpdateStorage(FileSystemStorage):
    def __init__(self, location=None):
        location = location or settings.PROJECT_UPDATE_MEDIA_ROOT
        super().__init__(location=location, base_url=None)

    def url(self, name):
        raise ValueError('Project update screenshots are served through the authorized view.')
