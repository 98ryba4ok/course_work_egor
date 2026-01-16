from rest_framework import serializers
from .models import Measurement


class MeasurementSerializer(serializers.ModelSerializer):
    """Сериализатор для измерений CURB-65/CRB-65."""

    risk_level_display = serializers.CharField(
        source='get_risk_level_display',
        read_only=True
    )
    scale_type_display = serializers.CharField(
        source='get_scale_type_display',
        read_only=True
    )

    class Meta:
        model = Measurement
        fields = [
            'id', 'scale_type', 'scale_type_display',
            'confusion', 'urea_level', 'respiratory_rate',
            'systolic_bp', 'diastolic_bp', 'age',
            'score', 'risk_level', 'risk_level_display',
            'recommendation', 'interpretation', 'patient_note', 'created_at'
        ]
        read_only_fields = ['id', 'score', 'risk_level', 'recommendation', 'interpretation', 'created_at']

    def validate(self, attrs):
        scale_type = attrs.get('scale_type', 'CURB65')

        # Для CURB-65 требуется уровень мочевины
        if scale_type == 'CURB65':
            if attrs.get('urea_level') is None:
                raise serializers.ValidationError({
                    'urea_level': 'Для шкалы CURB-65 необходимо указать уровень мочевины.'
                })

        # Валидация возраста
        age = attrs.get('age', 0)
        if age < 0 or age > 150:
            raise serializers.ValidationError({
                'age': 'Укажите корректный возраст (0-150 лет).'
            })

        # Валидация частоты дыхания
        respiratory_rate = attrs.get('respiratory_rate', 0)
        if respiratory_rate < 0 or respiratory_rate > 100:
            raise serializers.ValidationError({
                'respiratory_rate': 'Укажите корректную частоту дыхания (0-100).'
            })

        # Валидация АД
        systolic = attrs.get('systolic_bp', 0)
        diastolic = attrs.get('diastolic_bp', 0)
        if systolic < 0 or systolic > 300:
            raise serializers.ValidationError({
                'systolic_bp': 'Укажите корректное систолическое давление.'
            })
        if diastolic < 0 or diastolic > 200:
            raise serializers.ValidationError({
                'diastolic_bp': 'Укажите корректное диастолическое давление.'
            })

        return attrs


class MeasurementListSerializer(serializers.ModelSerializer):
    """Сериализатор для списка измерений с полными данными для отображения."""

    risk_level_display = serializers.CharField(
        source='get_risk_level_display',
        read_only=True
    )
    scale_type_display = serializers.CharField(
        source='get_scale_type_display',
        read_only=True
    )

    class Meta:
        model = Measurement
        fields = [
            'id', 'scale_type', 'scale_type_display',
            'score', 'risk_level', 'risk_level_display',
            'age', 'respiratory_rate', 'systolic_bp', 'diastolic_bp',
            'recommendation', 'interpretation', 'patient_note',
            'created_at'
        ]


class StatisticsSerializer(serializers.Serializer):
    """Сериализатор для статистики."""

    total_measurements = serializers.IntegerField()
    average_score = serializers.FloatField()
    risk_distribution = serializers.DictField()
    measurements_by_date = serializers.ListField()
    curb65_count = serializers.IntegerField()
    crb65_count = serializers.IntegerField()
