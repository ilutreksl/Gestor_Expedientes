"""
Configuración global del inicio de sesión.

La opción "requerir contraseña al iniciar sesión" se guarda en la tabla db_meta de la
base de datos (Turso), no en user_settings.json, para que afecte a todos los equipos.
Solo el usuario admin puede cambiarla, y el admin siempre tiene que poner contraseña.
"""

from lib.config_global import leer_config_global, guardar_config_global

CLAVE_LOGIN_REQUIERE_PASSWORD = "login_requiere_password"

# Roles que se consideran "usuario admin": siempre requieren contraseña y son los
# únicos que pueden cambiar las opciones globales.
ROLES_ADMIN = ("admin", "administrador")


def es_usuario_admin(username, rol=None):
    """True si el usuario es el admin (por nombre de usuario o por rol)."""
    if str(username or "").strip().lower() == "admin":
        return True
    return str(rol or "").strip().lower() in ROLES_ADMIN


def leer_login_requiere_password(conectar_db):
    """Devuelve True si el login requiere contraseña. Por defecto (o ante cualquier
    error) True, para no abrir el acceso sin contraseña por un fallo de lectura."""
    valor = leer_config_global(conectar_db, CLAVE_LOGIN_REQUIERE_PASSWORD, "1")
    return str(valor).strip() != "0"


def guardar_login_requiere_password(conectar_db, requiere):
    """Guarda la opción en db_meta. Devuelve True si se guardó."""
    return guardar_config_global(conectar_db, CLAVE_LOGIN_REQUIERE_PASSWORD, "1" if requiere else "0")
