from django.test import TestCase, Client
from django.urls import reverse
from datetime import datetime, timedelta, timezone
from blog.models import Blog, Cat_Blog


class BlogIndexViewTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cat1 = Cat_Blog.objects.create(cb_titre="Django")
        cls.cat2 = Cat_Blog.objects.create(cb_titre="Python")

        base_date = datetime(2025, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        for i in range(20):
            article = Blog.objects.create(
                b_titre=f"Article {i:02d}",
                b_description=f"Description {i}",
                b_publier=True,
                b_publdate=base_date + timedelta(days=i),
            )
            article.b_cat.add(cls.cat1 if i < 10 else cls.cat2)

        Blog.objects.create(
            b_titre="Brouillon",
            b_publier=False,
        )

        cls.client = Client()

    def test_index_200(self):
        response = self.client.get(reverse("blog_index"))
        self.assertEqual(response.status_code, 200)

    def test_index_template(self):
        response = self.client.get(reverse("blog_index"))
        self.assertTemplateUsed(response, "listing.html")

    def test_index_contenu(self):
        response = self.client.get(reverse("blog_index"))
        self.assertContains(response, "Les articles du Blog")

    def test_index_limit_5(self):
        response = self.client.get(reverse("blog_index"))
        articles = response.context["page"].blog_art
        self.assertLessEqual(len(articles), 5)

    def test_index_exclut_non_publies(self):
        response = self.client.get(reverse("blog_index"))
        articles = response.context["page"].blog_art
        titres = [a.b_titre for a in articles]
        self.assertNotIn("Brouillon", titres)

    def test_categorie_filtre(self):
        response = self.client.get("/blog/cat/django")
        self.assertEqual(response.status_code, 200)
        articles = response.context["page"].blog_art
        for a in articles:
            cats = [c.cb_titre for c in a.b_cat.all()]
            self.assertIn("Django", cats)

    def test_categorie_404(self):
        response = self.client.get("/blog/cat/inexistant")
        self.assertEqual(response.status_code, 404)

    def test_tag_trailing_slash_redirect(self):
        response = self.client.get("/blog/tag/django/")
        self.assertEqual(response.status_code, 301)
        self.assertEqual(response["Location"], "/blog/tag/django")

    def test_recherche(self):
        response = self.client.get("/blog/?b_search=Article 01")
        self.assertEqual(response.status_code, 200)

    def test_pagination_invalide(self):
        response = self.client.get("/blog/?page=999")
        self.assertEqual(response.status_code, 200)


class BlogPlayViewTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cat = Cat_Blog.objects.create(cb_titre="Django")
        cls.article = Blog.objects.create(
            b_titre="Mon article de test",
            b_description="Description de test",
            b_contenu="<p>Contenu</p>",
            b_publier=True,
            b_publdate=datetime(2025, 1, 1, 12, 0, 0, tzinfo=timezone.utc),
            b_reading=10,
        )
        cls.article.b_cat.add(cls.cat)

        cls.brouillon = Blog.objects.create(
            b_titre="Brouillon test",
            b_publier=False,
        )

        cls.client = Client()

    def test_article_200(self):
        url = reverse("blog_play", args=[self.article.b_titre_slugify])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)

    def test_article_template(self):
        url = reverse("blog_play", args=[self.article.b_titre_slugify])
        response = self.client.get(url)
        self.assertTemplateUsed(response, "read.html")

    def test_article_404(self):
        response = self.client.get("/blog/slug-inexistant")
        self.assertEqual(response.status_code, 404)

    def test_article_non_publie(self):
        response = self.client.get(f"/blog/{self.brouillon.b_titre_slugify}")
        self.assertEqual(response.status_code, 404)

    def test_lecture_incremente(self):
        slug = self.article.b_titre_slugify
        lecture_avant = Blog.objects.get(id=self.article.id).b_reading
        self.client.get(f"/blog/{slug}")
        lecture_apres = Blog.objects.get(id=self.article.id).b_reading
        self.assertEqual(lecture_apres, lecture_avant + 1)

    def test_article_trailing_slash_redirect(self):
        slug = self.article.b_titre_slugify
        response = self.client.get(f"/blog/{slug}/")
        self.assertEqual(response.status_code, 301)
        self.assertEqual(response["Location"], f"/blog/{slug}")


class BlogRedirectTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        Cat_Blog.objects.create(cb_titre="Django")
        cls.client = Client()

    def test_redirect_old_category(self):
        response = self.client.get("/blog/category/django/")
        self.assertEqual(response.status_code, 301)
        self.assertEqual(response["Location"], "/blog/cat/django")


class BlogUpdateViewTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.client = Client()

    def test_update_sans_auth(self):
        response = self.client.get("/blog/update")
        self.assertEqual(response.status_code, 403)

    def test_update_avec_staff(self):
        from django.contrib.auth.models import User

        staff = User.objects.create_user(
            username="staff", password="pass", is_staff=True
        )
        self.client.login(username="staff", password="pass")
        response = self.client.get("/blog/update")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Mise à jour terminée")
