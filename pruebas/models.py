from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Configuracion(models.Model):
    """
    Ajustes que puede cambiar el administrador. Solo hay una fila.

    El sensor MQ-3 entrega una lectura analógica cruda (0-1023 en un Arduino
    UNO). Esa lectura NO son mg/L de alcohol: es un valor relativo que depende
    del sensor y de su calibración. Por eso el umbral se expresa en ese mismo
    valor crudo y se ajusta calibrando el sensor.
    """
    UMBRAL_POR_DEFECTO = 400

    umbral_reprobacion = models.PositiveSmallIntegerField(
        'Umbral de reprobación (lectura cruda)',
        default=UMBRAL_POR_DEFECTO,
        validators=[MinValueValidator(1), MaxValueValidator(1023)],
        help_text='Una lectura igual o mayor a este valor reprueba la prueba (0-1023).',
    )
    actualizado = models.DateTimeField(auto_now=True)
    actualizado_por = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True,
        on_delete=models.SET_NULL, related_name='+',
    )

    class Meta:
        verbose_name = 'configuración'
        verbose_name_plural = 'configuración'

    def __str__(self):
        return f'Umbral: {self.umbral_reprobacion}'


class Prueba(models.Model):
    APROBADA = 'APROBADA'
    REPROBADA = 'REPROBADA'
    INVALIDA = 'INVALIDA'
    RESULTADOS = [
        (APROBADA, 'Aprobada'),
        (REPROBADA, 'Reprobada'),
        (INVALIDA, 'Inválida'),
    ]

    # PROTECT: no se puede borrar a un trabajador que tenga historial.
    # Para dejar de usarlo se desactiva (is_active=False).
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='pruebas',
    )
    fecha = models.DateTimeField(auto_now_add=True, db_index=True)
    valor_crudo = models.PositiveSmallIntegerField(
        null=True, blank=True, help_text='Lectura del sensor; vacío si la prueba fue inválida.',
    )
    umbral_usado = models.PositiveSmallIntegerField(
        help_text='Umbral vigente en el momento de la prueba (el umbral puede cambiar después).',
    )
    resultado = models.CharField(max_length=10, choices=RESULTADOS, db_index=True)
    origen_sensor = models.CharField(max_length=30, default='simulado')
    detalle = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ['-fecha']

    def __str__(self):
        return f'{self.usuario} - {self.get_resultado_display()} ({self.fecha:%Y-%m-%d %H:%M})'


def obtener_configuracion():
    """
    Devuelve la configuración del sistema. Solo existe una (la número 1);
    si todavía no se ha creado, se crea con los valores por defecto.
    """
    configuracion, _creada = Configuracion.objects.get_or_create(pk=1)
    return configuracion


def calcular_resultado(valor_crudo, umbral):
    """Una lectura igual o mayor al umbral reprueba; menor, aprueba."""
    if valor_crudo >= umbral:
        return Prueba.REPROBADA
    return Prueba.APROBADA
