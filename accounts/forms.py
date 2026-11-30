from django import forms
from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

User = get_user_model()


def dar_estilo_bootstrap(formulario):
    """Le pone a cada campo del formulario las clases de Bootstrap (para que se vea bien)."""
    for campo in formulario.fields.values():
        if isinstance(campo.widget, forms.CheckboxInput):
            clase = 'form-check-input'
        elif isinstance(campo.widget, forms.Select):
            clase = 'form-select'
        else:
            clase = 'form-control'
        campo.widget.attrs['class'] = clase


class FormularioUsuario(forms.ModelForm):
    secreto = forms.CharField(
        label='PIN (trabajador) o contraseña (administrador)',
        required=False,
        strip=False,
        widget=forms.PasswordInput(attrs={'autocomplete': 'new-password'}),
    )

    class Meta:
        model = User
        fields = ['username', 'first_name', 'last_name', 'email', 'is_staff', 'is_active']
        labels = {
            'username': 'Número de usuario',
            'first_name': 'Nombre(s)',
            'last_name': 'Apellidos',
            'email': 'Correo electrónico',
            'is_staff': 'Es administrador',
            'is_active': 'Cuenta activa',
        }

    def __init__(self, *args, quien_edita, **kwargs):
        super().__init__(*args, **kwargs)

        es_usuario_nuevo = self.instance.pk is None
        es_su_propia_cuenta = self.instance.pk == quien_edita.pk

        if not quien_edita.is_superuser:
            del self.fields['is_staff']

        if es_usuario_nuevo:
            del self.fields['is_active']

        if es_su_propia_cuenta:
            for nombre_del_campo in ('is_staff', 'is_active'):
                if nombre_del_campo in self.fields:
                    self.fields[nombre_del_campo].disabled = True

        self.fields['secreto'].required = es_usuario_nuevo
        if not es_usuario_nuevo:
            self.fields['secreto'].label = 'Nuevo PIN o contraseña (déjalo vacío para no cambiarlo)'
        self.fields['secreto'].help_text = (
            f'Trabajador: PIN de {settings.PIN_MIN_DIGITOS} a {settings.PIN_MAX_DIGITOS} dígitos. '
            'Administrador: contraseña segura (mínimo 8 caracteres, no solo números).'
        )

        dar_estilo_bootstrap(self)

    def sera_administrador(self):
        campo = self.fields.get('is_staff')
        puede_cambiar_el_rol = campo is not None and not campo.disabled
        if puede_cambiar_el_rol:
            return bool(self.cleaned_data.get('is_staff'))
        return self.instance.is_staff

    def revisar_pin(self, pin):
        minimo = settings.PIN_MIN_DIGITOS
        maximo = settings.PIN_MAX_DIGITOS
        son_solo_numeros = pin.isascii() and pin.isdigit()
        tiene_el_largo_correcto = minimo <= len(pin) <= maximo
        if not (son_solo_numeros and tiene_el_largo_correcto):
            self.add_error(
                'secreto',
                f'El PIN debe tener entre {minimo} y {maximo} dígitos (solo números).',
            )

    def revisar_contrasena(self, contrasena):
        usuario_de_prueba = User(
            username=self.cleaned_data.get('username', ''),
            first_name=self.cleaned_data.get('first_name', ''),
            last_name=self.cleaned_data.get('last_name', ''),
            email=self.cleaned_data.get('email', ''),
        )
        try:
            validate_password(contrasena, user=usuario_de_prueba)
        except ValidationError as error:
            self.add_error('secreto', error)

    def clean(self):
        datos = super().clean()
        secreto = datos.get('secreto', '')
        sera_administrador = self.sera_administrador()
        era_administrador = self.instance.is_staff

        if secreto == '':
            if sera_administrador and not era_administrador:
                self.add_error('secreto', 'Escribe una contraseña para el nuevo administrador.')
            return datos

        if sera_administrador:
            self.revisar_contrasena(secreto)
        else:
            self.revisar_pin(secreto)
        return datos

    def save(self, commit=True):
        usuario = super().save(commit=False)
        secreto = self.cleaned_data.get('secreto')
        if secreto:
            usuario.set_password(secreto)
        if commit:
            usuario.save()
        return usuario