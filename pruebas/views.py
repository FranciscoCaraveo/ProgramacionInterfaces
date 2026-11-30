import csv

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.accesos import revisar_que_es_administrador, revisar_que_inicio_sesion

from .forms import ConfiguracionForm, FiltroPruebasForm
from .models import Prueba, calcular_resultado, obtener_configuracion
from .sensor import SensorError, obtener_sensor

User = get_user_model()

# Segundos que se muestra el resultado antes de volver solo a la pantalla inicial.
SEGUNDOS_PARA_VOLVER_AL_INICIO = 10


def prueba_inicio(request):
    """
    Pantalla de la prueba.
    Al presionar "Iniciar prueba" (POST) se lee el sensor, se guarda la
    prueba y se muestra el resultado.
    """
    rechazo = revisar_que_inicio_sesion(request, 'home')
    if rechazo is not None:
        return rechazo
    if request.user.is_staff:
        return redirect('dashboard')

    sensor = obtener_sensor()

    if request.method != 'POST':
        return render(request, 'pruebas/prueba.html', {
            'sensor_simulado': sensor.simulado,
            'segundos_de_preparacion': sensor.segundos_de_preparacion,
            'segundos_de_soplido': sensor.segundos_de_soplido,
        })

    umbral = obtener_configuracion().umbral_reprobacion

    # Los botones de "simular" solo funcionan si el sensor es el simulado.
    modo_de_simulacion = None
    if sensor.simulado:
        modo_de_simulacion = request.POST.get('simular')

    valor_crudo = None
    detalle = ''
    try:
        valor_crudo = sensor.leer(modo_de_simulacion)
        resultado = calcular_resultado(valor_crudo, umbral)
    except SensorError as error:
        resultado = Prueba.INVALIDA
        detalle = str(error)

    prueba = Prueba.objects.create(
        usuario=request.user,
        valor_crudo=valor_crudo,
        umbral_usado=umbral,
        resultado=resultado,
        origen_sensor=sensor.origen,
        detalle=detalle,
    )

    # Con el Arduino hace sonar el buzzer (aprobada o reprobada). Se hace después
    # de guardar la prueba: si el buzzer fallara, la prueba ya quedó registrada.
    sensor.avisar(resultado)

    return redirect('prueba_resultado', pk=prueba.pk)


def prueba_resultado(request, pk):
    rechazo = revisar_que_inicio_sesion(request, 'home')
    if rechazo is not None:
        return rechazo

    # Cada trabajador solo puede ver sus propias pruebas.
    prueba = get_object_or_404(Prueba, pk=pk, usuario=request.user)
    return render(request, 'pruebas/resultado.html', {
        'prueba': prueba,
        'segundos': SEGUNDOS_PARA_VOLVER_AL_INICIO,
    })


# --------------------------------------------------------------------------
# Historial (solo administradores)
# --------------------------------------------------------------------------
def filtrar_pruebas(request, trabajador=None):
    """
    Devuelve las pruebas que cumplen los filtros de la pantalla, y el
    formulario de filtros. Si se indica un trabajador, solo sus pruebas.
    """
    formulario = FiltroPruebasForm(request.GET)

    pruebas = Prueba.objects.select_related('usuario')
    if trabajador is not None:
        pruebas = pruebas.filter(usuario=trabajador)

    if formulario.is_valid():
        texto = formulario.cleaned_data['q']
        fecha_desde = formulario.cleaned_data['desde']
        fecha_hasta = formulario.cleaned_data['hasta']
        resultado = formulario.cleaned_data['resultado']

        if texto:
            # Q(...) | Q(...) significa "esto O esto".
            pruebas = pruebas.filter(
                Q(usuario__username__icontains=texto)
                | Q(usuario__first_name__icontains=texto)
                | Q(usuario__last_name__icontains=texto)
            )
        if fecha_desde:
            pruebas = pruebas.filter(fecha__date__gte=fecha_desde)
        if fecha_hasta:
            pruebas = pruebas.filter(fecha__date__lte=fecha_hasta)
        if resultado:
            pruebas = pruebas.filter(resultado=resultado)

    return pruebas, formulario


def filtros_para_la_url(request):
    """Los filtros puestos en pantalla, como texto de la dirección, sin el número de página."""
    parametros = request.GET.copy()
    parametros.pop('page', None)
    return parametros.urlencode()


def buscar_trabajador(user_id):
    """Devuelve el trabajador con ese número, o None si no se pidió ninguno."""
    if user_id is None:
        return None
    return get_object_or_404(User, pk=user_id)


def historial(request, user_id=None):
    rechazo = revisar_que_es_administrador(request)
    if rechazo is not None:
        return rechazo

    trabajador = buscar_trabajador(user_id)
    pruebas, formulario = filtrar_pruebas(request, trabajador)
    pagina = Paginator(pruebas, 20).get_page(request.GET.get('page'))

    return render(request, 'pruebas/historial.html', {
        'page_obj': pagina,
        'form': formulario,
        'usuario': trabajador,
        'filtros_url': filtros_para_la_url(request),
    })


def proteger_celda_csv(valor):
    """
    Si un texto empieza con = + - o @, Excel lo toma como fórmula (y alguien
    podría aprovecharlo). Poniéndole un apóstrofo al inicio se vuelve texto normal.
    """
    texto = '' if valor is None else str(valor)
    if texto.startswith(('=', '+', '-', '@')):
        return "'" + texto
    return texto

# --------------------------------------------------------------------------
# Configuración (solo administradores)
# --------------------------------------------------------------------------
def editar_configuracion(request):
    rechazo = revisar_que_es_administrador(request)
    if rechazo is not None:
        return rechazo

    ajustes = obtener_configuracion()

    if request.method == 'POST':
        formulario = ConfiguracionForm(request.POST, instance=ajustes)
        if formulario.is_valid():
            ajustes = formulario.save(commit=False)
            ajustes.actualizado_por = request.user  # queda registrado quién lo cambió
            ajustes.save()
            messages.success(request, 'La configuración se guardó. Aplica a las pruebas nuevas.')
            return redirect('configuracion')
    else:
        formulario = ConfiguracionForm(instance=ajustes)

    return render(request, 'pruebas/configuracion.html', {'form': formulario, 'config': ajustes})
