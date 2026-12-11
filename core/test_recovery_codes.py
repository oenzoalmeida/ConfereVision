from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from importlib import import_module
from threading import Barrier
from types import SimpleNamespace

from django.apps import apps
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.models import User
from django.db import connection, connections
from django.test import (
    Client,
    TestCase,
    TransactionTestCase,
    override_settings,
    skipUnlessDBFeature,
)
from django.utils import timezone

from .models import Profile
from .recovery_codes import RECOVERY_CODE_TTL_DAYS

ORIGINAL_PASSWORD = 'Example-account-password-123'
NEW_PASSWORD = 'Example-replacement-password-456'
FIXTURE_CODE = 'local-fixture-recovery-code'
RECOVERY_URL = '/recuperar/'
REISSUE_URL = '/senha/codigo-de-recuperacao/'
TEST_STORAGES = {
    'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
    'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
}


def recovery_form(username, password=NEW_PASSWORD):
    return {
        'username': username,
        'code': FIXTURE_CODE,
        'new_password1': password,
        'new_password2': password,
    }


@override_settings(STORAGES=TEST_STORAGES)
class RecoveryExpiryTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('local-account', password=ORIGINAL_PASSWORD)
        self.profile = Profile.objects.create(
            user=self.user,
            recovery_hash=make_password(FIXTURE_CODE),
            recovery_expires_at=timezone.now() + timedelta(days=1),
        )

    def test_expired_or_unissued_code_cannot_change_password_but_login_still_works(self):
        for expiry in (timezone.now(), None):
            with self.subTest(expiry=expiry):
                self.profile.recovery_expires_at = expiry
                self.profile.save(update_fields=['recovery_expires_at'])
                response = self.client.post(RECOVERY_URL, recovery_form(self.user.username))
                self.assertContains(response, 'Usuário ou código de recuperação inválido.')
                self.user.refresh_from_db()
                self.assertTrue(self.user.check_password(ORIGINAL_PASSWORD))
                self.profile.refresh_from_db()
                self.assertTrue(check_password(FIXTURE_CODE, self.profile.recovery_hash))
        response = self.client.post(
            '/entrar/', {'username': self.user.username, 'password': ORIGINAL_PASSWORD}
        )
        self.assertRedirects(response, '/', fetch_redirect_response=False)

    def test_reissue_requires_current_password_and_replaces_old_code_only_for_own_account(self):
        self.assertRedirects(
            self.client.get(REISSUE_URL),
            f'/entrar/?next={REISSUE_URL}',
            fetch_redirect_response=False,
        )
        other = User.objects.create_user('other')
        other_profile = Profile.objects.create(user=other, recovery_hash=make_password('local'))
        self.client.force_login(self.user)
        self.assertContains(self.client.get('/senha/'), 'Gerar novo código')
        self.assertContains(self.client.post(REISSUE_URL, {'password': 'wrong'}), 'incorreta')
        self.profile.refresh_from_db()
        self.assertTrue(check_password(FIXTURE_CODE, self.profile.recovery_hash))
        response = self.client.post(
            REISSUE_URL, {'password': ORIGINAL_PASSWORD, 'user_id': other.pk}
        )
        self.assertContains(response, 'Válido até')
        self.assertIn('no-store', response['Cache-Control'])
        self.profile.refresh_from_db()
        self.assertTrue(check_password(response.context['code'], self.profile.recovery_hash))
        self.assertFalse(check_password(FIXTURE_CODE, self.profile.recovery_hash))
        self.assertGreater(
            self.profile.recovery_expires_at,
            timezone.now() + timedelta(days=RECOVERY_CODE_TTL_DAYS - 1),
        )
        other_profile.refresh_from_db()
        self.assertTrue(check_password('local', other_profile.recovery_hash))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(ORIGINAL_PASSWORD))
        self.assertNotContains(self.client.get('/senha/'), response.context['code'])

    def test_legacy_backfill_preserves_code_and_login_with_a_30_day_grace(self):
        self.profile.recovery_expires_at = None
        self.profile.save(update_fields=['recovery_expires_at'])
        other = User.objects.create_user('no-code')
        blank = Profile.objects.create(user=other)
        migration = import_module('core.migrations.0002_profile_recovery_expiry')
        before = timezone.now()
        migration.give_existing_codes_a_grace_period(apps, SimpleNamespace(connection=connection))
        self.profile.refresh_from_db()
        self.assertTrue(check_password(FIXTURE_CODE, self.profile.recovery_hash))
        self.assertGreaterEqual(self.profile.recovery_expires_at, before + timedelta(days=30))
        self.assertLessEqual(self.profile.recovery_expires_at, timezone.now() + timedelta(days=30))
        blank.refresh_from_db()
        self.assertIsNone(blank.recovery_expires_at)
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(ORIGINAL_PASSWORD))

    def test_reissue_attempts_are_limited_and_csrf_is_required(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.user)
        response = client.post(REISSUE_URL, {'password': ORIGINAL_PASSWORD})
        self.assertEqual(response.status_code, 403)

        self.client.force_login(self.user)
        for _ in range(5):
            response = self.client.post(REISSUE_URL, {'password': 'wrong'})
            self.assertContains(response, 'incorreta')
        response = self.client.post(REISSUE_URL, {'password': ORIGINAL_PASSWORD})
        self.assertContains(response, 'Muitas tentativas')
        self.profile.refresh_from_db()
        self.assertTrue(check_password(FIXTURE_CODE, self.profile.recovery_hash))


@override_settings(STORAGES=TEST_STORAGES)
class RecoveryConcurrencyTests(TransactionTestCase):
    @skipUnlessDBFeature('has_select_for_update')
    def test_only_one_of_two_concurrent_recoveries_rotates_the_code_and_password(self):
        user = User.objects.create_user('parallel-account', password=ORIGINAL_PASSWORD)
        Profile.objects.create(
            user=user,
            recovery_hash=make_password(FIXTURE_CODE),
            recovery_expires_at=timezone.now() + timedelta(days=1),
        )
        barrier = Barrier(2)

        def submit(password):
            try:
                barrier.wait(timeout=5)
                response = Client().post(RECOVERY_URL, recovery_form(user.username, password))
                return password, response
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            outcomes = list(executor.map(submit, [NEW_PASSWORD, 'Another-example-password-789']))
        success = [(pw, res) for pw, res in outcomes if 'no-store' in res.get('Cache-Control', '')]
        self.assertEqual(len(success), 1)
        successful_password, response = success[0]
        self.assertContains(response, 'Guarde seu código')
        for _, rejected in outcomes:
            if rejected is not response:
                self.assertContains(rejected, 'Usuário ou código de recuperação inválido.')
        user.refresh_from_db()
        self.assertTrue(user.check_password(successful_password))
        self.assertFalse(check_password(FIXTURE_CODE, user.profile.recovery_hash))
