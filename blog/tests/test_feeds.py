from django.test import TestCase
from django.urls import reverse
from datetime import datetime, timedelta, timezone
from blog.models import Blog, Cat_Blog


class FeedsTest(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.cat = Cat_Blog.objects.create(cb_titre="Django")
        base_date = datetime(2025, 1, 1, 12, 0, 0, tzinfo=timezone.utc)
        for i in range(25):
            article = Blog.objects.create(
                b_titre=f"Article {i:02d}",
                b_description=f"Description {i}",
                b_publier=True,
                b_publdate=base_date + timedelta(days=i),
            )
            article.b_cat.add(cls.cat)

        Blog.objects.create(
            b_titre="Brouillon",
            b_publier=False,
        )

    def test_rss_feed_accessible(self):
        response = self.client.get(reverse("blog_rss_feed"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("xml", response["Content-Type"])

    def test_rss_feed_max_20(self):
        response = self.client.get(reverse("blog_rss_feed"))
        content = response.content.decode()
        self.assertLessEqual(content.count("<item>"), 20)

    def test_rss_feed_exclut_brouillons(self):
        response = self.client.get(reverse("blog_rss_feed"))
        content = response.content.decode()
        self.assertNotIn("Brouillon", content)
