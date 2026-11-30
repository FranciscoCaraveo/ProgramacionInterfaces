from django.urls import path

from . import views

urlpatterns = [
    # Trabajador
    path('prueba/', views.prueba_inicio, name='prueba_inicio'),
    path('prueba/resultado/<int:pk>/', views.prueba_resultado, name='prueba_resultado'),

    # Administrador
    path('historial/', views.historial, name='historial'),
    path('users/<int:user_id>/historial/', views.historial, name='historial_usuario'),
    path('configuracion/', views.editar_configuracion, name='configuracion'),
]
