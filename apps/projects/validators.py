from django.core.exceptions import ValidationError


MAX_PROJECT_UPDATE_IMAGE_SIZE = 5 * 1024 * 1024


def validate_project_attachment(file):
    if file.size == 0:
        raise ValidationError('The attachment must not be empty.')
    if file.size > MAX_PROJECT_UPDATE_IMAGE_SIZE:
        raise ValidationError('Project attachments must be 5 MB or smaller.')


def validate_project_update_image(image):
    if image.size > MAX_PROJECT_UPDATE_IMAGE_SIZE:
        raise ValidationError('Project screenshots must be 5 MB or smaller.')
