from django import forms

from accounts.forms import dar_estilo_bootstrap

from .models import Configuracion, Prueba


class ConfiguracionForm(forms.ModelForm):
    class Meta:
        model = Configuracion
        fields = ['umbral_reprobacion']

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        dar_estilo_bootstrap(self)


class FiltroPruebasForm(forms.Form):
    """Filtros del historial. Ninguno es obligatorio."""
    q = forms.CharField(
        label='Trabajador', required=False,
        widget=forms.TextInput(attrs={'placeholder': 'Usuario o nombre'}),
    )
    desde = forms.DateField(
        label='Desde', required=False, widget=forms.DateInput(attrs={'type': 'date'}),
    )
    hasta = forms.DateField(
        label='Hasta', required=False, widget=forms.DateInput(attrs={'type': 'date'}),
    )
    resultado = forms.ChoiceField(
        label='Resultado', required=False, choices=[('', 'Todos')] + Prueba.RESULTADOS,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        dar_estilo_bootstrap(self)
