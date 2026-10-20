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
