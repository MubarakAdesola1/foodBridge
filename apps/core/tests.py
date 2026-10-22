from django.test import TestCase, Client
from django.urls import reverse
from apps.listings.models import FoodCategory


class CoreViewsTest(TestCase):
    def setUp(self):
        self.client = Client()
        FoodCategory.objects.create(name='Bakery & Pastries', slug='bakery-pastries')

    def test_homepage_status_and_content(self):
        url = reverse('core:home')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'FoodBridge')
        self.assertContains(response, 'Bakery')
        self.assertContains(response, 'Community Impact Counter')

    def test_about_page_status(self):
        url = reverse('core:about')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Bridging Abundance and Need in Ilorin')

    def test_terms_and_safety_page_status(self):
        url = reverse('core:terms_safety')
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Food Safety Standards')
        self.assertContains(response, 'Legal Non-Warranty')


class ProductionSettingsSecurityTests(TestCase):
    """
    Verifies that production settings strictly enforce secret-key security and reject
    insecure configurations without affecting local development.
    """
    def test_production_missing_secret_key_raises_error(self):
        import os, sys, subprocess
        env = os.environ.copy()
        env.pop('SECRET_KEY', None)
        cmd = [
            sys.executable,
            '-c',
            "import os, dotenv; dotenv.load_dotenv = lambda *a, **k: None; os.environ.pop('SECRET_KEY', None); from foodbridge.settings import production"
        ]
        proc = subprocess.run(cmd, capture_output=True, text=True, env=env)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn('ImproperlyConfigured', proc.stderr)
        self.assertIn('missing or empty', proc.stderr)

    def test_production_empty_secret_key_raises_error(self):
        import os, sys, subprocess
        env = os.environ.copy()
        env['SECRET_KEY'] = '   '
        cmd = [sys.executable, '-c', "from foodbridge.settings import production"]
        proc = subprocess.run(cmd, capture_output=True, text=True, env=env)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn('ImproperlyConfigured', proc.stderr)
        self.assertIn('missing or empty', proc.stderr)

    def test_production_fallback_secret_key_raises_error(self):
        import os, sys, subprocess
        env = os.environ.copy()
        env['SECRET_KEY'] = 'foodbridge-insecure-dev-key-change-in-production'
        cmd = [sys.executable, '-c', "from foodbridge.settings import production"]
        proc = subprocess.run(cmd, capture_output=True, text=True, env=env)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn('ImproperlyConfigured', proc.stderr)
        self.assertIn('development or insecure fallback key', proc.stderr)

    def test_production_short_secret_key_raises_error(self):
        import os, sys, subprocess
        env = os.environ.copy()
        env['SECRET_KEY'] = 'too-short-secret'
        cmd = [sys.executable, '-c', "from foodbridge.settings import production"]
        proc = subprocess.run(cmd, capture_output=True, text=True, env=env)
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn('ImproperlyConfigured', proc.stderr)
        self.assertIn('at least 32 characters', proc.stderr)

    def test_production_valid_secret_key_succeeds(self):
        import os, sys, subprocess
        env = os.environ.copy()
        env['SECRET_KEY'] = 'a-secure-random-long-production-key-for-test-987654321'
        cmd = [sys.executable, '-c', "from foodbridge.settings import production; assert len(production.SECRET_KEY) >= 32"]
        proc = subprocess.run(cmd, capture_output=True, text=True, env=env)
        self.assertEqual(proc.returncode, 0, f"Expected 0 exit code, got: {proc.stderr}")
