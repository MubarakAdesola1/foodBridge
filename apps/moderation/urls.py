from django.urls import path
from . import views

app_name = 'moderation'

urlpatterns = [
    path('report/<int:listing_id>/', views.report_listing, name='report_listing'),
]

