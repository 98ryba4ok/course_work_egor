from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """Админ-панель для пользователей."""

    list_display = ['email', 'username', 'first_name', 'last_name', 'specialty', 'is_active', 'created_at']
    list_filter = ['is_active', 'is_staff', 'specialty', 'created_at']
    search_fields = ['email', 'username', 'first_name', 'last_name', 'organization']
    ordering = ['-created_at']

    fieldsets = BaseUserAdmin.fieldsets + (
        ('Дополнительная информация', {
            'fields': ('specialty', 'organization')
        }),
    )

    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ('Дополнительная информация', {
            'fields': ('email', 'first_name', 'last_name', 'specialty', 'organization')
        }),
    )
