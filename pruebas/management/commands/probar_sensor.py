"""
Prueba el sensor Arduino y el buzzer desde la terminal, sin usar la página web.

Uso:
    python manage.py probar_sensor
    python manage.py probar_sensor --veces 5

Sirve para comprobar el cable, el puerto, el sensor y el buzzer por separado del resto
del sistema. NO guarda nada en el historial.
"""
from django.core.management.base import BaseCommand

from pruebas.models import calcular_resultado, obtener_configuracion
from pruebas.sensor import SensorArduino, SensorError


class Command(BaseCommand):
    help = 'Prueba el sensor Arduino sin usar la página web (no guarda nada en el historial).'

    def add_arguments(self, parser):
        parser.add_argument('--veces', type=int, default=3, help='Cuántas pruebas hacer (por defecto 3).')

    def handle(self, *args, **opciones):
        sensor = SensorArduino()
        umbral = obtener_configuracion().umbral_reprobacion

        self.stdout.write(f'Umbral actual: {umbral} (una lectura igual o mayor reprueba)')
        self.stdout.write('Antes de empezar, cierra el Monitor Serie del Arduino IDE.\n')

        for numero_de_prueba in range(1, opciones['veces'] + 1):
            input(f'Prueba {numero_de_prueba}: presiona Enter y sopla cuando lo indique '
                  f'(dura {sensor.segundos_de_soplido} segundos)... ')
            self.stdout.write('  Midiendo...')

            try:
                lectura = sensor.leer()
            except SensorError as error:
                self.stdout.write(self.style.ERROR(f'  Error: {error}\n'))
                continue

            resultado = calcular_resultado(lectura, umbral)
            self.stdout.write(f'  Lectura más alta: {lectura}  ->  {resultado}')

            self.stdout.write('  Sonando el buzzer...\n')
            sensor.avisar(resultado)
