"""
Revisiones de acceso que se hacen al empezar cada vista.

Cada función devuelve:
  - None                -> la persona SÍ puede entrar; la vista continúa.
  - una respuesta       -> la persona NO puede entrar; la vista debe devolverla.

Así se usan en una vista:

    rechazo = revisar_que_es_administrador(request)
    if rechazo is not None:
        return rechazo
"""
from django.contrib.auth.views import redirect_to_login
from django.shortcuts import redirect, render


def responder_sin_permiso(request):
    """Muestra la pantalla de 'no tienes permiso' (error 403)."""
    return render(request, '403.html', status=403)


def revisar_que_inicio_sesion(request, pagina_de_entrada='login'):
    """Si nadie ha iniciado sesión, lo manda a la página de entrada."""
    if request.user.is_authenticated:
        return None
    return redirect(pagina_de_entrada)


def revisar_que_es_administrador(request):
    """Solo deja pasar a los administradores."""
    if not request.user.is_authenticated:
        # Lo mandamos al login y, al terminar, regresa a la página que quería ver.
        return redirect_to_login(request.get_full_path())
    if not request.user.is_staff:
        return responder_sin_permiso(request)
    return None
