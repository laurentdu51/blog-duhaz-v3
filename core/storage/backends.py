from django.core.files.storage import FileSystemStorage
from django.conf import settings
import os

ALLOWED_UPLOAD_EXTENSIONS = {
    '.pdf', '.doc', '.docx', '.xls', '.xlsx', '.ppt', '.pptx',
    '.txt', '.csv', '.rtf', '.odt', '.ods', '.odp',
    '.jpg', '.jpeg', '.png', '.gif', '.webp', '.svg',
    '.mp3', '.mp4', '.webm', '.ogg',
    '.zip', '.tar', '.gz',
}

MAX_UPLOAD_SIZE_MB = 25


class UploadStorage(FileSystemStorage):
    """Stocke les fichiers uploadés dans MEDIA_ROOT/uploads/ avec validation."""

    def __init__(self, *args, **kwargs):
        kwargs['location'] = os.path.join(settings.MEDIA_ROOT, 'uploads')
        kwargs['base_url'] = settings.MEDIA_URL + 'uploads/'
        super().__init__(*args, **kwargs)

    def _save(self, name, content):
        ext = os.path.splitext(name)[1].lower()
        if ext not in ALLOWED_UPLOAD_EXTENSIONS:
            from django.core.exceptions import ValidationError
            raise ValidationError(
                f"Type de fichier non autorisé : {ext}. "
                f"Extensions acceptées : {', '.join(sorted(ALLOWED_UPLOAD_EXTENSIONS))}"
            )
        if hasattr(content, 'size') and content.size > MAX_UPLOAD_SIZE_MB * 1024 * 1024:
            from django.core.exceptions import ValidationError
            raise ValidationError(
                f"Le fichier dépasse la taille maximale de {MAX_UPLOAD_SIZE_MB} Mo."
            )
        return super()._save(name, content)
