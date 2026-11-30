from django.contrib import admin

from .models import Configuracion, Prueba


class PruebaAdmin(admin.ModelAdmin):
    list_display = ('fecha', 'usuario', 'resultado', 'valor_crudo', 'umbral_usado', 'origen_sensor')
    list_filter = ('resultado', 'origen_sensor')
    search_fields = ('usuario__username', 'usuario__first_name', 'usuario__last_name')
    date_hierarchy = 'fecha'

    # El historial es un registro oficial: desde el admin de Django solo se puede
    # consultar, nunca crear, modificar ni borrar pruebas.
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


admin.site.register(Prueba, PruebaAdmin)
admin.site.register(Configuracion)
