from django.conf import settings
from django.core.files.storage import FileSystemStorage
from django.utils.deconstruct import deconstructible


@deconstructible
class PrivateMediaStorage(FileSystemStorage):
    def __init__(self, location=None):
        location = location or settings.PRIVATE_MEDIA_ROOT
        super().__init__(location=location, base_url=None)

    def url(self, name):
        raise ValueError('Private media files are served through authorized views.')


@deconstructible
class PrivateProjectUpdateStorage(PrivateMediaStorage):
    def __init__(self, location=None):
        super().__init__(location=location or settings.PROJECT_UPDATE_MEDIA_ROOT)
