from django.urls import path
from . import views, report_views

urlpatterns = [
    path('mine/', views.my_bookings, name='my_bookings'),
    path('requests/', views.provider_requests, name='provider_requests'),
    path('report/', report_views.report_page, name='report'),
    path('report/pdf/', report_views.report_pdf, name='report_pdf'),
    path('new/<int:provider_id>/', views.booking_create, name='booking_create'),
    path('<int:pk>/status/', views.update_status, name='update_status'),
]