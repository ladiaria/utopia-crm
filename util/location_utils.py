import math
from datetime import datetime, timedelta

import requests
from django.conf import settings
from django.core.mail import mail_managers
import re
import pandas as pd
from django.contrib.gis.geos import Point
from django.utils import timezone

import logging

logger = logging.getLogger(__name__)

GEOREF_ENABLED_VARIABLE = "georef_services_enabled"
GEOREF_FALLOS_VARIABLE = "georef_fallos_consecutivos"
GEOREF_PAUSA_VARIABLE = "georef_pausada_hasta"


def georef_habilitado():
    """
    True si georef está prendido en settings (GEOREF_SERVICES) y en la Variable "georef_services_enabled" (valor "0" o
    vacío = apagado), y no está en pausa.

    La Variable es el interruptor manual: se apaga y se prende desde el admin, sin deploy, y el código nunca la cambia.
    La pausa es automática: la pone _registrar_fallo_georef cuando el servicio falla varias veces seguidas y se vence
    sola, así que el próximo pedido vuelve a probar el servicio.
    """
    if not getattr(settings, "GEOREF_SERVICES", False):
        return False
    from core.models import Variable

    var, _created = Variable.objects.get_or_create(
        name=GEOREF_ENABLED_VARIABLE, defaults={"value": "1"}
    )
    return var.value not in (None, "", "0") and not _georef_en_pausa()


def _georef_en_pausa():
    from core.models import Variable

    hasta = Variable.objects.filter(name=GEOREF_PAUSA_VARIABLE).values_list("value", flat=True).first()
    if not hasta:
        return False
    try:
        return timezone.now() < datetime.fromisoformat(hasta)
    except (TypeError, ValueError):
        # Editada a mano, o guardada con otro USE_TZ: ante la duda se prueba el servicio
        return False


def _registrar_fallo_georef():
    """
    Cuenta el fallo y, desde GEOREF_MAX_FALLOS_CONSECUTIVOS seguidos, pausa georef GEOREF_MINUTOS_PAUSA minutos. El
    contador sólo vuelve a cero con un éxito: si al vencer la pausa el servicio sigue caído, un fallo alcanza para
    renovarla. Se avisa una vez por corte, no en cada renovación.
    """
    from core.models import Variable

    var, _created = Variable.objects.get_or_create(name=GEOREF_FALLOS_VARIABLE, defaults={"value": "0"})
    try:
        fallos = int(var.value)
    except (TypeError, ValueError):
        fallos = 0
    fallos += 1
    var.value = str(fallos)
    var.save(update_fields=["value"])
    if fallos < getattr(settings, "GEOREF_MAX_FALLOS_CONSECUTIVOS", 3):
        return
    minutos = getattr(settings, "GEOREF_MINUTOS_PAUSA", 10)
    hasta = (timezone.now() + timedelta(minutes=minutos)).isoformat()
    Variable.objects.get_or_create(name=GEOREF_PAUSA_VARIABLE, defaults={"value": ""})
    # El filtro por valor vacío hace que, con varios pedidos fallando a la vez, avise uno solo
    if Variable.objects.filter(name=GEOREF_PAUSA_VARIABLE, value="").update(value=hasta):
        logger.error(f"GEOREF: {fallos} fallos consecutivos, en pausa; se vuelve a probar cada {minutos} minutos")
        mail_managers(
            "El servicio de direcciones no responde",
            f"El servicio de georreferenciación falló {fallos} veces seguidas. Mientras tanto, en el CRM las "
            "direcciones se cargan a mano, sin sugerencias.\n\n"
            f"No hay que hacer nada: el CRM lo vuelve a probar cada {minutos} minutos, cuando alguien carga una "
            "dirección, y avisa cuando se recupera.",
            fail_silently=True,
        )
    else:
        Variable.objects.filter(name=GEOREF_PAUSA_VARIABLE).update(value=hasta)


def _registrar_exito_georef():
    from core.models import Variable

    Variable.objects.filter(name=GEOREF_FALLOS_VARIABLE).exclude(value="0").update(value="0")
    if Variable.objects.filter(name=GEOREF_PAUSA_VARIABLE).exclude(value="").update(value=""):
        logger.warning("GEOREF: el servicio volvió a responder, se terminó la pausa")
        mail_managers(
            "El servicio de direcciones volvió a funcionar",
            "El servicio de georreferenciación volvió a responder: el CRM ya sugiere direcciones de nuevo.",
            fail_silently=True,
        )


def _georef_get(url, params):
    """
    Wrapper de requests.get para los servicios de georreferenciación (Uruguay), con timeout y
    manejo de errores de red. Devuelve el JSON de la respuesta, o None si el servicio no
    respondió o respondió con error, en vez de colgar el worker o tirar una excepción sin manejar.
    """
    timeout = getattr(settings, "GEOREF_TIMEOUT", 5)
    try:
        response = requests.get(url, params=params, timeout=timeout)
    except requests.exceptions.RequestException:
        logger.exception(f"Error al consultar servicio de georreferenciación: {url}")
        _registrar_fallo_georef()
        return None
    if response.status_code != 200:
        logger.warning(f"Servicio de georreferenciación respondió {response.status_code}: {url}")
        _registrar_fallo_georef()
        return None
    try:
        datos = response.json()
    except ValueError:
        logger.warning(f"Servicio de georreferenciación respondió algo que no es JSON: {url}")
        _registrar_fallo_georef()
        return None
    _registrar_exito_georef()
    return datos


def buscar_localidades(state):
    """
    Devuelve localidades a partir del nombre del departamento
    """
    url = settings.SERVICIO_LOCALIDADES
    params = {"departamento": state, "alias": True}
    return _georef_get(url, params)


def autocompletar_direccion(texto, obs, informar_caida=False):
    """
    A partir de un texto, devuelve una lista de posibles direcciones (sin geolocalización).

    Con informar_caida=True devuelve None cuando el servicio no respondió, para distinguirlo de una búsqueda sin
    resultados; si no, en los dos casos devuelve una lista vacía.
    """
    url = settings.SERVICIO_DIRECCION_AUTOCOMPLETADO
    params = {"q": texto, "soloLocalidad": False, "limit": 20}
    sugerencias = _georef_get(url, params)
    if sugerencias is None and informar_caida:
        return None
    result = []
    if sugerencias:
        df_sug = pd.DataFrame(sugerencias)
        if df_sug.empty:
            return result
        df_sug = df_sug[df_sug["type"] == "CALLEyPORTAL"]
        df_sug.drop_duplicates(subset=["nomVia", "portalNumber", "idDepartamento", "idLocalidad"], inplace=True)
        sugerencias = df_sug.to_dict("records")
        for sugerencia in sugerencias:
            if obs:
                sugerencia["resumen"] = (
                    f"{sugerencia['nomVia']} {sugerencia['portalNumber']}, {obs}, "
                    f"{sugerencia['localidad']}, {sugerencia['departamento']}".title()
                )
                sugerencia["direccion"] = f"{sugerencia['nomVia']} {sugerencia['portalNumber']}, {obs}".title()
            else:
                sugerencia["resumen"] = (
                    f"{sugerencia['nomVia']} {sugerencia['portalNumber']}, "
                    f"{sugerencia['localidad']}, {sugerencia['departamento']}".title()
                )
                sugerencia["direccion"] = f"{sugerencia['nomVia']} {sugerencia['portalNumber']}".title()
            result.append(sugerencia)
    result.sort(key=lambda x: x["idDepartamento"])
    return result


def buscar_direccion(sug_num_calle, sug_num_localidad, sug_num_portal, obs):
    """
    Looks up the exact address of a chosen suggestion, with its coordinates, in the "find" service.

    Returns None when the service did not answer, so the caller can say so instead of treating it as an address with
    no coordinates. Otherwise returns a dict; "latitud" and "longitud" are None when the service has no coordinates for
    that door number (it sometimes answers with a nearby one, marked "Aproximado"), and the dict is empty when the
    service does not know the street at all.

    It used to ask the autocomplete service again and merge both answers. That second request added nothing "find"
    does not already return, and when it timed out the merge returned an error string that the caller read as an
    address: a 500 on "Nueva dirección".
    """
    sug_num_calle = int(sug_num_calle)
    sug_num_localidad = int(sug_num_localidad)
    sug_num_portal = int(sug_num_portal)
    params = {"idcalle": sug_num_calle, "portal": sug_num_portal, "type": "CALLEyPORTAL"}
    direcciones = _georef_get(settings.SERVICIO_BUSQUEDA_DIRECCION, params)
    if direcciones is None:
        return None

    misma_calle = [
        d
        for d in direcciones
        if d.get("type") == "CALLEyPORTAL"
        and d.get("idCalle") == sug_num_calle
        and d.get("idLocalidad") == sug_num_localidad
    ]
    if not misma_calle:
        return {}
    exacta = next((d for d in misma_calle if d.get("portalNumber") == sug_num_portal), None)
    direccion = exacta or misma_calle[0]
    # The door number is always the one that was chosen: a nearby one only lends its street and locality
    direccion_str = f"{direccion['nomVia'].strip(' ,')} {sug_num_portal}"
    if obs:
        direccion_str = f"{direccion_str}, {obs.strip(' ,')}"
    lat, lng = (exacta.get("lat"), exacta.get("lng")) if exacta else (None, None)
    if not _coordenada_valida(lat) or not _coordenada_valida(lng):
        lat, lng = None, None
    return {
        "pais": "URUGUAY".title(),
        "direccion": direccion_str.title(),
        "localidad": direccion["localidad"].title(),
        "localidad_id": direccion["idLocalidad"],
        "latitud": lat,
        "longitud": lng,
        "departamento": direccion["departamento"].upper(),
        "departamento_id": direccion["idDepartamento"],
    }


def _coordenada_valida(valor):
    """The services answer 0.0, null or NaN for an address they could not place."""
    try:
        valor = float(valor)
    except (TypeError, ValueError):
        return False
    return not math.isnan(valor) and valor != 0


def separar_direccion(direccion, state=None, city=None):
    """
    Separa una dirección en sus componentes
    """
    q = direccion
    obs = ""
    parts = [part.strip() for part in re.split(r"(\d+)", direccion) if part.strip()]
    for i, part in enumerate(parts):
        if re.match(r"(\d+)", part) and i == 0:
            continue
        else:
            q = " ".join(parts[: i + 2])
            obs = " ".join(parts[i + 2:])
            break

    if city:
        q = f"{q}, {city}"
    if state:
        q = f"{q}, {state}"
    return q.strip(" ,"), obs.strip(" ,")


def seleccionar_sugerencia(resumen_direccion, sug_num_calle, sug_num_localidad, sug_num_portal):
    """
    The address, locality, department and coordinates of the suggestion chosen on an address screen.

    "servicio_caido" is True when the georeferencing service did not answer: the screens say so, instead of blaming the
    department of the suggestion.
    """
    q, obs = separar_direccion(resumen_direccion)
    direccion = buscar_direccion(sug_num_calle, sug_num_localidad, sug_num_portal, obs)
    if direccion:
        lat, lng = direccion["latitud"], direccion["longitud"]
        punto_geografico = None
        if lat is not None and lng is not None:
            lat, lng = round(float(lat), 6), round(float(lng), 6)
            punto_geografico = Point(lng, lat, srid=4326)
        return {
            "direccion": direccion["direccion"],
            "localidad": direccion["localidad"],
            "localidad_id": direccion["localidad_id"] if direccion["localidad_id"] else None,
            "latitud": lat,
            "longitud": lng,
            "departamento": direccion["departamento"],
            "departamento_id": direccion["departamento_id"] if direccion["departamento_id"] else None,
            "punto_geografico": punto_geografico,
            "servicio_caido": False,
        }
    direccion_texto = ""
    if q:
        direccion_texto = f"{q.title()}"
        if obs:
            direccion_texto += f", {obs.title()}"

    return {
        "direccion": direccion_texto,
        "localidad": "",
        "localidad_id": "",
        "latitud": "",
        "longitud": "",
        "departamento": "",
        "departamento_id": "",
        "servicio_caido": direccion is None,
    }


def save_address(address):
    if address.latitude and address.longitude:
        if type(address.latitude) is str:
            address.latitude = address.latitude.replace(",", ".")
        address.latitude = float(address.latitude)
        if type(address.longitude) is str:
            address.longitude = address.longitude.replace(",", ".")
        address.longitude = float(address.longitude)
        address.punto_geografico = Point(address.longitude, address.latitude)
    if address.punto_geografico and not (address.latitude and address.longitude):
        address.latitude = address.punto_geografico.y
        address.longitude = address.punto_geografico.x
    if address.state_georef_id and address.city_georef_id and address.punto_geografico:
        address.direccion_verificada = True
    address.save()


def separar_direccion_de_obs(address_1, state=None, city=None):
    """
    Necesitamos separar en dos campos la dirección y las observaciones
    """
    if address_1:
        if state == "Montevideo":
            city = "Montevideo"
        return separar_direccion(address_1, state, city)
    else:
        return "", ""


def buscar_alternativas_normalizadas(address_1, state=None, city=None):
    """
    Busca alternativas normalizadas de la dirección
    """
    sugerencias = []
    try:
        if address_1:
            q, obs = separar_direccion_de_obs(address_1, state, city)
            direcciones = autocompletar_direccion(q, obs)
            return direcciones
    except Exception:
        raise
    return sugerencias


def aplicar_sugerencia(address, sugerencia):
    """
    Aplica una sugerencia de autocompletado
    """
    if sugerencia:
        address.notes = (
            address.notes + f"Sugerencia aplicada el {timezone.now().strftime('%Y/%m/%d %H:%M:%S')}, "
            f"dirección anterior: {address.address_1}\n\n"
        )
        address.address_1 = sugerencia["direccion"]
        address.state = sugerencia["departamento"]
        address.state_georef_id = sugerencia["departamento_id"]
        address.city = sugerencia["localidad"]
        address.city_georef_id = sugerencia["localidad_id"]
        address.latitude = sugerencia["latitud"]
        address.longitude = sugerencia["longitud"]
        address.save()


"""
Stuff to consider LATER
def aceptar_sugerencias(address, sugerencias, responsabilidad, persona):
    with transaction.atomic():
        for sugerencia in sugerencias:
            address.__setattr__(sugerencia.nombre_campo, sugerencia.valor_sugerido)
            sugerencia.estado_sugerencia = choices.EstadoSugerencia.APROBADA
        address.save()
        persona.update_user(responsabilidad)
        return True


def get_sugerencias_pendientes(self):
    return Sugerencia.objects.filter(nombre_objeto="direccion", id_objeto=self.pk, estado_sugerencia="PENDIENTE").all()


def sugerencias_pendientes_count(self):
    return self.get_sugerencias_pendientes().count()
"""
