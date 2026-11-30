from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

urlpatterns = [
    path(
        'login/',
        auth_views.LoginView.as_view(
            template_name='accounts/login.html',
            redirect_authenticated_user=True,
        ),
        name='login',
    ),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('post-login/', views.post_login, name='post_login'),
    path('dashboard/', views.dashboard, name='dashboard'),

    path('users/', views.listado_user, name='listado_user'),
    path('register/', views.register_user, name='register_user'),
    path('users/<int:user_id>/edit/', views.edit_user, name='edit_user'),
    path('users/<int:pk>/delete/', views.delete_user, name='delete_user'),

    path('', views.home, name='home'),
]
