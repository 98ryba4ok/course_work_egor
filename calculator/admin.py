from django.contrib import admin
from .models import Measurement


@admin.register(Measurement)
class MeasurementAdmin(admin.ModelAdmin):
    """Админ-панель для измерений."""

    list_display = [
        'id', 'user', 'scale_type', 'score', 'risk_level',
        'age', 'created_at'
    ]
    list_filter = ['scale_type', 'risk_level', 'created_at']
    search_fields = ['user__email', 'user__first_name', 'user__last_name', 'patient_note']
    ordering = ['-created_at']
    readonly_fields = ['score', 'risk_level', 'recommendation', 'created_at']

    fieldsets = (
        ('Пользователь', {
            'fields': ('user',)
        }),
        ('Параметры измерения', {
            'fields': (
                'scale_type',
                'confusion',
                'urea_level',
                'respiratory_rate',
                ('systolic_bp', 'diastolic_bp'),
                'age',
            )
        }),
        ('Результаты', {
            'fields': ('score', 'risk_level', 'recommendation'),
            'classes': ('collapse',)
        }),
        ('Дополнительно', {
            'fields': ('patient_note', 'created_at'),
            'classes': ('collapse',)
        }),
    )
