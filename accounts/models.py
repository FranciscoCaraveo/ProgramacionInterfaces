from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    def nombre_completo(self):
        """Nombre y apellidos; si no los tiene, el número de usuario."""
        nombre = self.get_full_name()
        if nombre:
            return nombre
        return self.username

    def __str__(self):
        return self.nombre_completo()


class IntentoFallido(models.Model):
    numero_de_usuario = models.CharField(max_length=150)
    direccion_ip = models.GenericIPAddressField(null=True, blank=True)
    fecha = models.DateTimeField(auto_now_add=True, db_index=True)

    def __str__(self):
        return f'{self.numero_de_usuario} ({self.fecha:%Y-%m-%d %H:%M:%S})'
