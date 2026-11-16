"""Préchauffe le cache des vignettes d'articles.

Les vignettes sont normalement générées à la volée au premier accès. Ce
préchauffage évite qu'un visiteur (ou Googlebot) paie le coût du premier
redimensionnement, qui peut prendre plusieurs secondes sur les grosses images.

Commande idempotente : les vignettes déjà présentes ne sont pas régénérées.

    python manage.py warm_thumbs
"""

from __future__ import annotations

from django.core.management.base import BaseCommand

from blog.models import Blog
from core.images import (
    ALLOWED_WIDTHS,
    _media_file,
    _render,
    media_path,
    thumb_target,
)

#: Largeurs utiles pour le listing et l'en-tête d'article.
WARM_WIDTHS = (280, 560, 840)


class Command(BaseCommand):
    help = "Génère les vignettes WebP des miniatures d'articles."

    def add_arguments(self, parser):
        parser.add_argument(
            "--widths",
            default=",".join(str(w) for w in WARM_WIDTHS),
            help="Largeurs à générer, séparées par des virgules.",
        )

    def handle(self, *args, **options):
        try:
            widths = [int(w) for w in options["widths"].split(",") if w.strip()]
        except ValueError:
            self.stderr.write(self.style.ERROR("Largeurs invalides."))
            return

        unknown = [w for w in widths if w not in ALLOWED_WIDTHS]
        if unknown:
            self.stderr.write(
                self.style.ERROR(f"Largeurs non autorisées : {unknown} (voir ALLOWED_WIDTHS)")
            )
            return

        urls = (
            Blog.objects.exclude(b_description_img="")
            .values_list("b_description_img", flat=True)
            .distinct()
        )

        generated = skipped = failed = 0
        for url in urls:
            path = media_path(url)
            if not path:
                skipped += 1
                continue
            try:
                source = _media_file(path)
            except Exception:
                skipped += 1
                continue

            for width in widths:
                target = thumb_target(path, width, source)
                if target.is_file():
                    skipped += 1
                    continue
                try:
                    _render(source, target, width)
                    generated += 1
                except Exception as exc:  # image corrompue, disque plein…
                    failed += 1
                    self.stderr.write(f"ECHEC {path} ({width}px) : {exc}")

        self.stdout.write(
            self.style.SUCCESS(
                f"Vignettes générées : {generated} | déjà présentes ou ignorées : {skipped}"
                + (f" | échecs : {failed}" if failed else "")
            )
        )
