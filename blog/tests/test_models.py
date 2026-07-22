from django.test import TestCase
from django.db import IntegrityError
from datetime import datetime, timezone
from blog.models import Cat_Blog, Blog


class CatBlogModelTest(TestCase):
    def test_creation_et_slug(self):
        cat = Cat_Blog.objects.create(cb_titre="Django")
        self.assertEqual(cat.cb_titre_slgify, "django")

    def test_unicite_titre(self):
        Cat_Blog.objects.create(cb_titre="Django")
        with self.assertRaises(IntegrityError):
            Cat_Blog.objects.create(cb_titre="Django")

    def test_str(self):
        cat = Cat_Blog.objects.create(cb_titre="Python")
        self.assertEqual(str(cat), "Python")


class BlogModelTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cat = Cat_Blog.objects.create(cb_titre="Django")
        cls.article = Blog.objects.create(
            b_titre="Mon article",
            b_description="Description courte",
            b_contenu="<p>Contenu détaillé</p>",
            b_publier=True,
            b_publdate=datetime(2025, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
        )
        cls.article.b_cat.add(cls.cat)

        cls.brouillon = Blog.objects.create(
            b_titre="Brouillon",
            b_publier=False,
        )

    def test_creation_et_slug(self):
        slug = self.article.b_titre_slugify
        self.assertEqual(slug, "mon-article")

    def test_valeurs_par_defaut(self):
        self.assertEqual(self.article.b_reading, 0)
        self.assertIsNotNone(self.article.b_publdate)

        brouillon_reading = self.brouillon.b_reading
        self.assertEqual(brouillon_reading, 0)

    def test_brouillon_non_publie(self):
        self.assertFalse(self.brouillon.b_publier)
        self.assertIsNone(self.brouillon.b_publdate)

    def test_str(self):
        self.assertEqual(str(self.article), "Mon article")

    def test_relation_m2m_categories(self):
        cats = list(self.article.b_cat.all())
        self.assertEqual(len(cats), 1)
        self.assertEqual(cats[0].cb_titre, "Django")

    def test_ordonnancement(self):
        Blog.objects.create(
            b_titre="Plus récent",
            b_publier=True,
            b_publdate=datetime(2025, 6, 1, 12, 0, 0, tzinfo=timezone.utc),
        )
        articles = Blog.objects.filter(b_publier=True)
        self.assertEqual(articles[0].b_titre, "Plus récent")

    def test_blog_non_publie_exclus(self):
        publies = Blog.objects.filter(b_publier=True)
        self.assertEqual(publies.count(), 1)

    def test_unicite_titre(self):
        with self.assertRaises(IntegrityError):
            Blog.objects.create(b_titre="Mon article")
