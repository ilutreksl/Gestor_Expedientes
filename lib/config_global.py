"""
Configuración global de la aplicación (común a todos los equipos y usuarios).

Se guarda en la tabla db_meta de la base de datos (Turso), no en user_settings.json,
que es local de cada equipo.
"""

from lib.logger_config import get_logger

logger = get_logger()


def _abrir(conectar_db):
    result = conectar_db()
    if isinstance(result, tuple):
        return result
    return result, (result.cursor() if result else None)


def leer_config_global(conectar_db, clave, defecto=None):
    """Devuelve el valor (texto) de la clave en db_meta, o `defecto` si no existe o hay error."""
    conn = None
    try:
        conn, cursor = _abrir(conectar_db)
        if not conn or not cursor:
            return defecto
        cursor.execute("SELECT value FROM db_meta WHERE key = ?", (clave,))
        row = cursor.fetchone()
        if not row or row[0] is None:
            return defecto
        return str(row[0])
    except Exception as e:
        # Tabla db_meta inexistente (primer arranque) u otro fallo
        logger.debug(f"No se pudo leer la configuración global '{clave}': {e}")
        return defecto
    finally:
        try:
            if conn:
                conn.close()
        except Exception:
            pass


def guardar_config_global(conectar_db, clave, valor):
    """Guarda el valor (texto) de la clave en db_meta. Devuelve True si se guardó."""
    conn = None
    try:
        conn, cursor = _abrir(conectar_db)
        if not conn or not cursor:
            return False
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS db_meta (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        """)
        cursor.execute("""
            INSERT INTO db_meta (key, value) VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
        """, (clave, str(valor)))
        conn.commit()
        return True
    except Exception as e:
        logger.error(f"Error guardando la configuración global '{clave}': {e}")
        return False
    finally:
        try:
            if conn:
                conn.close()
        except Exception:
            pass
