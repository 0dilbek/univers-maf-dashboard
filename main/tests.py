from django.test import TestCase
from django.urls import reverse


class PublicLandingTests(TestCase):
    def test_landing_page_is_public(self):
        response = self.client.get(reverse('index'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Shahar uxlaydi')
        self.assertContains(response, '28 rol + geroy')
        self.assertContains(response, 'https://t.me/bloodymafiauzbot?startgroup=true')
        self.assertContains(response, '@bloodymafiabotnews')
        self.assertNotContains(response, '/cancel')
        self.assertNotContains(response, '/gtop')
        self.assertNotContains(response, '/boylar')
        self.assertNotContains(response, '/rolenames')
        self.assertNotContains(response, '/rolemodes')
        self.assertNotContains(response, '/roleinfo')
        self.assertNotContains(response, '/roles [rejim]')
        self.assertNotContains(response, 'data-command-panel="botadmin"')
        self.assertContains(response, 'class="mobile-cta"')
        self.assertContains(response, 'premium-modes.png')
        self.assertNotContains(response, '/team')

    def test_owner_login_has_its_own_route(self):
        response = self.client.get(reverse('owner_login'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Guruh egasi kirishi')

    def test_owner_dashboard_redirects_to_owner_login(self):
        response = self.client.get(reverse('owner_dashboard'))

        self.assertRedirects(response, reverse('owner_login'))
