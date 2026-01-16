from rest_framework import viewsets, status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.db.models import Avg, Count
from django.db.models.functions import TruncDate
from datetime import timedelta
from django.utils import timezone

from .models import Measurement
from .serializers import (
    MeasurementSerializer,
    MeasurementListSerializer,
    StatisticsSerializer
)
from .gigachat_service import gigachat_service


class MeasurementViewSet(viewsets.ModelViewSet):
    """ViewSet для операций с измерениями."""

    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        """Возвращает измерения только текущего пользователя."""
        return Measurement.objects.filter(user=self.request.user)

    def get_serializer_class(self):
        if self.action == 'list':
            return MeasurementListSerializer
        return MeasurementSerializer

    def perform_create(self, serializer):
        """Сохраняет измерение с привязкой к текущему пользователю и генерирует AI-интерпретацию."""
        instance = serializer.save(user=self.request.user)

        # Генерация AI-интерпретации после сохранения (когда score и risk_level уже вычислены)
        interpretation = gigachat_service.generate_interpretation(
            scale_type=instance.scale_type,
            score=instance.score,
            risk_level=instance.risk_level,
            confusion=instance.confusion,
            urea_level=instance.urea_level,
            respiratory_rate=instance.respiratory_rate,
            systolic_bp=instance.systolic_bp,
            diastolic_bp=instance.diastolic_bp,
            age=instance.age,
        )
        instance.interpretation = interpretation
        instance.save(update_fields=['interpretation'])


class StatisticsView(APIView):
    """Статистика измерений для графиков."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        measurements = Measurement.objects.filter(user=request.user)

        # Общая статистика
        total = measurements.count()

        if total == 0:
            return Response({
                'total_measurements': 0,
                'average_score': 0,
                'risk_distribution': {'low': 0, 'medium': 0, 'high': 0},
                'measurements_by_date': [],
                'curb65_count': 0,
                'crb65_count': 0,
            })

        # Средний балл
        avg_score = measurements.aggregate(avg=Avg('score'))['avg'] or 0

        # Распределение по уровням риска
        risk_counts = measurements.values('risk_level').annotate(count=Count('id'))
        risk_distribution = {
            'low': 0,
            'medium': 0,
            'high': 0
        }
        for item in risk_counts:
            risk_distribution[item['risk_level']] = item['count']

        # Измерения по датам (последние 30 дней)
        thirty_days_ago = timezone.now() - timedelta(days=30)
        measurements_by_date = (
            measurements
            .filter(created_at__gte=thirty_days_ago)
            .annotate(date=TruncDate('created_at'))
            .values('date')
            .annotate(
                count=Count('id'),
                avg_score=Avg('score')
            )
            .order_by('date')
        )

        # Форматирование дат для JSON
        formatted_by_date = [
            {
                'date': item['date'].isoformat(),
                'count': item['count'],
                'avg_score': round(item['avg_score'], 2)
            }
            for item in measurements_by_date
        ]

        # Количество по типам шкал
        scale_counts = measurements.values('scale_type').annotate(count=Count('id'))
        curb65_count = 0
        crb65_count = 0
        for item in scale_counts:
            if item['scale_type'] == 'CURB65':
                curb65_count = item['count']
            else:
                crb65_count = item['count']

        data = {
            'total_measurements': total,
            'average_score': round(avg_score, 2),
            'risk_distribution': risk_distribution,
            'measurements_by_date': formatted_by_date,
            'curb65_count': curb65_count,
            'crb65_count': crb65_count,
        }

        serializer = StatisticsSerializer(data)
        return Response(serializer.data)


class CalculateView(APIView):
    """Расчёт балла без сохранения (предпросмотр)."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        """Рассчитывает балл и возвращает результат без сохранения."""
        data = request.data
        scale_type = data.get('scale_type', 'CURB65')

        score = 0

        # C - Confusion
        if data.get('confusion', False):
            score += 1

        # U - Urea > 7 mmol/L (только для CURB-65)
        if scale_type == 'CURB65':
            urea = data.get('urea_level')
            if urea and float(urea) > 7:
                score += 1

        # R - Respiratory rate >= 30/min
        respiratory_rate = data.get('respiratory_rate', 0)
        if int(respiratory_rate) >= 30:
            score += 1

        # B - Blood pressure
        systolic = data.get('systolic_bp', 120)
        diastolic = data.get('diastolic_bp', 80)
        if int(systolic) < 90 or int(diastolic) <= 60:
            score += 1

        # 65 - Age >= 65
        age = data.get('age', 0)
        if int(age) >= 65:
            score += 1

        # Определение риска
        if scale_type == 'CURB65':
            if score <= 1:
                risk_level = 'low'
                recommendation = (
                    'Низкий риск летального исхода (<3%). '
                    'Рекомендовано амбулаторное лечение. '
                    'Возможна терапия пероральными антибиотиками.'
                )
            elif score == 2:
                risk_level = 'medium'
                recommendation = (
                    'Средний риск летального исхода (~9%). '
                    'Рекомендована госпитализация или тщательное амбулаторное наблюдение. '
                    'Рассмотреть внутривенную антибактериальную терапию.'
                )
            else:
                risk_level = 'high'
                recommendation = (
                    'Высокий риск летального исхода (15-40%). '
                    'Требуется срочная госпитализация. '
                    'При 4-5 баллах рассмотреть перевод в ОРИТ. '
                    'Необходима интенсивная терапия.'
                )
        else:  # CRB-65
            if score == 0:
                risk_level = 'low'
                recommendation = (
                    'Очень низкий риск летального исхода (<1%). '
                    'Амбулаторное лечение. '
                    'Пероральная антибактериальная терапия.'
                )
            elif score <= 2:
                risk_level = 'medium'
                recommendation = (
                    'Средний риск летального исхода (1-10%). '
                    'Рекомендована госпитализация для оценки состояния. '
                    'Рассмотреть парентеральную антибактериальную терапию.'
                )
            else:
                risk_level = 'high'
                recommendation = (
                    'Высокий риск летального исхода (>10%). '
                    'Срочная госпитализация. '
                    'Рассмотреть перевод в ОРИТ. '
                    'Интенсивная терапия и мониторинг.'
                )

        # Генерация AI-интерпретации
        interpretation = gigachat_service.generate_interpretation(
            scale_type=scale_type,
            score=score,
            risk_level=risk_level,
            confusion=data.get('confusion', False),
            urea_level=float(data.get('urea_level')) if data.get('urea_level') else None,
            respiratory_rate=int(respiratory_rate),
            systolic_bp=int(systolic),
            diastolic_bp=int(diastolic),
            age=int(age),
        )

        return Response({
            'score': score,
            'max_score': 5 if scale_type == 'CURB65' else 4,
            'risk_level': risk_level,
            'recommendation': recommendation,
            'interpretation': interpretation
        })
