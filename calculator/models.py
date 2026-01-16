from django.db import models
from django.conf import settings


class Measurement(models.Model):
    """Модель измерения по шкале CURB-65/CRB-65."""

    SCALE_CHOICES = [
        ('CURB65', 'CURB-65'),
        ('CRB65', 'CRB-65'),
    ]

    RISK_CHOICES = [
        ('low', 'Низкий'),
        ('medium', 'Средний'),
        ('high', 'Высокий'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='measurements',
        verbose_name='Пользователь'
    )
    scale_type = models.CharField(
        'Тип шкалы',
        max_length=10,
        choices=SCALE_CHOICES,
        default='CURB65'
    )

    # Параметры оценки
    confusion = models.BooleanField(
        'Нарушение сознания (C)',
        help_text='Дезориентация во времени, месте или личности'
    )
    urea_level = models.FloatField(
        'Уровень мочевины (U)',
        null=True,
        blank=True,
        help_text='Уровень мочевины в ммоль/л (только для CURB-65)'
    )
    respiratory_rate = models.IntegerField(
        'Частота дыхания (R)',
        help_text='Число дыхательных движений в минуту'
    )
    systolic_bp = models.IntegerField(
        'Систолическое АД (B)',
        help_text='Систолическое артериальное давление в мм рт.ст.'
    )
    diastolic_bp = models.IntegerField(
        'Диастолическое АД (B)',
        help_text='Диастолическое артериальное давление в мм рт.ст.'
    )
    age = models.IntegerField(
        'Возраст (65)',
        help_text='Возраст пациента в годах'
    )

    # Результаты
    score = models.IntegerField('Итоговый балл')
    risk_level = models.CharField(
        'Уровень риска',
        max_length=10,
        choices=RISK_CHOICES
    )
    recommendation = models.TextField('Рекомендация')
    interpretation = models.TextField(
        'AI-интерпретация',
        blank=True,
        help_text='Персонализированная интерпретация результатов от GigaChat'
    )

    # Дополнительно
    patient_note = models.TextField(
        'Заметки о пациенте',
        blank=True,
        help_text='Дополнительные заметки врача'
    )
    created_at = models.DateTimeField('Дата измерения', auto_now_add=True)

    class Meta:
        verbose_name = 'Измерение'
        verbose_name_plural = 'Измерения'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.get_scale_type_display()} - {self.score} баллов ({self.created_at.strftime("%d.%m.%Y")})'

    def save(self, *args, **kwargs):
        """Автоматический расчёт балла и рекомендации перед сохранением."""
        self.score = self.calculate_score()
        self.risk_level, self.recommendation = self.get_risk_assessment()
        super().save(*args, **kwargs)

    def calculate_score(self):
        """Расчёт балла по шкале CURB-65 или CRB-65."""
        score = 0

        # C - Confusion (нарушение сознания)
        if self.confusion:
            score += 1

        # U - Urea > 7 mmol/L (только для CURB-65)
        if self.scale_type == 'CURB65' and self.urea_level and self.urea_level > 7:
            score += 1

        # R - Respiratory rate >= 30/min
        if self.respiratory_rate >= 30:
            score += 1

        # B - Blood pressure (systolic < 90 or diastolic <= 60)
        if self.systolic_bp < 90 or self.diastolic_bp <= 60:
            score += 1

        # 65 - Age >= 65
        if self.age >= 65:
            score += 1

        return score

    def get_risk_assessment(self):
        """Определение уровня риска и рекомендации."""
        if self.scale_type == 'CURB65':
            return self._get_curb65_assessment()
        else:
            return self._get_crb65_assessment()

    def _get_curb65_assessment(self):
        """Оценка по шкале CURB-65."""
        if self.score <= 1:
            return 'low', (
                'Низкий риск летального исхода (<3%). '
                'Рекомендовано амбулаторное лечение. '
                'Возможна терапия пероральными антибиотиками.'
            )
        elif self.score == 2:
            return 'medium', (
                'Средний риск летального исхода (~9%). '
                'Рекомендована госпитализация или тщательное амбулаторное наблюдение. '
                'Рассмотреть внутривенную антибактериальную терапию.'
            )
        else:  # score >= 3
            return 'high', (
                'Высокий риск летального исхода (15-40%). '
                'Требуется срочная госпитализация. '
                'При 4-5 баллах рассмотреть перевод в ОРИТ. '
                'Необходима интенсивная терапия.'
            )

    def _get_crb65_assessment(self):
        """Оценка по шкале CRB-65 (без мочевины)."""
        if self.score == 0:
            return 'low', (
                'Очень низкий риск летального исхода (<1%). '
                'Амбулаторное лечение. '
                'Пероральная антибактериальная терапия.'
            )
        elif self.score <= 2:
            return 'medium', (
                'Средний риск летального исхода (1-10%). '
                'Рекомендована госпитализация для оценки состояния. '
                'Рассмотреть парентеральную антибактериальную терапию.'
            )
        else:  # score >= 3
            return 'high', (
                'Высокий риск летального исхода (>10%). '
                'Срочная госпитализация. '
                'Рассмотреть перевод в ОРИТ. '
                'Интенсивная терапия и мониторинг.'
            )
