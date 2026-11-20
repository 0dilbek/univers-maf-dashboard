from datetime import datetime, timedelta, timezone as dt_timezone
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import Client, SimpleTestCase, TestCase
from django.urls import reverse

from bot.models import (
    BlockedUser, Chat, Para, Profile, Transfer, User, VipUser, VipUserStatus,
)
from bot.utils.vip import build_vip_subscription, resolve_vip_expiry


NOW = datetime(2026, 11, 20, 10, 0, tzinfo=dt_timezone.utc)


class VipSubscriptionTests(SimpleTestCase):
    def vip(self, **overrides):
        values = {
            'tier': 'plus',
            'created_at': NOW - timedelta(days=5),
            'expires_at': NOW + timedelta(days=25),
        }
        values.update(overrides)
        return SimpleNamespace(**values)

    def test_no_subscription_has_no_card_data(self):
        self.assertIsNone(build_vip_subscription(None, now=NOW))

    def test_expiry_boundary_hides_subscription_immediately(self):
        for delta in (timedelta(0), -timedelta(microseconds=1), -timedelta(days=1)):
            with self.subTest(delta=delta):
                self.assertIsNone(build_vip_subscription(
                    self.vip(expires_at=NOW + delta), now=NOW,
                ))

    def test_remaining_days_include_partial_days(self):
        for delta, expected in (
            (timedelta(microseconds=1), 1),
            (timedelta(days=1), 1),
            (timedelta(days=1, microseconds=1), 2),
            (timedelta(days=30) - timedelta(seconds=1), 30),
        ):
            with self.subTest(delta=delta):
                subscription = build_vip_subscription(
                    self.vip(expires_at=NOW + delta), now=NOW,
                )
                self.assertEqual(subscription['days_left'], expected)

    def test_legacy_subscription_uses_thirty_days_from_creation(self):
        created = NOW - timedelta(days=29, hours=23)
        subscription = build_vip_subscription(
            self.vip(expires_at=None, created_at=created), now=NOW,
        )
        self.assertEqual(subscription['expires_at'], created + timedelta(days=30))
        self.assertEqual(subscription['days_left'], 1)
        self.assertIsNone(build_vip_subscription(
            self.vip(expires_at=None, created_at=NOW - timedelta(days=30)), now=NOW,
        ))

    def test_naive_legacy_dates_are_treated_as_utc(self):
        created = (NOW - timedelta(days=1)).replace(tzinfo=None)
        self.assertEqual(
            resolve_vip_expiry(None, created),
            NOW + timedelta(days=29),
        )
        self.assertEqual(
            resolve_vip_expiry(NOW.replace(tzinfo=None), created), NOW,
        )

    def test_explicit_expiry_takes_precedence_over_creation(self):
        self.assertEqual(
            resolve_vip_expiry(NOW, NOW + timedelta(days=10)), NOW,
        )
        self.assertIsNone(resolve_vip_expiry(None, None))

    def test_current_tiers_and_legacy_default_are_named_correctly(self):
        for tier, label in (
            ('plus', 'VIP Plus'), ('pro', 'VIP Pro'),
            ('ultra', 'VIP Ultra'), ('', 'VIP Plus'),
        ):
            with self.subTest(tier=tier):
                subscription = build_vip_subscription(self.vip(tier=tier), now=NOW)
                self.assertEqual(subscription['tier_label'], label)
                self.assertTrue(subscription['benefits'])


class VipUserDetailTests(TestCase):
    # Bot-owned tables are unmanaged, so Django does not create them for tests.
    bot_models = (User, Profile, VipUser, VipUserStatus, BlockedUser, Chat, Transfer, Para)

    @classmethod
    def setUpClass(cls):
        # Create the tables before TestCase opens its wrapping transactions.
        with connection.schema_editor() as editor:
            for model in cls.bot_models:
                editor.create_model(model)
        super().setUpClass()

    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        with connection.schema_editor() as editor:
            for model in reversed(cls.bot_models):
                editor.delete_model(model)

    def setUp(self):
        self.operator = get_user_model().objects.create_user(username='operator')
        self.client.force_login(self.operator)
        self.user = User.objects.create(user_id=1001, full_name='VIP user', mention='@vip')
        self.profile = Profile.objects.create(user=self.user, diamond=100, dollar=200)
        self.detail_url = reverse('user_detail', args=[self.user.pk])
        self.cancel_url = reverse('cancel_user_vip', args=[self.user.pk])

    def create_vip(self, **overrides):
        values = {'user': self.user, 'tier': 'ultra', 'expires_at': NOW + timedelta(days=7)}
        values.update(overrides)
        return VipUser.objects.create(**values)

    @patch('bot.views.timezone.now', return_value=NOW)
    def test_active_subscription_card_includes_tier_features_and_cancel_form(self, _now):
        self.create_vip()
        response = self.client.get(self.detail_url)
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context['is_vip'])
        self.assertContains(response, 'VIP Ultra')
        self.assertContains(response, '/boost')
        self.assertContains(response, self.cancel_url)
        self.assertContains(response, 'csrfmiddlewaretoken')

    @patch('bot.views.timezone.now', return_value=NOW)
    def test_missing_or_expired_subscription_has_no_card_or_cancel_action(self, _now):
        for expiry in (None, NOW, NOW - timedelta(seconds=1)):
            with self.subTest(expiry=expiry):
                if expiry is not None:
                    VipUser.objects.update_or_create(
                        user=self.user, defaults={'tier': 'ultra', 'expires_at': expiry},
                    )
                response = self.client.get(self.detail_url)
                self.assertEqual(response.status_code, 200)
                self.assertFalse(response.context['is_vip'])
                self.assertIsNone(response.context['vip_subscription'])
                self.assertNotContains(response, self.cancel_url)

    @patch('bot.views.timezone.now', return_value=NOW)
    def test_cancel_expires_only_target_and_preserves_bot_cleanup_data(self, _now):
        vip = self.create_vip()
        status = VipUserStatus.objects.create(vip_user=vip, status=3)
        other_user = User.objects.create(user_id=1002, mention='@other')
        other_vip = self.create_vip(user=other_user)
        response = self.client.post(self.cancel_url)
        self.assertRedirects(response, self.detail_url, fetch_redirect_response=False)
        vip.refresh_from_db()
        other_vip.refresh_from_db()
        self.profile.refresh_from_db()
        self.assertEqual(vip.expires_at, NOW)
        self.assertEqual(other_vip.expires_at, NOW + timedelta(days=7))
        self.assertTrue(VipUserStatus.objects.filter(pk=status.pk).exists())
        self.assertEqual((self.profile.diamond, self.profile.dollar), (100, 200))
        self.assertIsNone(build_vip_subscription(vip, now=NOW))
        detail = self.client.get(self.detail_url)
        self.assertFalse(detail.context['is_vip'])
        self.assertNotContains(detail, self.cancel_url)

    @patch('bot.views.timezone.now', return_value=NOW)
    def test_cancel_without_active_subscription_is_a_noop(self, _now):
        response = self.client.post(self.cancel_url)
        self.assertEqual(response.status_code, 302)
        self.assertFalse(VipUser.objects.filter(user=self.user).exists())
        old_expiry = NOW - timedelta(days=1)
        vip = self.create_vip(expires_at=old_expiry)
        self.client.post(self.cancel_url)
        vip.refresh_from_db()
        self.assertEqual(vip.expires_at, old_expiry)

    @patch('bot.views.timezone.now', return_value=NOW)
    def test_repeated_cancellation_does_not_modify_already_cancelled_row(self, _now):
        vip = self.create_vip()
        self.client.post(self.cancel_url)
        vip.refresh_from_db()
        first_updated_at = vip.updated_at
        with patch('bot.views.timezone.now', return_value=NOW + timedelta(minutes=5)):
            self.client.post(self.cancel_url)
        vip.refresh_from_db()
        self.assertEqual(vip.expires_at, NOW)
        self.assertEqual(vip.updated_at, first_updated_at)

    @patch('bot.views.timezone.now', return_value=NOW)
    def test_legacy_subscription_can_be_cancelled(self, _now):
        vip = self.create_vip(expires_at=None)
        VipUser.objects.filter(pk=vip.pk).update(created_at=NOW - timedelta(days=5))
        self.client.post(self.cancel_url)
        vip.refresh_from_db()
        self.assertEqual(vip.expires_at, NOW)

    def test_cancellation_rejects_get_requests(self):
        vip = self.create_vip()
        response = self.client.get(self.cancel_url)
        self.assertEqual(response.status_code, 405)
        vip.refresh_from_db()
        self.assertEqual(vip.expires_at, NOW + timedelta(days=7))

    def test_cancellation_requires_authentication(self):
        vip = self.create_vip()
        self.client.logout()
        response = self.client.post(self.cancel_url)
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('login'), response.url)
        vip.refresh_from_db()
        self.assertEqual(vip.expires_at, NOW + timedelta(days=7))

    def test_cancellation_requires_csrf_token(self):
        vip = self.create_vip()
        csrf_client = Client(enforce_csrf_checks=True)
        csrf_client.force_login(self.operator)
        response = csrf_client.post(self.cancel_url)
        self.assertEqual(response.status_code, 403)
        vip.refresh_from_db()
        self.assertEqual(vip.expires_at, NOW + timedelta(days=7))

    def test_cancellation_of_missing_user_returns_404(self):
        response = self.client.post(reverse('cancel_user_vip', args=[self.user.pk + 1000]))
        self.assertEqual(response.status_code, 404)
