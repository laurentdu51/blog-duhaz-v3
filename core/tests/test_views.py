from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth.models import User
from core.models import Page


class CorePageViewTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.page = Page.objects.create(
            p_titre="À propos",
            p_adresse="/a-propos",
            p_type="page",
            p_publier=True,
            p_contenu="<p>Contenu de la page</p>",
        )
        cls.page_protegee = Page.objects.create(
            p_titre="Admin",
            p_adresse="/admin-page",
            p_type="page",
            p_publier=True,
            p_proteger=True,
            p_contenu="<p>Contenu protégé</p>",
        )
        cls.client = Client()

    def test_page_publiee(self):
        response = self.client.get("/a-propos")
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "page.html")

    def test_url_inexistant_retourne_page_erreur(self):
        response = self.client.get("/page-inexistante")
        self.assertEqual(response.status_code, 200)

    def test_page_protegee_accessible_apres_login(self):
        User.objects.create_user(username="user", password="pass")
        self.client.login(username="user", password="pass")
        response = self.client.get("/admin-page")
        self.assertEqual(response.status_code, 200)





class CoreGenericPageTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.client = Client()

    def test_page_inexistante_retourne_200(self):
        response = self.client.get("/contact")
        self.assertEqual(response.status_code, 200)


class CoreGoneViewTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.client = Client()

    def test_youtube_410(self):
        response = self.client.get("/youtube/ancienne-video")
        self.assertEqual(response.status_code, 410)

    def test_flux_410(self):
        response = self.client.get("/flux/ancien-flux")
        self.assertEqual(response.status_code, 410)

    def test_lecture_flux_410(self):
        response = self.client.get("/lecture_flux/ancien")
        self.assertEqual(response.status_code, 410)
