"""Reglas de identidad y claves compartidas por los formularios de Django."""

from django.core.exceptions import ValidationError
from django.contrib.auth.password_validation import MinimumLengthValidator
from django.core.validators import RegexValidator
from django.utils.deconstruct import deconstructible


class SpanishMinimumLengthValidator(MinimumLengthValidator):
    """Conserva la validación de Django; la ayuda describe la regla, no un error."""

    def get_help_text(self):
        return f'La contraseña debe contener al menos {self.min_length} caracteres.'


@deconstructible
class SpacedUsernameValidator(RegexValidator):
    """Extiende los caracteres de Django con espacios normales entre palabras.

    No usar \\s: admitiria tabulaciones y saltos de linea en el identificador.
    Se conserva la distincion de mayusculas y espacios internos al autenticar.
    """

    regex = r'\A[\w.@+-]+(?: +[\w.@+-]+)*\Z'
    message = (
        'Escriba un nombre de usuario válido: letras, números, @/./+/-/_, '
        'y espacios entre palabras.'
    )
    flags = 0


class LetterAndNumberValidator:
    """Exige letra y digito; la longitud se configura en MinimumLengthValidator.

    Acepta letras Unicode en cualquier caso y digitos decimales. Los simbolos
    estan permitidos, pero no sustituyen ninguno de los dos requisitos.
    No se recorta ni se transforma la clave antes de validarla.
    """

    def validate(self, password, user=None):
        errors = []
        if not any(character.isalpha() for character in password):
            errors.append(ValidationError(
                'La contraseña debe contener al menos una letra (mayúscula o minúscula).',
                code='password_no_letter',
            ))
        if not any(character.isdecimal() for character in password):
            errors.append(ValidationError(
                'La contraseña debe contener al menos un número.',
                code='password_no_number',
            ))
        if errors:
            raise ValidationError(errors)

    def get_help_text(self):
        """Django muestra esta ayuda tanto en el alta como al cambiar la clave."""
        return 'La contraseña debe contener al menos una letra y al menos un número.'
