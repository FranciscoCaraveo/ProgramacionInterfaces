from django.conf import settings
from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from pruebas.models import Prueba, obtener_configuracion
from pruebas.sensor import obtener_sensor

from . import intentos
from .accesos import (
    responder_sin_permiso,
    revisar_que_es_administrador,
    revisar_que_inicio_sesion,
)
from .forms import FormularioUsuario

User = get_user_model()

def obtener_ip(request):
    """Dirección del equipo desde donde se hizo la petición."""
    return request.META.get('REMOTE_ADDR', '')


def home(request):
    hay_trabajador_con_sesion = request.user.is_authenticated and not request.user.is_staff
    if request.method == 'GET' and hay_trabajador_con_sesion:
        logout(request)

    if request.method != 'POST':
        return render(request, 'accounts/home.html')

    numero_de_usuario = request.POST.get('username', '').strip()
    pin = request.POST.get('password', '').strip()
    direccion_ip = obtener_ip(request)

    if intentos.esta_bloqueado(numero_de_usuario, direccion_ip):
        messages.error(
            request,
            'Demasiados intentos fallidos. Espera unos minutos e inténtalo de nuevo.',
        )
        return render(request, 'accounts/home.html', status=429)

    usuario = authenticate(request, username=numero_de_usuario, password=pin)

    es_trabajador_valido = usuario is not None and not usuario.is_staff
    if not es_trabajador_valido:
        intentos.registrar_fallo(numero_de_usuario, direccion_ip)
        messages.error(request, 'Número de usuario o PIN incorrectos.')
        return render(request, 'accounts/home.html')

    intentos.borrar_fallos(numero_de_usuario)
    login(request, usuario)
    request.session.set_expiry(settings.KIOSK_SESSION_SECONDS)
    return redirect('prueba_inicio')


def post_login(request):
    rechazo = revisar_que_inicio_sesion(request)
    if rechazo is not None:
        return rechazo

    if request.user.is_staff:
        return redirect('dashboard')
    return redirect('prueba_inicio')


def dashboard(request):
    rechazo = revisar_que_inicio_sesion(request)
    if rechazo is not None:
        return rechazo
    if not request.user.is_staff:
        return redirect('prueba_inicio')

    pruebas_de_hoy = Prueba.objects.filter(fecha__date=timezone.localdate())
    sensor = obtener_sensor()

    return render(request, 'accounts/dashboard.html', {
        'total_hoy': pruebas_de_hoy.count(),
        'aprobadas_hoy': pruebas_de_hoy.filter(resultado=Prueba.APROBADA).count(),
        'reprobadas_hoy': pruebas_de_hoy.filter(resultado=Prueba.REPROBADA).count(),
        'invalidas_hoy': pruebas_de_hoy.filter(resultado=Prueba.INVALIDA).count(),
        'ultimas_pruebas': Prueba.objects.select_related('usuario')[:10],
        'trabajadores_activos': User.objects.filter(is_staff=False, is_active=True).count(),
        'sensor_origen': sensor.origen,
        'sensor_simulado': sensor.simulado,
        'umbral': obtener_configuracion().umbral_reprobacion,
    })

def puede_gestionar_usuario(quien_gestiona, usuario):
    """
    Dice si 'quien_gestiona' tiene permiso de editar o eliminar a 'usuario'.

      - El superusuario puede gestionar a cualquiera.
      - Un administrador normal puede gestionar a los trabajadores y su propia
        cuenta, pero no a otros administradores ni al superusuario.
    """
    if quien_gestiona.is_superuser:
        return True
    if usuario.pk == quien_gestiona.pk:
        return True
    es_administrador = usuario.is_staff or usuario.is_superuser
    return not es_administrador


def listado_user(request):
    rechazo = revisar_que_es_administrador(request)
    if rechazo is not None:
        return rechazo

    texto_buscado = request.GET.get('q', '').strip()

    usuarios = User.objects.all().order_by('-date_joined')
    if texto_buscado:
        usuarios = usuarios.filter(
            Q(username__icontains=texto_buscado)
            | Q(first_name__icontains=texto_buscado)
            | Q(last_name__icontains=texto_buscado)
            | Q(email__icontains=texto_buscado)
        )

    pagina = Paginator(usuarios, 25).get_page(request.GET.get('page'))

    filas = []
    for usuario in pagina:
        filas.append({
            'usuario': usuario,
            'puede_gestionar': puede_gestionar_usuario(request.user, usuario),
        })

    return render(request, 'accounts/listado.html', {
        'filas': filas,
        'page_obj': pagina,
        'q': texto_buscado,
    })


def register_user(request):
    rechazo = revisar_que_es_administrador(request)
    if rechazo is not None:
        return rechazo

    if request.method == 'POST':
        formulario = FormularioUsuario(request.POST, quien_edita=request.user)
        if formulario.is_valid():
            usuario_nuevo = formulario.save()
            messages.success(
                request, f'El usuario "{usuario_nuevo.username}" fue registrado correctamente.'
            )
            return redirect('listado_user')
    else:
        formulario = FormularioUsuario(quien_edita=request.user)

    return render(request, 'accounts/register.html', {'form': formulario})


def edit_user(request, user_id):
    rechazo = revisar_que_es_administrador(request)
    if rechazo is not None:
        return rechazo

    usuario = get_object_or_404(User, pk=user_id)
    if not puede_gestionar_usuario(request.user, usuario):
        return responder_sin_permiso(request)
    nombre_original = usuario.username

    if request.method == 'POST':
        formulario = FormularioUsuario(request.POST, instance=usuario, quien_edita=request.user)
        if formulario.is_valid():
            formulario.save()
            messages.success(
                request, f'La cuenta de "{usuario.username}" se actualizó correctamente.'
            )
            return redirect('listado_user')
    else:
        formulario = FormularioUsuario(instance=usuario, quien_edita=request.user)

    return render(request, 'accounts/edit_user.html', {
        'form': formulario,
        'target_username': nombre_original,
    })


def delete_user(request, pk):
    rechazo = revisar_que_es_administrador(request)
    if rechazo is not None:
        return rechazo

    if request.method != 'POST':
        return HttpResponseNotAllowed(['POST'])

    usuario = get_object_or_404(User, pk=pk)
    if not puede_gestionar_usuario(request.user, usuario):
        return responder_sin_permiso(request)

    if usuario.pk == request.user.pk:
        messages.error(request, 'No puedes eliminar tu propia cuenta.')
    elif usuario.pruebas.exists():
        messages.error(
            request,
            f'"{usuario.username}" tiene historial de pruebas y no se puede eliminar. '
            'Desactiva su cuenta en su lugar.',
        )
    else:
        nombre = usuario.username
        usuario.delete()
        messages.success(request, f'El usuario "{nombre}" fue eliminado.')

    return redirect('listado_user')
