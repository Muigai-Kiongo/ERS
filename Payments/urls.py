from django.urls import path

from accounts import views
from .views import just_stk_push

urlpatterns = [
    path('send-stk/', views.just_stk_push, name='send_stk'),
    path('check-status/', views.check_payment_status, name='check_status'),
]