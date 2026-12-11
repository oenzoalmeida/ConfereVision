from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import Inspection, Kit, Profile

admin.site.site_header = 'ConfereVision • Administração'
admin.site.site_title = 'ConfereVision Admin'
admin.site.index_title = 'Usuários e operação'


@admin.register(Kit)
class KitAdmin(admin.ModelAdmin):
    list_display = ['name', 'owner', 'mode', 'created']
    list_filter = ['mode']
    search_fields = ['name', 'owner__username']


@admin.register(Inspection)
class InspectionAdmin(admin.ModelAdmin):
    list_display = ['id', 'owner', 'kit_name', 'approved', 'human_review', 'created']
    list_filter = ['approved', 'human_review', 'mode']
    exclude = ['image']
    readonly_fields = [
        'owner',
        'kit_name',
        'mode',
        'created',
        'source',
        'approved',
        'details',
        'timeline',
        'duration_ms',
    ]

    def has_add_permission(self, request):
        return False


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ['user', 'must_change_password']
    exclude = ['recovery_hash']
    readonly_fields = ['recovery_expires_at']


class ProfileInline(admin.StackedInline):
    model = Profile
    can_delete = False
    extra = 1
    max_num = 1
    fields = ['must_change_password']


User = get_user_model()
admin.site.unregister(User)


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    inlines = [ProfileInline]
    list_display = BaseUserAdmin.list_display + ('must_change_password',)

    @admin.display(boolean=True, description='Troca de senha obrigatória')
    def must_change_password(self, obj):
        profile = Profile.objects.filter(user=obj).first()
        return bool(profile and profile.must_change_password)
