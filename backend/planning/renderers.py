"""Negociacion HTTP de exportaciones: PDF en exito, JSON legible en errores."""

from rest_framework.renderers import JSONRenderer


class PDFRenderer(JSONRenderer):
    """Permite Accept: application/pdf en la accion de descarga.

    El exito es un HttpResponse binario, por lo que DRF no lo renderiza. Este
    metodo solo serializa errores de permisos, validacion o conflictos de version.
    Devolver esos errores como JSON mantiene el contrato del cliente React.
    """

    media_type = 'application/pdf'
    format = 'pdf'

    def render(self, data, accepted_media_type=None, renderer_context=None):
        if renderer_context and renderer_context.get('response') is not None:
            renderer_context['response']['Content-Type'] = 'application/json'
        return super().render(data, 'application/json', renderer_context)
