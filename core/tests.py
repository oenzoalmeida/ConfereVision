from datetime import timedelta

from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase, override_settings
from django.utils import timezone

from core.models import Inspection, Kit, Profile
from vision import DEFAULT_KIT


@override_settings(
    STORAGES={
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    }
)
class AccessTests(TestCase):
    def setUp(self):
        self.a = User.objects.create_user('alice', 'alice@example.com', 'Example-safe-password-123')
        self.b = User.objects.create_user('bruno', 'bruno@example.com', 'Example-safe-password-456')
        self.admin = User.objects.create_superuser(
            'admin', 'admin@example.com', 'Example-safe-password-789'
        )
        self.kit = Kit.objects.create(
            owner=self.a, name='Kit privado', mode='geometric', composition=DEFAULT_KIT
        )
        self.item = Inspection.objects.create(
            owner=self.a, kit_name='Kit privado', mode='geometric', image=b'abc', details=[]
        )

    def test_anonymous_protected(self):
        for url in [
            '/',
            '/kits/',
            '/historico/',
            '/administracao/',
            f'/conferencias/{self.item.pk}/imagem/',
        ]:
            self.assertEqual(self.client.get(url).status_code, 302)

    def test_customer_denied_admin(self):
        self.client.force_login(self.a)
        self.assertEqual(self.client.get('/administracao/').status_code, 403)
        self.assertRedirects(
            self.client.get('/admin/'), '/entrar/?next=/admin/', fetch_redirect_response=False
        )

    def test_anonymous_admin_redirects_to_signin(self):
        for url in ['/admin/', '/admin/login/', '/admin/auth/user/']:
            response = self.client.get(url)
            self.assertRedirects(response, f'/entrar/?next={url}', fetch_redirect_response=False)

    def test_cross_user_access(self):
        self.client.force_login(self.b)
        for url in [
            f'/kits/{self.kit.pk}/',
            f'/conferencias/{self.item.pk}/',
            f'/conferencias/{self.item.pk}/imagem/',
        ]:
            self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(
            self.client.post(
                f'/conferencias/{self.item.pk}/revisao/', {'review': 'correct'}
            ).status_code,
            404,
        )
        self.assertNotContains(self.client.get('/historico/'), 'Kit privado')
        self.assertNotContains(self.client.get('/exportar/'), 'Kit privado')

    def test_cannot_inspect_others_kit(self):
        self.client.force_login(self.b)
        response = self.client.post('/conferir/', {'kit': self.kit.pk, 'source': 'correct'})
        self.assertContains(response, 'Faça uma escolha válida')
        self.assertEqual(Inspection.objects.count(), 1)

    def test_csrf(self):
        c = Client(enforce_csrf_checks=True)
        c.force_login(self.a)
        self.assertEqual(
            c.post(f'/conferencias/{self.item.pk}/revisao/', {'review': 'correct'}).status_code, 403
        )

    def test_registration_no_escalation(self):
        response = self.client.post(
            '/cadastro/',
            {
                'username': 'newuser',
                'email': 'new@example.com',
                'password1': 'Unique-safe-password-2026',
                'password2': 'Unique-safe-password-2026',
                'is_staff': '1',
                'is_superuser': '1',
            },
        )
        self.assertEqual(response.status_code, 200)
        user = User.objects.get(username='newuser')
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)
        self.assertTrue(check_password(response.context['code'], user.profile.recovery_hash))
        self.assertEqual(user.profile.recovery_expires_at, response.context['expires_at'])
        self.assertIn('no-store', response['Cache-Control'])
        self.assertEqual(Kit.objects.filter(owner=user).count(), 2)

    def test_password_change_gate(self):
        Profile.objects.create(user=self.admin, must_change_password=True)
        self.client.force_login(self.admin)
        self.assertRedirects(self.client.get('/admin/'), '/senha/')

    def test_admin_pages(self):
        self.client.force_login(self.admin)
        for url in ['/administracao/', '/admin/', '/admin/auth/user/', '/admin/core/inspection/']:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_disabled_user_revoked(self):
        self.client.force_login(self.a)
        self.a.is_active = False
        self.a.save()
        self.assertEqual(self.client.get('/').status_code, 302)

    def test_demo_end_to_end(self):
        self.client.force_login(self.a)
        for source, expected in [('correct', True), ('missing', False), ('extra', False)]:
            response = self.client.post('/conferir/', {'kit': self.kit.pk, 'source': source})
            self.assertEqual(response.status_code, 302)
            item = Inspection.objects.latest('id')
            self.assertEqual(item.approved, expected)
            self.assertEqual(self.client.get(response.url).status_code, 200)
            self.assertEqual(
                self.client.get(f'/conferencias/{item.pk}/imagem/')['Content-Type'], 'image/jpeg'
            )

    def test_invalid_upload(self):
        self.client.force_login(self.a)
        response = self.client.post(
            '/conferir/',
            {
                'kit': self.kit.pk,
                'source': 'image',
                'file': SimpleUploadedFile('bad.png', b'not an image'),
            },
        )
        self.assertContains(response, 'Imagem inválida')

    def test_recovery_rotates_code(self):
        Profile.objects.create(
            user=self.a,
            recovery_hash=make_password('secret-recovery-code'),
            recovery_expires_at=timezone.now() + timedelta(days=1),
        )
        response = self.client.post(
            '/recuperar/',
            {
                'username': 'alice',
                'code': 'secret-recovery-code',
                'new_password1': 'Replacement-password-2026',
                'new_password2': 'Replacement-password-2026',
            },
        )
        self.assertContains(response, 'Guarde seu código')
        self.assertIn('no-store', response['Cache-Control'])
        profile = Profile.objects.get(user=self.a)
        self.assertTrue(check_password(response.context['code'], profile.recovery_hash))
        self.assertGreater(profile.recovery_expires_at, timezone.now() + timedelta(days=89))
        self.a.refresh_from_db()
        self.assertTrue(self.a.check_password('Replacement-password-2026'))
        response = self.client.post(
            '/recuperar/',
            {
                'username': 'alice',
                'code': 'secret-recovery-code',
                'new_password1': 'Another-safe-password-2026',
                'new_password2': 'Another-safe-password-2026',
            },
        )
        self.assertContains(response, 'inválido')

    def test_login_throttle(self):
        for i in range(11):
            response = self.client.post('/entrar/', {'username': 'alice', 'password': 'wrong'})
        self.assertContains(response, 'Muitas tentativas')

    def test_csv_formula_neutralized(self):
        self.item.kit_name = '=1+1'
        self.item.save()
        self.client.force_login(self.a)
        self.assertIn("'=1+1", self.client.get('/exportar/').content.decode('utf-8-sig'))

    def test_every_customer_page_renders(self):
        self.client.force_login(self.a)
        for url in [
            '/',
            '/kits/',
            '/kits/novo/',
            '/conferir/',
            '/historico/',
            '/senha/',
            '/sobre/',
        ]:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_inspection_page_explains_first_steps(self):
        self.client.force_login(self.a)
        response = self.client.get('/conferir/')
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Vamos conferir seu kit?')
        self.assertContains(response, 'Cadastrar um kit')
        self.assertContains(response, 'Verificar itens do kit')
        self.assertContains(response, 'Tipo de conferência')
        self.assertContains(response, 'Exemplo: falta um item')
        self.assertContains(response, 'A conferência é automática e pode cometer erros.')

    def test_admin_login_throttle(self):
        for i in range(10):
            response = self.client.post('/admin/login/', {'username': 'admin', 'password': 'wrong'})
            self.assertRedirects(
                response, '/entrar/?next=/admin/login/', fetch_redirect_response=False
            )
        response = self.client.post('/admin/login/', {'username': 'admin', 'password': 'wrong'})
        self.assertEqual(response.status_code, 429)


@override_settings(
    STORAGES={
        'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'},
        'default': {'BACKEND': 'django.core.files.storage.FileSystemStorage'},
    }
)
class RateLimitIpTests(TestCase):
    """Auditoria v4 item 10: chave do limitador inclui o IP do cliente."""

    def setUp(self):
        self.user = User.objects.create_user(
            'vitima', 'vitima@example.com', 'Example-safe-password-123'
        )
        self.a = self.user

    def _login_attempt(self, username, ip):
        return self.client.post(
            '/entrar/',
            {'username': username, 'password': 'senha-errada-qualquer'},
            HTTP_X_FORWARDED_FOR=ip,
        )

    def test_lockout_is_scoped_to_attacker_ip(self):
        # 10 tentativas erradas do IP atacante bloqueiam o PRÓPRIO IP,
        # mas a vítima segue conseguindo entrar de outro IP.
        for _ in range(10):
            self._login_attempt('vitima', '203.0.113.9')
        blocked = self._login_attempt('vitima', '203.0.113.9')
        self.assertContains(blocked, 'Muitas tentativas', status_code=200)

        victim = self.client.post(
            '/entrar/',
            {'username': 'vitima', 'password': 'Example-safe-password-123'},
            HTTP_X_FORWARDED_FOR='198.51.100.7',
        )
        self.assertEqual(victim.status_code, 302)

    def test_password_spraying_hits_ip_ceiling(self):
        # Uma senha testada contra 51 usuários diferentes pelo mesmo IP
        # esgota o teto agregado por IP (50 por 15 minutos).
        for i in range(50):
            self._login_attempt(f'usuario{i}', '203.0.113.10')
        blocked = self._login_attempt('usuario-final', '203.0.113.10')
        self.assertContains(blocked, 'Muitas tentativas', status_code=200)

        # Outro IP não é afetado pelo teto do primeiro.
        other = self._login_attempt('usuario-final', '198.51.100.8')
        self.assertNotContains(other, 'Muitas tentativas', status_code=200)

    def test_signup_limited_per_ip_before_global(self):
        data = {
            'username': 'novo11',
            'email': 'novo11@example.com',
            'password1': 'Example-safe-password-999',
            'password2': 'Example-safe-password-999',
        }
        for i in range(10):
            payload = dict(data)
            payload['username'] = f'novo{i}'
            payload['email'] = f'novo{i}@example.com'
            self.client.post('/cadastro/', payload, HTTP_X_FORWARDED_FOR='203.0.113.11')
            self.client.logout()  # cadastro com sucesso autentica a sessão
        blocked = self.client.post('/cadastro/', data, HTTP_X_FORWARDED_FOR='203.0.113.11')
        self.assertContains(blocked, 'Cadastro temporariamente limitado', status_code=200)

        # Outro IP ainda consegue cadastrar (sucesso renderiza a página do código).
        ok = self.client.post('/cadastro/', data, HTTP_X_FORWARDED_FOR='198.51.100.9')
        self.assertContains(ok, 'Guarde seu código', status_code=200)

    def test_recovery_lockout_scoped_to_ip(self):
        for _ in range(5):
            self.client.post(
                '/recuperar/',
                {'username': 'vitima', 'code': 'errado'},
                HTTP_X_FORWARDED_FOR='203.0.113.12',
            )
        blocked = self.client.post(
            '/recuperar/',
            {'username': 'vitima', 'code': 'errado'},
            HTTP_X_FORWARDED_FOR='203.0.113.12',
        )
        self.assertContains(blocked, 'Muitas tentativas', status_code=200)
        other = self.client.post(
            '/recuperar/',
            {'username': 'vitima', 'code': 'errado'},
            HTTP_X_FORWARDED_FOR='198.51.100.10',
        )
        self.assertNotContains(other, 'Muitas tentativas', status_code=200)

    def test_robots_blocks_all(self):
        response = self.client.get('/robots.txt')
        self.assertEqual(response.status_code, 200)
        self.assertIn('Disallow: /', response.content.decode())

    def test_noindex_header_on_pages(self):
        self.client.force_login(self.a)
        for url in ['/', '/sobre/', '/entrar/']:
            response = self.client.get(url)
            self.assertEqual(response['X-Robots-Tag'], 'noindex, nofollow', url)
