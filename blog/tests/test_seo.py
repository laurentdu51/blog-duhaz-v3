from django.test import TestCase, RequestFactory
from django.urls import reverse
from datetime import datetime, timezone
from blog.seo_helpers import SEOMetadata
from blog.models import Blog, Cat_Blog


class SEOMetadataTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.factory = RequestFactory()
        cls.request = cls.factory.get("/blog/")

        cls.cat = Cat_Blog.objects.create(cb_titre="Django")
        cls.article = Blog.objects.create(
            b_titre="Mon article SEO",
            b_description="<b>Description</b> avec du HTML et un peu plus pour dépasser la limite de cent soixante caractères, vraiment il faut écrire beaucoup pour y arriver!",
            b_contenu="<p>Contenu détaillé de l'article pour le test SEO</p>",
            b_mots_clefs="django,python,seo",
            b_description_img="https://example.com/image.jpg",
            b_publier=True,
            b_publdate=datetime(2025, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
        )
        cls.article.b_cat.add(cls.cat)

    def setUp(self):
        self.seo = SEOMetadata(self.request)

    def test_init_valeurs_par_defaut(self):
        self.assertEqual(self.seo.site_name, "Mr Duhaz")
        self.assertEqual(self.seo.site_url, "https://www.duhaz.fr")
        self.assertIn("logo-txt-Mrduhaz.png", self.seo.default_image)

    def test_get_absolute_url_sans_path(self):
        url = self.seo.get_absolute_url()
        self.assertTrue(url.startswith("http"))

    def test_get_absolute_url_avec_path(self):
        path = reverse("blog_index")
        url = self.seo.get_absolute_url(path)
        self.assertEqual(url, f"https://www.duhaz.fr{path}")

    def test_get_image_url_deja_absolue(self):
        url = self.seo.get_image_url("https://exemple.com/img.png")
        self.assertEqual(url, "https://exemple.com/img.png")

    def test_get_image_url_relative(self):
        url = self.seo.get_image_url("/static/test.png")
        self.assertEqual(url, "https://www.duhaz.fr/static/test.png")

    def test_get_image_url_sans_slash(self):
        url = self.seo.get_image_url("static/test.png")
        self.assertEqual(url, "https://www.duhaz.fr/static/test.png")

    def test_get_image_url_none(self):
        url = self.seo.get_image_url(None)
        self.assertEqual(url, self.seo.default_image)

    def test_clean_description_strip_html(self):
        result = self.seo.clean_description("<b>texte</b>")
        self.assertEqual(result, "texte")

    def test_clean_description_truncature(self):
        long_text = "a" * 200
        result = self.seo.clean_description(long_text, 50)
        self.assertLessEqual(len(result), 53)

    def test_get_blog_metadata_structure(self):
        meta = self.seo.get_blog_metadata(self.article)
        self.assertIn("title", meta)
        self.assertIn("description", meta)
        self.assertIn("canonical_url", meta)
        self.assertIn("og", meta)
        self.assertIn("twitter", meta)
        self.assertIn("schema", meta)
        self.assertIn("image", meta)
        self.assertIn("keywords", meta)

    def test_get_blog_metadata_title(self):
        meta = self.seo.get_blog_metadata(self.article)
        self.assertIn("Mon article SEO", meta["title"])
        self.assertIn("Mr Duhaz", meta["title"])

    def test_get_blog_metadata_og(self):
        meta = self.seo.get_blog_metadata(self.article)
        og = meta["og"]
        self.assertEqual(og["type"], "article")
        self.assertEqual(og["locale"], "fr_FR")
        self.assertIn("article_published_time", og)

    def test_get_blog_metadata_twitter(self):
        meta = self.seo.get_blog_metadata(self.article)
        tw = meta["twitter"]
        self.assertEqual(tw["card"], "summary_large_image")
        self.assertIn("@mrduhaz", tw["site"])

    def test_get_blog_metadata_schema(self):
        meta = self.seo.get_blog_metadata(self.article)
        schema = meta["schema"]
        self.assertEqual(schema["@type"], "BlogPosting")
        self.assertEqual(schema["@context"], "https://schema.org")
        self.assertEqual(schema["headline"], "Mon article SEO")
        self.assertEqual(schema["author"]["@type"], "Person")
        self.assertEqual(schema["publisher"]["@type"], "Organization")

    def test_get_blog_metadata_none(self):
        meta = self.seo.get_blog_metadata(None)
        self.assertIn("title", meta)
        self.assertIn("description", meta)

    def test_get_listing_metadata_index(self):
        meta = self.seo.get_listing_metadata()
        self.assertIn("Blog", meta["title"])
        self.assertIn("Mr Duhaz", meta["title"])

    def test_get_listing_metadata_categorie(self):
        meta = self.seo.get_listing_metadata(self.cat)
        self.assertIn("Django", meta["title"])
        self.assertIn("catégorie Django", meta["description"])

    def test_get_default_metadata(self):
        meta = self.seo.get_default_metadata()
        self.assertEqual(meta["title"], "Mr Duhaz")
        self.assertIn("Blog de Mr Duhaz", meta["description"])
