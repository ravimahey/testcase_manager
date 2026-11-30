"""File upload validation utilities."""

import os
from django.conf import settings
from django.core.exceptions import ValidationError

ALLOWED_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}
ALLOWED_ATTACHMENT_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp",
    ".pdf", ".txt", ".log", ".json", ".csv", ".xml", ".zip", ".mp4", ".webm",
}


def validate_image_file(file_obj, max_mb=2):
    """Validate uploaded image files (e.g., organization logo)."""
    if not file_obj:
        return
    ext = os.path.splitext(file_obj.name)[1].lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise ValidationError(
            f"Unsupported image format '{ext}'. Allowed: {', '.join(sorted(ALLOWED_IMAGE_EXTENSIONS))}."
        )
    max_bytes = max_mb * 1024 * 1024
    if file_obj.size > max_bytes:
        raise ValidationError(f"Image file size must not exceed {max_mb} MB.")


def validate_attachment_file(file_obj):
    """Validate evidence/defect attachment uploads against size and extension limits."""
    if not file_obj:
        return
    ext = os.path.splitext(file_obj.name)[1].lower()
    if ext not in ALLOWED_ATTACHMENT_EXTENSIONS:
        raise ValidationError(
            f"Unsupported file type '{ext}'. Allowed: {', '.join(sorted(ALLOWED_ATTACHMENT_EXTENSIONS))}."
        )
    if file_obj.size > settings.MAX_UPLOAD_SIZE_BYTES:
        raise ValidationError(
            f"File size ({file_obj.size // (1024 * 1024)} MB) exceeds the {settings.MAX_UPLOAD_SIZE_MB} MB limit."
        )
