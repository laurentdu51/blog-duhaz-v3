"""Service d'images du blog.

Deux vues :

* ``media``      : sert les fichiers de ``MEDIA_ROOT`` avec des en-têtes de cache
                   longue durée (les fichiers sont immuables, leur nom change à
                   chaque upload).
* ``thumbnail``  : redimensionne une image à la volée, la convertit en WebP et
                   met le résultat en cache disque. Le nom du fichier généré
                   contient la date de modification de la source, ce qui rend le
                   cache auto-invalidant.

Les tailles autorisées sont volontairement limitées à une liste blanche pour
éviter qu'un visiteur puisse demander 10 000 variantes d'une même image.
"""

from __future__ import annotations

import hashlib
import os
import re
import tempfile
import threading
from pathlib import Path
from urllib.parse import quote

from django.conf import settings
from django.core.exceptions import SuspiciousFileOperation
from django.http import FileResponse, Http404
from django.utils._os import safe_join
from django.views.static import serve

#: Largeurs générées (en pixels). 280 = affichage desktop, 560 = retina,
#: 840 = tablette plein écran, 1120 = grande image d'article.
ALLOWED_WIDTHS = frozenset({280, 560, 840, 1120})

#: Qualité WebP. 82 est un bon compromis poids/qualité pour des photos.
WEBP_QUALITY = 82

#: Durée de cache des médias : 30 jours (nom de fichier unique par upload).
MEDIA_MAX_AGE = 60 * 60 * 24 * 30

#: Durée de cache des vignettes : 1 an (le nom contient la mtime de la source).
THUMB_MAX_AGE = 60 * 60 * 24 * 365

#: Extrait le chemin relatif depuis une URL de média complète.
_MEDIA_RE = re.compile(r"/media/(.+)$")

_thumb_root_lock = threading.Lock()
_thumb_root_value: Path | None = None
_thumb_root_resolved = False


def media_path(url: str | None) -> str | None:
    """Renvoie ``uploads/photo.png`` depuis ``.../media/uploads/photo.png``."""
    if not url:
        return None
    match = _MEDIA_RE.search(str(url))
    return match.group(1) if match else None


def thumb_url(width: int, path: str) -> str:
    """Construit l'URL d'une vignette sans ré-encoder un chemin déjà encodé."""
    return f"/thumbs/{int(width)}/{quote(path, safe='/%')}"


def thumb_root() -> Path | None:
    """Répertoire de cache des vignettes, ou ``None`` si aucun n'est inscriptible.

    On privilégie le volume média (persistant) et on retombe sur le disque local
    du conteneur si la racine du volume NFS n'est pas inscriptible.
    """
    global _thumb_root_value, _thumb_root_resolved

    with _thumb_root_lock:
        if _thumb_root_resolved:
            return _thumb_root_value

        candidates = (
            Path(settings.MEDIA_ROOT) / ".thumbs",
            Path(tempfile.gettempdir()) / "blog-thumbs",
        )
        for candidate in candidates:
            try:
                candidate.mkdir(parents=True, exist_ok=True)
                probe = candidate / ".write-test"
                probe.touch()
                probe.unlink()
            except OSError:
                continue
            _thumb_root_value = candidate
            break

        _thumb_root_resolved = True
        return _thumb_root_value


def _media_file(path: str) -> Path:
    """Résout ``path`` dans ``MEDIA_ROOT`` en bloquant les traversées."""
    try:
        resolved = Path(safe_join(str(settings.MEDIA_ROOT), path))
    except (SuspiciousFileOperation, ValueError):
        raise Http404("Chemin invalide")
    if not resolved.is_file():
        raise Http404("Média introuvable")
    return resolved


def thumb_target(path: str, width: int, source: Path | None = None) -> Path:
    """Chemin de cache d'une vignette, unique par version de la source."""
    root = thumb_root()
    if root is None:
        raise RuntimeError("Aucun répertoire de cache inscriptible pour les vignettes")

    if source is None:
        source = _media_file(path)

    # Le nom dépend de la mtime : si l'image est remplacée, un nouveau fichier
    # est généré et l'ancien devient orphelin (nettoyable sans risque).
    stamp = source.stat().st_mtime_ns
    digest = hashlib.sha1(f"{path}:{width}:{stamp}".encode()).hexdigest()[:20]
    return root / str(width) / f"{digest}.webp"


def media(request, path: str):
    """Sert un fichier de ``MEDIA_ROOT`` avec un cache navigateur long."""
    _media_file(path)  # valide le chemin et renvoie 404 si absent
    response = serve(request, path, document_root=settings.MEDIA_ROOT)
    response["Cache-Control"] = f"public, max-age={MEDIA_MAX_AGE}"
    return response


def thumbnail(request, width: str, path: str):
    """Sert ``path`` redimensionné à ``width`` px, en WebP, avec cache disque."""
    try:
        width_int = int(width)
    except (TypeError, ValueError):
        raise Http404("Largeur invalide")

    if width_int not in ALLOWED_WIDTHS:
        raise Http404("Largeur non autorisée")

    source = _media_file(path)

    try:
        target = thumb_target(path, width_int, source)
        if not target.is_file():
            _render(source, target, width_int)
    except Exception:
        # Pas de Pillow, disque plein, image corrompue… : on dégrade proprement
        # en servant l'original plutôt qu'une image cassée.
        return media(request, path)

    response = FileResponse(open(target, "rb"), content_type="image/webp")
    response["Cache-Control"] = f"public, max-age={THUMB_MAX_AGE}, immutable"
    return response


def _render(source: Path, target: Path, width: int) -> None:
    """Génère la vignette WebP ``target`` à partir de ``source``."""
    from PIL import Image, ImageOps

    with Image.open(source) as img:
        img = ImageOps.exif_transpose(img)

        if getattr(img, "is_animated", False):
            img.seek(0)

        has_alpha = "A" in img.getbands() or img.mode == "P"
        img = img.convert("RGBA" if has_alpha else "RGB")

        # On ne fait jamais d'upscale : une petite image reste petite.
        if img.width > width:
            height = max(1, round(img.height * width / img.width))
            img = img.resize((width, height), Image.Resampling.LANCZOS)

        target.parent.mkdir(parents=True, exist_ok=True)
        # Nom unique par process : plusieurs workers gunicorn (ou warm_thumbs en
        # tâche de fond) peuvent générer la même vignette en parallèle.
        tmp = target.with_name(f"{target.name}.{os.getpid()}.tmp")
        try:
            img.save(tmp, "WEBP", quality=WEBP_QUALITY, method=4)
            os.replace(tmp, target)
        finally:
            if tmp.exists():
                tmp.unlink()
