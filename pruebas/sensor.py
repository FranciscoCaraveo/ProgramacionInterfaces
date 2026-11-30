"""
Sensor del alcoholímetro.

Hay dos sensores:
  - SensorSimulado: inventa lecturas. Sirve para probar el sistema sin Arduino.
  - SensorArduino:  lee el sensor MQ-3 conectado por USB y hace sonar el buzzer.

Cuál se usa lo decide SENSOR_TIPO en el archivo .env ('simulado' o 'arduino').
Las vistas y las pantallas no cambian: solo usan obtener_sensor().

Todo sensor tiene:
  - origen                   : texto que se guarda con cada prueba
  - simulado                 : True si las lecturas son inventadas
  - segundos_de_preparacion  : segundos que tarda en estar listo (la pantalla los muestra)
  - segundos_de_soplido      : segundos que el trabajador debe soplar
  - leer()                   : devuelve la lectura (un número) o lanza SensorError
  - avisar(resultado)        : hace sonar el buzzer según el resultado (si tiene)
"""
import random
import time

import serial
from django.conf import settings

from .models import Prueba


class SensorError(Exception):
    """El sensor no pudo dar una lectura (desconectado, sin respuesta, etc.)."""


# --------------------------------------------------------------------------
# Sensor simulado (sin Arduino)
# --------------------------------------------------------------------------
class SensorSimulado:
    origen = 'simulado'
    simulado = True
    segundos_de_preparacion = 0
    segundos_de_soplido = 3

    # Rangos de lecturas inventadas (el umbral por defecto es 400).
    LECTURA_LIMPIA_MINIMA = 120
    LECTURA_LIMPIA_MAXIMA = 330
    LECTURA_CON_ALCOHOL_MINIMA = 550
    LECTURA_CON_ALCOHOL_MAXIMA = 900

    def lectura_sin_alcohol(self):
        return random.randint(self.LECTURA_LIMPIA_MINIMA, self.LECTURA_LIMPIA_MAXIMA)

    def lectura_con_alcohol(self):
        return random.randint(self.LECTURA_CON_ALCOHOL_MINIMA, self.LECTURA_CON_ALCOHOL_MAXIMA)

    def leer(self, modo=None):
        """
        'modo' sirve para forzar el resultado en una demostración:
        'limpio', 'alcohol' o 'error'. Sin modo, el 85 % de las pruebas salen limpias.
        """
        if modo == 'error':
            raise SensorError('Sensor desconectado (simulado).')
        if modo == 'limpio':
            return self.lectura_sin_alcohol()
        if modo == 'alcohol':
            return self.lectura_con_alcohol()

        # Sin modo: casi siempre sin alcohol.
        if random.random() < 0.15:
            return self.lectura_con_alcohol()
        return self.lectura_sin_alcohol()

    def avisar(self, resultado):
        """El simulador no tiene buzzer: no hace nada."""


# --------------------------------------------------------------------------
# Sensor real: Arduino con MQ-3 y buzzer por USB
# --------------------------------------------------------------------------
class SensorArduino:
    """
    El Arduino (ver arduino/alcoholimetro/alcoholimetro.ino) envía una lectura
    cada 0.1 segundos y hace sonar el buzzer cuando se lo pedimos.

    Una prueba usa el puerto USB en dos momentos, SIN cerrarlo entre ellos
    (si se cerrara, el Arduino se reiniciaría y el pitido se cortaría):

      leer()    abre el puerto, espera a que el Arduino se reinicie, recibe las
                lecturas del tiempo de soplido y se queda con la MÁS ALTA.
      avisar()  le dice al Arduino si la prueba fue aprobada o reprobada para
                que suene el buzzer, espera a que termine y cierra el puerto.

    Cada petición de la página crea su propio SensorArduino (ver obtener_sensor).
    """
    origen = 'arduino'
    simulado = False
    segundos_de_preparacion = 2   # lo que tarda el Arduino en reiniciarse
    segundos_de_soplido = 3

    # Debe coincidir con la espera del programa del Arduino (100 ms = 10 por segundo).
    LECTURAS_POR_SEGUNDO = 10
    LECTURA_MAXIMA_POSIBLE = 1023   # el Arduino UNO lee de 0 a 1023

    # Letra que entiende el Arduino para cada resultado. Una prueba inválida
    # no suena: ahí el sensor falló y la pantalla ya muestra el error.
    LETRA_POR_RESULTADO = {
        Prueba.APROBADA: b'A',
        Prueba.REPROBADA: b'R',
    }
    # El Arduino envía la palabra LISTO cuando termina de sonar. Se esperan como
    # máximo estas líneas (a 10 por segundo son 10 segundos) antes de rendirse.
    MAXIMO_DE_LINEAS_ESPERANDO_LISTO = 100

    def __init__(self):
        self.lecturas_por_prueba = self.segundos_de_soplido * self.LECTURAS_POR_SEGUNDO
        self.puerto = None  # se abre en leer() y se cierra en avisar()

    # ----- Puerto USB -----
    def abrir_puerto(self):
        try:
            self.puerto = serial.Serial(settings.SENSOR_PUERTO, settings.SENSOR_VELOCIDAD, timeout=1)
        except serial.SerialException:
            raise SensorError(
                f'No se pudo usar el puerto {settings.SENSOR_PUERTO}. '
                '¿El Arduino está conectado y el Monitor Serie cerrado?'
            )

    def cerrar_puerto(self):
        if self.puerto is not None:
            self.puerto.close()
            self.puerto = None

    # ----- Medir -----
    def leer(self, modo=None):
        # 'modo' solo existe para el simulador; aquí se ignora.
        self.abrir_puerto()
        try:
            return self.leer_del_puerto(self.puerto)
        except serial.SerialException:
            self.cerrar_puerto()
            raise SensorError('Se perdió la conexión con el Arduino.')
        except SensorError:
            self.cerrar_puerto()
            raise

    def leer_del_puerto(self, puerto):
        """Recibe las lecturas del puerto y devuelve la más alta."""
        time.sleep(self.segundos_de_preparacion)  # el Arduino se está reiniciando
        puerto.reset_input_buffer()               # tira lo que haya llegado mientras tanto

        lectura_mas_alta = None
        for _numero_de_lectura in range(self.lecturas_por_prueba):
            linea = puerto.readline()

            if linea == b'':
                # Pasó 1 segundo sin que llegara nada: el Arduino no está enviando.
                raise SensorError('El Arduino dejó de enviar lecturas.')

            texto = linea.decode('ascii', errors='ignore').strip()
            if not texto.isdigit():
                continue  # línea incompleta o con ruido: se ignora

            lectura = int(texto)
            if lectura > self.LECTURA_MAXIMA_POSIBLE:
                continue  # un número imposible es ruido: se ignora
            if lectura_mas_alta is None or lectura > lectura_mas_alta:
                lectura_mas_alta = lectura

        if lectura_mas_alta is None:
            raise SensorError('El Arduino no envió lecturas válidas.')
        return lectura_mas_alta

    # ----- Buzzer -----
    def avisar(self, resultado):
        """Hace sonar el buzzer según el resultado y cierra el puerto."""
        if self.puerto is None:
            return  # la lectura falló y el puerto ya está cerrado: no hay nada que hacer

        letra = self.LETRA_POR_RESULTADO.get(resultado)
        if letra is not None:
            try:
                self.puerto.reset_input_buffer()
                self.puerto.write(letra)
                self.esperar_a_que_termine_de_sonar()
            except serial.SerialException:
                pass  # si falla el buzzer, no debe arruinarse la prueba

        self.cerrar_puerto()

    def esperar_a_que_termine_de_sonar(self):
        """
        Hay que esperar: si se cerrara el puerto con el buzzer sonando, el
        Arduino se reiniciaría y el pitido se cortaría.
        """
        for _numero_de_linea in range(self.MAXIMO_DE_LINEAS_ESPERANDO_LISTO):
            linea = self.puerto.readline()
            if linea == b'' or linea.strip() == b'LISTO':
                return  # terminó de sonar (o dejó de responder: no esperamos más)


# --------------------------------------------------------------------------
def obtener_sensor():
    """Devuelve el sensor que usa el sistema, según SENSOR_TIPO en el archivo .env."""
    if settings.SENSOR_TIPO == 'arduino':
        return SensorArduino()
    return SensorSimulado()
