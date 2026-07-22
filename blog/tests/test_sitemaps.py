from django.test import TestCase
from django.urls import reverse
from datetime import datetime, timezone
from blog.sitemaps import BlogSitemap, CategorySitemap, PageSitemap, StaticViewSitemap
from blog.models import Blog, Cat_Blog
from core.models import Page


class SitemapsTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cat = Cat_Blog.objects.create(cb_titre="Django")
        cls.article_publie = Blog.objects.create(
            b_titre="Article publié",
            b_publier=True,
            b_publdate=datetime(2025, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
        )
        cls.article_publie.b_cat.add(cls.cat)
        cls.article_brouillon = Blog.objects.create(
            b_titre="Brouillon",
            b_publier=False,
        )
        cls.page = Page.objects.create(
            p_titre="À propos",
            p_adresse="/a-propos",
            p_type="page",
            p_publier=True,
        )
        cls.page_cachee = Page.objects.create(
            p_titre="Non publiée",
            p_adresse="/non-publiee",
            p_type="page",
            p_publier=False,
        )

    def test_blog_sitemap_items(self):
        sitemap = BlogSitemap()
        items = sitemap.items()
        slugs = [item.b_titre_slugify for item in items]
        self.assertIn(self.article_publie.b_titre_slugify, slugs)
        self.assertNotIn(self.article_brouillon.b_titre_slugify, slugs)

    def test_blog_sitemap_location(self):
        sitemap = BlogSitemap()
        url = sitemap.location(self.article_publie)
        self.assertEqual(
            url, reverse("blog_play", args=[self.article_publie.b_titre_slugify])
        )

    def test_category_sitemap_items(self):
        sitemap = CategorySitemap()
        items = sitemap.items()
        self.assertIn(self.cat, items)

    def test_category_sitemap_location(self):
        sitemap = CategorySitemap()
        url = sitemap.location(self.cat)
        self.assertEqual(url, reverse("blog_tag", args=[self.cat.cb_titre_slgify]))

    def test_page_sitemap_items(self):
        sitemap = PageSitemap()
        items = sitemap.items()
        self.assertIn(self.page, items)
        self.assertNotIn(self.page_cachee, items)

    def test_page_sitemap_location(self):
        sitemap = PageSitemap()
        url = sitemap.location(self.page)
        self.assertEqual(url, self.page.p_adresse)

    def test_static_sitemap_items(self):
        sitemap = StaticViewSitemap()
        items = sitemap.items()
        self.assertIn("blog_index", items)

    def test_sitemap_xml_accessible(self):
        response = self.client.get("/sitemap.xml")
        self.assertEqual(response.status_code, 200)
        self.assertIn("xml", response["Content-Type"])
