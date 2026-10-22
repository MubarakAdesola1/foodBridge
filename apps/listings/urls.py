from django.urls import path
from . import views

app_name = 'listings'

urlpatterns = [
    path('', views.listing_list, name='list'),
    path('create/', views.listing_create, name='create'),
    path('<int:pk>/', views.listing_detail, name='detail'),
    path('<int:pk>/edit/', views.listing_edit, name='edit'),
    path('<int:pk>/withdraw/', views.listing_withdraw, name='withdraw'),
    path('my-listings/', views.my_listings, name='my_listings'),
]

