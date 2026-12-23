"""Utilidades para búsqueda y localización de albaranes PDF."""

import os
import re
import glob as glob_module


def extraer_nombre_pdf_desde_albaran(numero_albaran, fmt_usuario, fmt_pdf):
    """
    Extrae las partes variables del número de albarán y construye el nombre del archivo PDF.

    Tokens en fmt_usuario: {Y} (año), {N} (número correlativo)
    Tokens en fmt_pdf:     {Y}, {N}, {N0} (número sin ceros a la izquierda)
    Se permite * en fmt_pdf como comodín para glob.

    Ejemplos:
        numero_albaran='AL26/0007', fmt_usuario='AL{Y}/{N}', fmt_pdf='Albarán 1-AL{Y}-{N0}*.pdf'
        → devuelve 'Albarán 1-AL26-7*.pdf'

        numero_albaran='ALB-2024001', fmt_usuario='ALB-{N}', fmt_pdf='{N}.pdf'
        → devuelve '2024001.pdf'

    Args:
        numero_albaran: Número tal como lo escribe el usuario (ej: 'AL26/0007')
        fmt_usuario: Patrón con tokens {Y}/{N} (ej: 'AL{Y}/{N}')
        fmt_pdf: Patrón del nombre de archivo PDF (ej: 'Albarán 1-AL{Y}-{N0}*.pdf')

    Returns:
        str: Nombre del archivo PDF esperado (puede contener * como comodín glob)

    Raises:
        ValueError: Si los patrones no tienen tokens o el número no coincide
    """
    if not fmt_usuario:
        fmt_usuario = "{N}"
    if not fmt_pdf:
        fmt_pdf = "{N}.pdf"

    # Buscar todos los tokens en fmt_usuario (en orden de aparición)
    tokens_usuario = re.findall(r'\{[A-Za-z0-9]+\}', fmt_usuario)
    if not tokens_usuario:
        raise ValueError(
            "El patrón del número de albarán debe contener al menos un token ({N} o {Y})"
        )

    # Construir regex desde fmt_usuario sustituyendo cada token por un grupo de captura.
    # El último token usa captura codiciosa (.+) para consumir hasta el final;
    # los anteriores usan lazy (.+?) para no "tragarse" los separadores literales.
    regex_str = re.escape(fmt_usuario)
    nombres_token = []
    for i, token in enumerate(tokens_usuario):
        nombre = token[1:-1]  # quitar { y }
        nombres_token.append(nombre)
        escaped = re.escape(token)
        grupo = r'(.+)' if i == len(tokens_usuario) - 1 else r'(.+?)'
        regex_str = regex_str.replace(escaped, grupo, 1)
    regex_str += '$'

    match = re.match(regex_str, numero_albaran, re.IGNORECASE)
    if not match:
        raise ValueError(
            f"El número '{numero_albaran}' no coincide con el patrón '{fmt_usuario}'"
        )

    valores = {nombre: match.group(i + 1) for i, nombre in enumerate(nombres_token)}

    # Construir el nombre del PDF reemplazando tokens conocidos
    nombre_pdf = fmt_pdf
    for nombre, valor in valores.items():
        nombre_pdf = nombre_pdf.replace(f'{{{nombre}}}', valor)

    # {N0}: número sin ceros a la izquierda (derivado de {N})
    if '{N0}' in nombre_pdf:
        if 'N' not in valores:
            raise ValueError(
                "Se usa {N0} en el formato PDF pero no hay {N} en el formato de usuario"
            )
        n_sin_ceros = valores['N'].lstrip('0') or '0'
        nombre_pdf = nombre_pdf.replace('{N0}', n_sin_ceros)

    # Comprobar que no quedan tokens sin resolver
    restantes = re.findall(r'\{[A-Za-z0-9]+\}', nombre_pdf)
    if restantes:
        raise ValueError(
            f"Tokens sin resolver en el formato PDF: {', '.join(restantes)}"
        )

    return nombre_pdf


def buscar_pdf_en_carpeta(carpeta, nombre_archivo):
    """
    Busca un archivo en una carpeta de forma recursiva e insensible a mayúsculas.
    Soporta comodines (* y ?) en nombre_archivo para búsqueda glob.

    Args:
        carpeta: Ruta de la carpeta donde buscar
        nombre_archivo: Nombre del archivo a buscar (puede contener * o ?)

    Returns:
        str|None: Ruta completa del archivo encontrado, o None si no existe
    """
    tiene_comodin = '*' in nombre_archivo or '?' in nombre_archivo

    # Búsqueda con glob (maneja comodines; en Windows es insensible a mayúsculas)
    patron = os.path.join(carpeta, "**", nombre_archivo)
    resultados = glob_module.glob(patron, recursive=True)
    if resultados:
        return resultados[0]

    # Fallback para nombres exactos en sistemas sensibles a mayúsculas (Linux)
    if not tiene_comodin:
        nombre_lower = nombre_archivo.lower()
        for raiz, _, archivos in os.walk(carpeta):
            for archivo in archivos:
                if archivo.lower() == nombre_lower:
                    return os.path.join(raiz, archivo)

    return None


# ---------------------------------------------------------------------------
# Albarán Asociado: extracción y comparación de números de albarán
# ---------------------------------------------------------------------------
# Un mismo campo "Albarán Asociado" puede contener varios albaranes y texto extra
# (p.ej. "AL26/0007 - AL26/0010 (F-123)"). Los formatos (globales, editables por el
# admin en Ajustes) permiten localizar cada albarán dentro del texto, sin depender de
# los separadores que haya usado cada usuario.

CLAVE_FORMATOS_ALBARAN = "formatos_albaran_asociado"
FORMATOS_ALBARAN_POR_DEFECTO = "AL{Y}/{N}"

_TOKEN_RE = re.compile(r'\{([A-Za-z0-9]+)\}')


def parsear_formatos_albaran(texto):
    """Convierte el texto del ajuste (un formato por línea) en lista de formatos."""
    return [linea.strip() for linea in str(texto or "").splitlines() if linea.strip()]


def validar_formato_albaran(formato):
    """Devuelve None si el formato es válido, o un texto con el error."""
    tokens = _TOKEN_RE.findall(formato)
    if 'N' not in tokens:
        return f"El formato '{formato}' debe contener {{N}} (número del albarán)."
    desconocidos = [t for t in tokens if t not in ('Y', 'N')]
    if desconocidos:
        return (f"El formato '{formato}' contiene códigos no válidos: "
                f"{', '.join('{' + t + '}' for t in desconocidos)}. Solo se admiten {{Y}} y {{N}}.")
    return None


def _compilar_formato(formato):
    """Construye la regex de un formato. Entre cada carácter literal y cada código se
    admiten espacios opcionales ("AL 26 / 0007"). {Y} = 2 o 4 cifras, {N} = cifras."""
    partes = []
    nombres = []
    pos = 0
    for m in _TOKEN_RE.finditer(formato):
        for car in formato[pos:m.start()]:
            if not car.isspace():
                partes.append(re.escape(car))
        nombre = m.group(1)
        nombres.append(nombre)
        partes.append(r'(\d{4}|\d{2})' if nombre == 'Y' else r'(\d+)')
        pos = m.end()
    for car in formato[pos:]:
        if not car.isspace():
            partes.append(re.escape(car))
    # No empezar a mitad de una palabra ("XAL26/7") ni terminar a mitad de un número.
    # Sí se permite empezar tras una cifra, para albaranes pegados ("AL26/0007AL26/0008").
    regex = r'(?<![A-Za-z])' + r'\s*'.join(partes) + r'(?!\d)'
    return re.compile(regex, re.IGNORECASE), nombres


def extraer_albaranes_detalle(texto, formatos):
    """Como extraer_albaranes, pero devuelve una lista de
    (clave_normalizada, texto_encontrado, numero_sin_ceros) sin repetir claves."""
    resultado = []
    vistas = set()
    texto = str(texto or "")
    for formato in formatos:
        if validar_formato_albaran(formato):
            continue
        regex, nombres = _compilar_formato(formato)
        for m in regex.finditer(texto):
            clave = formato
            numero = ''
            for i, nombre in enumerate(nombres):
                valor = m.group(i + 1)
                # Año: últimas 2 cifras ("2026" = "26"); número: sin ceros a la izquierda
                if nombre == 'Y':
                    valor = valor[-2:]
                else:
                    valor = valor.lstrip('0') or '0'
                    numero = valor
                clave = clave.replace('{' + nombre + '}', valor, 1)
            clave = re.sub(r'\s+', '', clave).upper()
            if clave not in vistas:
                vistas.add(clave)
                resultado.append((clave, re.sub(r'\s+', ' ', m.group(0)).strip(), numero))
    return resultado


def extraer_albaranes(texto, formatos):
    """Devuelve {clave_normalizada: texto_encontrado} con los albaranes encontrados en
    `texto` según `formatos`. La clave ignora mayúsculas, espacios y ceros a la
    izquierda (y el año se toma con 2 cifras), de modo que "AL26/0007", "al26/7",
    "AL 26 / 007" y "AL2026/7" dan la misma clave."""
    return {clave: encontrado for clave, encontrado, _ in extraer_albaranes_detalle(texto, formatos)}


def normalizar_albaran_libre(valor):
    """Normalización para textos que no encajan con ningún formato: quita lo que va
    entre paréntesis (factura anotada en expedientes antiguos), espacios y mayúsculas."""
    texto = re.sub(r"\([^)]*\)?", "", str(valor or ""))
    return re.sub(r"\s+", "", texto).lower()
