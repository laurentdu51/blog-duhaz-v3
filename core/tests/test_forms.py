from django.test import TestCase
from core.models import ContactForm, Page_Admin_Form
from tinymce.widgets import TinyMCE
from django import forms


class ContactFormTest(TestCase):
    def test_form_valide(self):
        form = ContactForm(
            data={
                "c_name": "Test",
                "c_email": "test@example.com",
                "c_type": "contact",
                "c_description": "Message de test",
            }
        )
        self.assertTrue(form.is_valid())

    def test_form_nom_requis(self):
        form = ContactForm(
            data={
                "c_name": "",
                "c_email": "test@example.com",
                "c_type": "contact",
                "c_description": "Message",
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn("c_name", form.errors)

    def test_form_email_invalide(self):
        form = ContactForm(
            data={
                "c_name": "Test",
                "c_email": "pas-un-email",
                "c_type": "contact",
                "c_description": "Message",
            }
        )
        self.assertFalse(form.is_valid())
        self.assertIn("c_email", form.errors)

    def test_form_type_invalide(self):
        form = ContactForm(
            data={
                "c_name": "Test",
                "c_email": "test@example.com",
                "c_type": "invalide",
                "c_description": "Message",
            }
        )
        self.assertFalse(form.is_valid())


class PageAdminFormTest(TestCase):
    def test_titre_slugify_exclu(self):
        form = Page_Admin_Form()
        self.assertNotIn("p_titre_slugify", form.fields)
