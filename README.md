# Sistema MQ-3 (alcoholímetro)

Proyecto Django para controlar pruebas de alcoholimetría con un sensor Arduino MQ-3.
**Estado actual:** toda la lógica funciona en la PC con un **sensor simulado**.
El Arduino se conecta después sin tocar vistas ni plantillas.

## Puesta en marcha

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows   (Linux/Mac: source .venv/bin/activate)
pip install -r requirements.txt
copy .env.example .env          # Linux/Mac: cp .env.example .env
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

> Este proyecto usa un modelo de usuario propio (`accounts.User`). Si tenías un
> `db.sqlite3` anterior, bórralo y vuelve a correr `migrate`.

Pruebas automáticas: `python manage.py test`

## Cómo funciona

**Trabajador** (`/`)
1. Escribe número de usuario y PIN.
2. Pasa a `/prueba/`, presiona "Iniciar prueba" y sopla durante la cuenta regresiva.
3. Ve el resultado:
   - **Aprobada:** puede continuar. A los 10 s vuelve solo al inicio (o con "Terminar").
   - **Reprobada:** no puede continuar, avisa al supervisor. También vuelve al inicio.
   - **Inválida** (error del sensor): puede repetir la prueba.
4. Al volver al inicio la sesión del trabajador se cierra, así el siguiente empieza limpio.

**Administrador** (`/login/`)
- Panel con pruebas del día, aprobadas/reprobadas/inválidas y últimas lecturas.
- CRUD de personal (`/users/`): buscar, crear, editar, cambiar PIN, desactivar, eliminar.
- Historial general y por trabajador, con filtros por nombre, fechas y resultado, y exportación a CSV.
- Configuración del umbral de reprobación.

## Reglas importantes

- **PIN:** los trabajadores usan un PIN de 4 a 6 dígitos (ver `PIN_MIN_DIGITOS` / `PIN_MAX_DIGITOS` en `settings.py`).
  Los administradores usan contraseña normal (con los validadores de Django).
- **Intentos:** 5 fallos con un mismo usuario bloquean el acceso 5 minutos (`accounts/intentos.py`).
- **Permisos:** un administrador normal solo gestiona trabajadores. Solo el superusuario crea o modifica administradores.
  Nadie puede desactivarse, quitarse el rol ni eliminarse a sí mismo.
- **Historial protegido:** un trabajador con pruebas no se puede eliminar; se desactiva. Cada prueba guarda el umbral
  vigente en ese momento, así cambiar el umbral no altera resultados anteriores.
- **Lectura del sensor:** el MQ-3 da un valor relativo (0-1023), no mg/L. El umbral se define calibrando el sensor.
  Una lectura **igual o mayor** al umbral reprueba.

## Conectar el Arduino

El programa del Arduino está en `arduino/alcoholimetro/alcoholimetro.ino`.

**1. Conexiones** (módulo MQ-3 de 4 pines)

| Módulo MQ-3 | Arduino |
|---|---|
| VCC | 5V |
| GND | GND |
| AOUT | A0 |

La salida D0 no se usa.

| Buzzer activo | Arduino |
|---|---|
| (+) o S | pin 8 |
| (−) | GND |

Si tu módulo de buzzer tiene 3 pines (S, +, −): S va al pin 8, + a 5V y − a GND.
Un buzzer **activo** suena solo al conectarlo a la corriente; uno **pasivo** necesita `tone()`
(el cambio está explicado en un comentario dentro del programa del Arduino).

**2. Subir el programa**
1. Abre `alcoholimetro.ino` con el Arduino IDE.
2. Elige tu placa y su puerto en el menú *Herramientas* y presiona *Subir*.
3. Abre el *Monitor Serie* (velocidad 9600): deben aparecer números de 0 a 1023, uno por línea.
   Para verlos con texto (`Lectura:312`) o en gráfica (*Serial Plotter*), pon `MOSTRAR_TEXTO = true` en el programa
   y vuélvelo a subir. Para usar el sistema Django déjalo en `false`.
4. **Cierra el Monitor Serie.** Solo un programa puede usar el puerto a la vez.

**3. Activarlo en el sistema**
1. `pip install -r requirements.txt` (incluye `pyserial`; ver la nota de abajo sobre su nombre).
2. En el archivo `.env`:
   ```
   SENSOR_TIPO=arduino
   SENSOR_PUERTO=COM3
   ```
   El puerto es el que viste en el Arduino IDE (en Windows `COM3`, `COM4`...; en Linux `/dev/ttyACM0`).
3. Reinicia el servidor. En el panel, el sensor aparecerá como "Sensor real (arduino)" y los botones de simulación desaparecen.

**Cómo funciona una prueba con el Arduino**
1. El trabajador presiona "Iniciar prueba". El sistema abre el puerto USB y espera 2 s (el Arduino se reinicia al abrirse).
2. La pantalla muestra "Preparando el sensor…" y luego "¡Sopla ahora!" con una cuenta de 3 s.
3. En esos 3 s el sistema recibe unas 30 lecturas y se queda con la **más alta**.
4. Esa lectura se compara con el umbral y la prueba se guarda como aprobada o reprobada.
5. El sistema le dice al Arduino el resultado y suena el buzzer:
   - **Aprobada:** 2 pitidos cortos.
   - **Reprobada:** 3 pitidos largos.
   - **Inválida** (el sensor falló): no suena; la pantalla muestra el error.
6. Cuando el Arduino termina de sonar (avisa con `LISTO`), el sistema cierra el puerto y muestra el resultado.

El puerto no se cierra entre la lectura y el buzzer a propósito: cerrar el puerto reinicia el Arduino y cortaría el pitido.
Por eso el resultado aparece en pantalla cuando termina de sonar (entre 1 y 2 segundos después de soplar).

**Sobre el nombre `pyserial` / `serial`**
La librería se instala con `pip install pyserial` pero se usa en el código con `import serial`: es la misma librería,
solo que el paquete y el módulo tienen nombres distintos. **No instales `pip install serial`**: es otro paquete
distinto, y el sistema fallaría con el error `module 'serial' has no attribute 'Serial'`.
Si ya lo instalaste por error: `pip uninstall serial pyserial` y luego `pip install pyserial`.
Para comprobarlo: `python -c "import serial; print(serial.__version__)"`.

**Probar el sensor sin la página web**

```bash
python manage.py probar_sensor
```

Pide que soples, mide, muestra la lectura más alta, si habría aprobado o reprobado, y hace sonar el buzzer. No guarda nada en el historial.
Sirve para separar problemas: si funciona aquí pero no en la página, el problema no es el cable ni el sensor.

**Calibración y precalentamiento**
- El MQ-3 necesita calentarse. La primera vez conviene dejarlo encendido varias horas (muchas hojas de datos
  recomiendan hasta 24 h); después, unos minutos antes de usarlo. Si no, las lecturas son inestables.
- El valor es relativo, no mg/L. Para elegir el umbral: mira en el Monitor Serie la lectura en aire limpio,
  luego la lectura al acercar un algodón con alcohol, y pon el umbral entre ambas en
  *Panel > Configuración*. Recuerda cerrar el Monitor Serie después.

## Cómo está escrito el código

Se busca que sea fácil de leer:

- Las vistas empiezan con una revisión de acceso explícita (`accounts/accesos.py`) y siguen paso a paso,
  sin decoradores (`@...`).
- Los nombres de variables dicen qué contienen (`numero_de_usuario`, `pruebas_de_hoy`, `umbral`).
- Los comentarios explican el **porqué** de cada paso.

## Estructura

- `accounts/`: usuarios, entrada del trabajador, login del administrador, gestión de personal, panel.
  - `accesos.py`: revisiones de quién puede entrar a cada pantalla.
  - `intentos.py`: bloqueo por intentos fallidos.
  - `forms.py`: formulario de usuarios (PIN para trabajadores, contraseña para administradores).
- `pruebas/`: modelos `Prueba` y `Configuracion`, sensor (simulado y Arduino), flujo de la prueba, historial y exportación.
- `arduino/`: programa que se sube al Arduino.
- `config/`: ajustes. Los valores delicados salen del archivo `.env`.
