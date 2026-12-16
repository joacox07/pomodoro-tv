"""Fragmentos textuales contrastados; los enlaces llevan al contexto original."""
from dataclasses import dataclass, replace
import hashlib
import json
from pathlib import Path
import random
import re

FPS = 24

@dataclass(frozen=True)
class Cita:
    texto: str
    autor: str
    referencia: str
    url: str

FOCO = (
    Cita("Una hora de estudio, para un apóstol moderno, es una hora de oración.", "San Josemaría Escrivá", "Camino, 335", "https://escriva.org/es/camino/335/"),
    Cita("No dejes tu trabajo para mañana.", "San Josemaría Escrivá", "Camino, 15", "https://escriva.org/es/camino/15/"),
    Cita("...está en lo que haces.", "San Josemaría Escrivá", "Camino, 815", "https://escriva.org/es/camino/815/"),
    Cita("...ofrece a Jesús ese esfuerzo.", "San Josemaría Escrivá", "Surco, 619", "https://escriva.org/es/surco/619/"),
    Cita("¿Has probado a ofrecer tu estudio por intenciones apostólicas concretas?", "San Josemaría Escrivá", "Surco, 523", "https://escriva.org/es/surco/523/"),
    Cita("...Dios no pierde batallas.", "San Josemaría Escrivá", "Forja, 332", "https://escriva.org/es/forja/332/"),
    Cita("Que tu oración sea siempre un sincero y real acto de adoración a Dios.", "San Josemaría Escrivá", "Forja, 263", "https://escriva.org/es/forja/263/"),
    Cita("Persevera en la oración...", "San Josemaría Escrivá", "Forja, 536", "https://escriva.org/es/forja/536/"),
    Cita("...sinceramente piadoso...", "San Josemaría Escrivá", "Forja, 513", "https://escriva.org/es/forja/513/"),
    Cita("Ora et labora", "San Benito de Nursia", "Lema benedictino", "https://www.vatican.va/content/paul-vi/es/apost_letters/documents/hf_p-vi_apl_19641024_pacis-nuntius.html"),
    Cita("La verdad, quienquiera que la diga, procede del Espíritu Santo...", "Santo Tomás de Aquino", "Suma Teológica, I-II, 109, 1, ad 1", "https://www.vatican.va/content/paul-vi/es/letters/1974/documents/hf_p-vi_let_19741120_lumen-ecclesiae.html"),
)
DESCANSO = (
    Cita("...cambiar de ocupación, para volver después...", "San Josemaría Escrivá", "Surco, 514", "https://escriva.org/es/surco/514/"),
    Cita("Nada te turbe, nada te espante...", "Santa Teresa de Jesús", "Poesías, 30", "https://www.vatican.va/content/john-paul-ii/es/audiences/1999/documents/hf_jp-ii_aud_24031999.html"),
    Cita("La paciencia todo lo alcanza.", "Santa Teresa de Jesús", "Poesías, 30", "https://www.vatican.va/content/john-paul-ii/es/audiences/1999/documents/hf_jp-ii_aud_24031999.html"),
    Cita("...nuestro corazón está inquieto hasta que descanse en ti.", "San Agustín", "Confesiones, I, 1, 1", "https://www.vatican.va/content/john-paul-ii/es/audiences/1999/documents/hf_jp-ii_aud_13011999.html"),
    Cita("Quien a Dios tiene, nada le falta.", "Santa Teresa de Jesús", "Poesías, 30", "https://www.vatican.va/content/john-paul-ii/es/audiences/1999/documents/hf_jp-ii_aud_24031999.html"),
    Cita("Sólo Dios basta.", "Santa Teresa de Jesús", "Poesías, 30", "https://www.vatican.va/content/john-paul-ii/es/audiences/1999/documents/hf_jp-ii_aud_24031999.html"),
    Cita("Ama y haz lo que quieras.", "San Agustín", "Homilía sobre 1 Juan, 7, 8", "https://www.vatican.va/content/benedict-xvi/es/homilies/2008/documents/hf_ben-xvi_hom_20080628_vespri.html"),
    Cita("Amar es darlo todo, darse incluso a sí mismo.", "Santa Teresita del Niño Jesús", "Por qué te amo, María, 22", "https://www.vatican.va/content/benedict-xvi/es/audiences/2011/documents/hf_ben-xvi_aud_20110406.html"),
)

def referencia_adicional(referencia):
    """Metadata for additional user-supplied, verifiable book references."""
    match = re.fullmatch(r'(Camino|Surco|Forja), ([1-9][0-9]*)', referencia) if isinstance(referencia, str) else None
    if not match:
        return None
    book, number = match.group(1), int(match.group(2))
    allowed = (book == 'Camino' and 332 <= number <= 359 or
               book == 'Surco' and 482 <= number <= 531 or
               book == 'Forja' and 1 <= number <= 1055)
    if not allowed:
        return None
    return 'https://escriva.org/es/' + book.lower() + '/' + str(number) + '/'


def validar_puntos(raw):
    """Validate user-provided text; it is not verified against the source."""
    if not isinstance(raw, dict):
        raise ValueError('El archivo de puntos debe ser un objeto JSON de referencias y textos.')
    valid = {c.referencia for c in FOCO + DESCANSO}
    for reference, value in raw.items():
        if reference not in valid and not referencia_adicional(reference):
            raise ValueError('Referencia desconocida: ' + str(reference))
        if not isinstance(value, str):
            raise ValueError('El texto debe ser una cadena: ' + reference)
        if len(value) > 12000:
            raise ValueError('El texto supera el límite de 12000 caracteres: ' + reference)
    return {k: v.strip() for k, v in raw.items() if v.strip()}


def cargar_puntos(path):
    """Read user-provided full points keyed by their existing reference."""
    if not path:
        return {}
    try:
        raw = json.loads(Path(path).read_text(encoding='utf-8-sig'))
    except (OSError, ValueError) as exc:
        raise ValueError('No se pudo leer el archivo de puntos: ' + str(exc)) from exc
    return validar_puntos(raw)


def agenda(duracion, activa, variante, completos=None):
    """Lista de (primer cuadro, cuadro posterior al último, cita)."""
    duracion = int(duracion)
    if activa == 0:
        cantidad = 4 if duracion >= 2400 else 3 if duracion >= 1200 else 2 if duracion >= 480 else 1
        supplied = completos or {}
        known = {c.referencia for c in FOCO + DESCANSO}
        additional = tuple(Cita(text, 'San Josemaría Escrivá', ref, referencia_adicional(ref))
                           for ref, text in supplied.items() if ref not in known and referencia_adicional(ref) and text)
        banco = FOCO + additional
    else:
        cantidad = 2 if duracion >= 600 else 1
        banco = DESCANSO
    if not cantidad:
        return []
    seed = variante[3] if len(variante) > 3 else int.from_bytes(hashlib.sha256(repr(variante).encode()).digest()[:8], 'big')
    rng = random.Random(seed)
    if activa == 0:
        # Keep study explicit while allowing room for related messages on faith.
        estudio = (FOCO[0], FOCO[3], FOCO[4]) + additional
        citas = rng.sample(estudio, min(len(estudio), 2 if cantidad >= 2 else 1))
        citas += rng.sample([cita for cita in banco if cita not in citas], cantidad - len(citas))
        rng.shuffle(citas)
    else:
        citas = rng.sample(banco, min(cantidad, len(banco)))
    if completos:
        citas = [replace(cita, texto=completos.get(cita.referencia, cita.texto)) for cita in citas]
    cuadros = duracion * FPS
    # Partition every frame: a quote is visible for the entire stage.
    return [(cuadros * i // cantidad, cuadros * (i + 1) // cantidad, cita)
            for i, cita in enumerate(citas)]
