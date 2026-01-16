from django.urls import path, include
from rest_framework.routers import DefaultRouter

from .views import MeasurementViewSet, StatisticsView, CalculateView

router = DefaultRouter()
router.register('measurements', MeasurementViewSet, basename='measurement')

urlpatterns = [
    path('', include(router.urls)),
    path('statistics/', StatisticsView.as_view(), name='statistics'),
    path('calculate/', CalculateView.as_view(), name='calculate'),
]
