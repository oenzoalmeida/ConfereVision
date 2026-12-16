from django.contrib.auth.models import User
from django.contrib.staticfiles import finders
from django.templatetags.static import static
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image


@override_settings(
    STORAGES={
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    }
)
class BrandTests(TestCase):
    def test_header_brand_in_login_and_dashboard(self):
        logo = (
            f'<img class="brand-logo" src="{static("conferevision-brand.webp")}"'
            ' alt="ConfereVision Lab" width="900" height="300">'
        )
        self.assertContains(self.client.get('/entrar/'), logo, html=True)
        self.client.force_login(User.objects.create_user('branding-teste'))
        dashboard = self.client.get(reverse('dashboard'))
        self.assertContains(dashboard, logo, html=True)
        self.assertContains(dashboard, 'Sair')

    def test_asset_is_packaged_and_small(self):
        with Image.open(finders.find('conferevision-brand.webp')) as logo:
            self.assertEqual(logo.format, 'WEBP')
            self.assertEqual(logo.size, (900, 300))
            self.assertLess(logo.fp.seek(0, 2), 25_000)
