from django.shortcuts import redirect


class PasswordChangeMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if (
            request.user.is_authenticated
            and request.path not in ['/senha/', '/sair/', '/healthz']
            and not request.path.startswith('/static/')
        ):
            from .models import Profile

            if Profile.objects.filter(user=request.user, must_change_password=True).exists():
                return redirect('password_change')
        return self.get_response(request)


class AdminLoginThrottleMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method == 'POST' and request.path == '/admin/login/':
            from django.http import HttpResponse

            from .views import limited

            if limited(
                request, 'admin-login', request.POST.get('username', '').strip().lower(), 10
            ):
                return HttpResponse(
                    'Muitas tentativas. Aguarde 15 minutos e tente novamente.', status=429
                )
        return self.get_response(request)


class AdminAccessMiddleware:
    """Somente superusuarios acessam /admin/. Anonimos e demais usuarios
    autenticados sao redirecionados para a tela de entrada do sistema."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith('/admin/') and not (
            request.user.is_authenticated and request.user.is_superuser
        ):
            from django.contrib.auth.views import redirect_to_login

            return redirect_to_login(request.get_full_path(), '/entrar/')
        return self.get_response(request)


class NoindexMiddleware:
    """Sistema interno: sinaliza a buscadores que nada deve ser indexado."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        response['X-Robots-Tag'] = 'noindex, nofollow'
        return response
