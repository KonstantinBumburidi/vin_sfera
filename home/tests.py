from home.models import HomePage

from wagtail.models import Page, Site
from wagtail.test.utils import WagtailPageTestCase


class HomeSetUpTests(WagtailPageTestCase):
    """
    Tests for basic page structure setup and HomePage creation.
    """

    def test_root_create(self):
        root_page = Page.objects.get(pk=1)
        self.assertIsNotNone(root_page)

    def test_homepage_create(self):
        root_page = Page.objects.get(pk=1)
        homepage = HomePage(title="Home")
        root_page.add_child(instance=homepage)
        self.assertTrue(HomePage.objects.filter(title="Home").exists())


class HomeTests(WagtailPageTestCase):
    """
    Tests for homepage functionality and rendering.
    """

    def setUp(self):
        """
        Create a homepage instance for testing.
        """
        root_page = Page.get_first_root_node()
        self.homepage = HomePage(title="Home")
        root_page.add_child(instance=self.homepage)
        # В тестовой базе Site уже создан миграциями Wagtail: второй сайт по умолчанию
        # ломает {% get_settings use_default_site=True %} (MultipleObjectsReturned)
        site = Site.objects.filter(is_default_site=True).first()
        if site:
            site.root_page = self.homepage
            site.save()
        else:
            Site.objects.create(hostname="testsite", root_page=self.homepage, is_default_site=True)

    def test_homepage_is_renderable(self):
        self.assertPageIsRenderable(self.homepage)

    def test_homepage_template_used(self):
        response = self.client.get(self.homepage.url)
        self.assertTemplateUsed(response, "home/home_page.html")


class PreviewTests(WagtailPageTestCase):
    """Тестовые страницы /preview/<имя>/ с картинкой из media/preview/."""

    def setUp(self):
        import tempfile
        from pathlib import Path
        from django.test import override_settings

        self.tmp = tempfile.TemporaryDirectory()
        folder = Path(self.tmp.name) / "preview"
        folder.mkdir()
        (folder / "eskiz_test.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        self.override = override_settings(MEDIA_ROOT=self.tmp.name)
        self.override.enable()

    def tearDown(self):
        self.override.disable()
        self.tmp.cleanup()

    def test_preview_image(self):
        response = self.client.get("/preview/eskiz_test/")
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "/media/preview/eskiz_test.png?v=")
        self.assertEqual(response["X-Robots-Tag"], "noindex, nofollow")

    def test_preview_missing(self):
        self.assertEqual(self.client.get("/preview/net-takogo/").status_code, 404)

    def test_preview_index(self):
        response = self.client.get("/preview/")
        self.assertContains(response, "eskiz_test")
