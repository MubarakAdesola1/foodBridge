from django.urls import path
from . import views

app_name = 'reservations'

urlpatterns = [
    path('create/<int:listing_id>/', views.create_reservation, name='create'),
    path('<int:pk>/confirm/', views.confirm_collection, name='confirm'),
    path('<int:pk>/cancel/', views.cancel_reservation, name='cancel'),
    path('my-reservations/', views.my_reservations, name='my_reservations'),
]

