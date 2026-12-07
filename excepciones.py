"""Excepciones personalizadas del sistema Alfa Gas."""


class AlfaGasError(Exception):
    """Excepción base para errores controlados dentro del sistema Alfa Gas."""

    def __init__(self, mensaje, detalle=None):
        super().__init__(mensaje)
        self.mensaje = mensaje
        self.detalle = detalle


class ConexionBDError(AlfaGasError):
    """Error al conectar o ejecutar operaciones en la base de datos MySQL."""


class ValidacionError(AlfaGasError):
    """Error por datos inválidos o incumplimiento de reglas de negocio."""


class AutenticacionError(AlfaGasError):
    """Error de credenciales inválidas o permisos de acceso."""


class WhatsAppConfigError(AlfaGasError):
    """Error por configuración incompleta o inválida en WhatsApp Cloud API."""
