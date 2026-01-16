import logging
from django.conf import settings

logger = logging.getLogger(__name__)


class GigaChatService:
    """Service for generating CURB-65/CRB-65 interpretations using GigaChat API"""

    FACTOR_DESCRIPTIONS = {
        'confusion': 'Нарушение сознания (дезориентация во времени, месте или личности)',
        'urea_elevated': 'Повышенный уровень мочевины (> 7 ммоль/л)',
        'respiratory_elevated': 'Учащённое дыхание (ЧДД >= 30/мин)',
        'bp_low': 'Снижение артериального давления (систолическое < 90 или диастолическое <= 60 мм рт.ст.)',
        'age_65_plus': 'Возраст 65 лет и старше',
    }

    RISK_DESCRIPTIONS = {
        'low': {
            'CURB65': 'Низкий риск летального исхода (<3%)',
            'CRB65': 'Очень низкий риск летального исхода (<1%)',
        },
        'medium': {
            'CURB65': 'Средний риск летального исхода (~9%)',
            'CRB65': 'Средний риск летального исхода (1-10%)',
        },
        'high': {
            'CURB65': 'Высокий риск летального исхода (15-40%)',
            'CRB65': 'Высокий риск летального исхода (>10%)',
        },
    }

    def __init__(self):
        self.credentials = settings.GIGACHAT_CREDENTIALS
        self.client = None

    def _get_client(self):
        """Lazy initialization of GigaChat client"""
        if self.client is None and self.credentials:
            try:
                from gigachat import GigaChat
                self.client = GigaChat(
                    credentials=self.credentials,
                    scope="GIGACHAT_API_PERS",
                    model="GigaChat",
                    verify_ssl_certs=False,
                )
            except Exception as e:
                logger.error(f"Failed to initialize GigaChat client: {e}")
                self.client = None
        return self.client

    def generate_interpretation(
        self,
        scale_type: str,
        score: int,
        risk_level: str,
        confusion: bool,
        urea_level: float | None,
        respiratory_rate: int,
        systolic_bp: int,
        diastolic_bp: int,
        age: int,
    ) -> str:
        """
        Generate detailed interpretation using GigaChat API

        Args:
            scale_type: Type of scale (CURB65 or CRB65)
            score: Total score
            risk_level: Risk level (low, medium, high)
            confusion: Confusion status
            urea_level: Urea level in mmol/L (only for CURB-65)
            respiratory_rate: Respiratory rate per minute
            systolic_bp: Systolic blood pressure
            diastolic_bp: Diastolic blood pressure
            age: Patient age

        Returns:
            Detailed interpretation text
        """
        # Build factors dictionary
        factors = self._build_factors(
            scale_type, confusion, urea_level, respiratory_rate,
            systolic_bp, diastolic_bp, age
        )

        client = self._get_client()

        if not client:
            return self._get_fallback_interpretation(scale_type, factors, score, risk_level)

        # Build list of positive factors
        positive_factors = [
            self.FACTOR_DESCRIPTIONS[key]
            for key, value in factors.items()
            if value
        ]

        factors_text = "\n".join(f"- {f}" for f in positive_factors) if positive_factors else "Факторы риска отсутствуют"

        max_score = 5 if scale_type == 'CURB65' else 4
        risk_desc = self.RISK_DESCRIPTIONS.get(risk_level, {}).get(scale_type, f"Уровень риска: {risk_level}")

        prompt = f"""Ты — медицинский консультант. Пациенту рассчитан балл по шкале {scale_type} для оценки тяжести внебольничной пневмонии.

Результаты:
- Балл {scale_type}: {score} из {max_score}
- Уровень риска: {risk_desc}

Параметры пациента:
- Возраст: {age} лет
- Систолическое АД: {systolic_bp} мм рт.ст.
- Диастолическое АД: {diastolic_bp} мм рт.ст.
- Частота дыхания: {respiratory_rate}/мин
{f'- Уровень мочевины: {urea_level} ммоль/л' if scale_type == 'CURB65' and urea_level is not None else ''}
- Нарушение сознания: {'Да' if confusion else 'Нет'}

Выявленные факторы риска:
{factors_text}

Напиши краткую (3-5 предложений) персонализированную интерпретацию результатов для врача. Укажи:
1. Что означает данный балл по шкале {scale_type}
2. На какие выявленные факторы обратить внимание
3. Рекомендации по тактике ведения пациента (амбулаторно/госпитализация/ОРИТ)

Отвечай на русском языке, профессиональным медицинским языком."""

        try:
            response = self.client.chat(prompt)
            interpretation = response.choices[0].message.content
            return interpretation.strip()
        except Exception as e:
            logger.error(f"GigaChat API error: {e}")
            return self._get_fallback_interpretation(scale_type, factors, score, risk_level)

    def _build_factors(
        self,
        scale_type: str,
        confusion: bool,
        urea_level: float | None,
        respiratory_rate: int,
        systolic_bp: int,
        diastolic_bp: int,
        age: int,
    ) -> dict:
        """Build factors dictionary based on measurement data"""
        factors = {
            'confusion': confusion,
            'respiratory_elevated': respiratory_rate >= 30,
            'bp_low': systolic_bp < 90 or diastolic_bp <= 60,
            'age_65_plus': age >= 65,
        }

        # Urea only for CURB-65
        if scale_type == 'CURB65' and urea_level is not None:
            factors['urea_elevated'] = urea_level > 7

        return factors

    def _get_fallback_interpretation(
        self,
        scale_type: str,
        factors: dict,
        score: int,
        risk_level: str
    ) -> str:
        """Fallback interpretation when GigaChat is unavailable"""
        positive_factors = [
            self.FACTOR_DESCRIPTIONS[key]
            for key, value in factors.items()
            if value
        ]

        max_score = 5 if scale_type == 'CURB65' else 4

        interpretations = {
            'low': {
                'CURB65': (
                    f"Балл CURB-65: {score}/{max_score}. Низкий риск летального исхода (<3%). "
                    "Пациент может получать лечение амбулаторно. "
                    "Рекомендуется пероральная антибактериальная терапия и динамическое наблюдение."
                ),
                'CRB65': (
                    f"Балл CRB-65: {score}/{max_score}. Очень низкий риск летального исхода (<1%). "
                    "Амбулаторное лечение является предпочтительным. "
                    "Назначение пероральных антибиотиков с контрольным осмотром через 48-72 часа."
                ),
            },
            'medium': {
                'CURB65': (
                    f"Балл CURB-65: {score}/{max_score}. Умеренный риск летального исхода (~9%). "
                    "Рекомендуется госпитализация в терапевтическое отделение. "
                    "Рассмотреть внутривенную антибактериальную терапию."
                ),
                'CRB65': (
                    f"Балл CRB-65: {score}/{max_score}. Умеренный риск летального исхода (1-10%). "
                    "Показана госпитализация для дополнительного обследования и лечения. "
                    "Парентеральная антибактериальная терапия."
                ),
            },
            'high': {
                'CURB65': (
                    f"Балл CURB-65: {score}/{max_score}. Высокий риск летального исхода (15-40%). "
                    "Требуется срочная госпитализация. При 4-5 баллах рассмотреть перевод в ОРИТ. "
                    "Интенсивная терапия и тщательный мониторинг витальных функций."
                ),
                'CRB65': (
                    f"Балл CRB-65: {score}/{max_score}. Высокий риск летального исхода (>10%). "
                    "Срочная госпитализация обязательна. Рассмотреть необходимость интенсивной терапии. "
                    "Постоянный мониторинг состояния пациента."
                ),
            },
        }

        base_text = interpretations.get(risk_level, {}).get(
            scale_type,
            f"Балл {scale_type}: {score}/{max_score}."
        )

        if positive_factors:
            factors_text = " Выявленные факторы риска: " + "; ".join(positive_factors) + "."
            return base_text + factors_text

        return base_text


gigachat_service = GigaChatService()
