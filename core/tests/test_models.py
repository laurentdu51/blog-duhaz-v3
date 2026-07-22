from django.test import TestCase
from django.db import IntegrityError
from core.models import Groupe, Data, Page, Speed_Dial, Contact, Fichier


class GroupeModelTest(TestCase):
    def test_creation_et_slug(self):
        groupe = Groupe.objects.create(g_nom="Développement")
        self.assertEqual(groupe.g_nom_slugify, "developpement")

    def test_uniqueness(self):
        Groupe.objects.create(g_nom="Développement")
        with self.assertRaises(IntegrityError):
            Groupe.objects.create(g_nom="Développement")

    def test_str(self):
        groupe = Groupe.objects.create(g_nom="Dev")
        self.assertEqual(str(groupe), "Dev")


class DataModelTest(TestCase):
    def test_creation_et_slug(self):
        data = Data.objects.create(
            d_titre="site-name", d_type="text", d_variable="Mr Duhaz"
        )
        self.assertEqual(data.d_titre_slugify, "site-name")

    def test_uniqueness(self):
        Data.objects.create(d_titre="test", d_type="text", d_variable="val")
        with self.assertRaises(IntegrityError):
            Data.objects.create(d_titre="test", d_type="text", d_variable="autre")

    def test_str(self):
        data = Data.objects.create(d_titre="test", d_type="text", d_variable="val")
        self.assertEqual(str(data), "test")


class PageModelTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.page = Page.objects.create(
            p_titre="Accueil",
            p_adresse="/accueil",
            p_type="page",
            p_publier=True,
            p_contenu="<p>Bienvenue</p>",
            p_description="Page d'accueil",
        )
        cls.page_sys = Page.objects.create(
            p_titre="bienvenus",
            p_adresse="/",
            p_type="sys",
            p_publier=True,
        )
        cls.page_lien = Page.objects.create(
            p_titre="Lien externe",
            p_adresse="/lien",
            p_type="lien",
            p_publier=True,
        )

    def test_creation_slug_page(self):
        self.assertEqual(self.page.p_titre_slugify, "accueil")

    def test_creation_slug_sys(self):
        self.assertEqual(self.page_sys.p_titre_slugify, "bienvenus")

    def test_type_lien_remplit_contenu(self):
        self.assertEqual(self.page_lien.p_contenu, ".")

    def test_type_lien_remplit_description(self):
        self.assertEqual(self.page_lien.p_description, ".")

    def test_uniqueness(self):
        with self.assertRaises(IntegrityError):
            Page.objects.create(p_titre="Accueil", p_adresse="/autre", p_type="page")

    def test_str(self):
        self.assertEqual(str(self.page), "Accueil")


class ContactModelTest(TestCase):
    def test_statut_par_defaut(self):
        contact = Contact.objects.create(
            c_name="Test",
            c_email="test@example.com",
            c_type="contact",
            c_description="Message",
        )
        self.assertEqual(contact.c_statut, "non_lu")

    def test_str(self):
        contact = Contact.objects.create(
            c_name="Test",
            c_email="test@example.com",
            c_type="contact",
            c_description="Message",
        )
        self.assertEqual(str(contact), "Test")


class SpeedDialModelTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.groupe = Groupe.objects.create(g_nom="Réseaux")

    def test_creation_avec_groupe(self):
        sd = Speed_Dial.objects.create(
            sd_titre="GitHub",
            sd_groupe=self.groupe,
            sd_adresse="https://github.com",
            sd_color="dark",
        )
        self.assertEqual(sd.sd_titre, "GitHub")
        self.assertEqual(sd.sd_groupe.g_nom, "Réseaux")
        self.assertEqual(sd.sd_poid, 50)

    def test_creation_sans_groupe(self):
        sd = Speed_Dial.objects.create(
            sd_titre="Twitter",
            sd_adresse="https://twitter.com",
        )
        self.assertIsNone(sd.sd_groupe)


class FichierModelTest(TestCase):
    def test_str_vide(self):
        fichier = Fichier.objects.create()
        self.assertEqual(str(fichier), "")
