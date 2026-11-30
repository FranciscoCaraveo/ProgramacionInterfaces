"""
Bloqueo de quien falla muchas veces el usuario o el PIN.

Un PIN de 4 dígitos solo tiene 10,000 combinaciones: sin este límite alguien
podría probarlas todas en pocos minutos.

La idea es simple: cada fallo se guarda en la base de datos, y si en los
últimos minutos hay demasiados fallos, se bloquea el acceso.
"""
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from .models import IntentoFallido


def normalizar(numero_de_usuario):
    """Quita espacios y mayúsculas para que 'ANA ' y 'ana' cuenten como el mismo."""
    return numero_de_usuario.strip().lower()


def esta_bloqueado(numero_de_usuario, direccion_ip):
    """True si ese usuario, o ese equipo, ya falló demasiadas veces hace poco."""
    inicio_del_periodo = timezone.now() - timedelta(seconds=settings.LOGIN_BLOQUEO_SEGUNDOS)
    fallos_recientes = IntentoFallido.objects.filter(fecha__gte=inicio_del_periodo)

    fallos_del_usuario = fallos_recientes.filter(
        numero_de_usuario=normalizar(numero_de_usuario)
    ).count()
    fallos_del_equipo = fallos_recientes.filter(direccion_ip=direccion_ip).count()

    demasiados_del_usuario = fallos_del_usuario >= settings.LOGIN_MAX_INTENTOS_USUARIO
    demasiados_del_equipo = fallos_del_equipo >= settings.LOGIN_MAX_INTENTOS_IP
    return demasiados_del_usuario or demasiados_del_equipo


def registrar_fallo(numero_de_usuario, direccion_ip):
    """Guarda un intento fallido."""
    IntentoFallido.objects.create(
        numero_de_usuario=normalizar(numero_de_usuario),
        direccion_ip=direccion_ip or None,
    )
    # De paso, borramos los fallos de más de un día para que la tabla no crezca.
    hace_un_dia = timezone.now() - timedelta(days=1)
    IntentoFallido.objects.filter(fecha__lt=hace_un_dia).delete()


def borrar_fallos(numero_de_usuario):
    """Cuando alguien entra bien, se le perdonan los fallos anteriores."""
    IntentoFallido.objects.filter(numero_de_usuario=normalizar(numero_de_usuario)).delete()
