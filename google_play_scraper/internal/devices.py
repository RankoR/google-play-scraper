"""Rating, screenshots and integrations of an application by the type of device."""

from typing import Any, List

from .arguments import check_app_id
from .details import RECORD_OPTIONS, read_histogram
from .extractor import ElementSpec, at, extract_from_spec, integer, items, nonempty, number
from .listing import read_images
from .operation import NOT_FOUND, HttpRequest, Locale, Operation, rpc_batch_request
from .parser import parse_rpc_batch
from ..constants import DeviceType, IntegrationKind
from ..exceptions import AppNotFound, GooglePlayError, ParsingError, RpcError
from ..models import DeviceDetails, DeviceIntegration

# Numbers of the device types in a details call. Reviews and the store home use others.
DEVICES = {
    DeviceType.PHONE: 6,
    DeviceType.TABLET: 4,
    DeviceType.WATCH: 2,
    DeviceType.CHROMEBOOK: 5,
    DeviceType.TV: 1,
    DeviceType.CAR: 3,
    DeviceType.PC: 7,
    DeviceType.XR: 8,
}

# Numbers of the record fields that depend on the device: rating, screenshots and
# integrations. Field 175 does too, but it only repeats some reviews.
DEVICE_FIELDS = [52, 79, 182]

INTEGRATIONS = {
    2: IntegrationKind.COMPLICATIONS,
    3: IntegrationKind.WIDGETS,
    6: IntegrationKind.OPTIONAL_CONTROLLERS,
    7: IntegrationKind.ANDROID_AUTO,
    8: IntegrationKind.GAMEPAD,
    9: IntegrationKind.HEALTH_CONNECT,
    10: IntegrationKind.GLASSES,
    11: IntegrationKind.WATCH_WIDGETS,
    12: IntegrationKind.KEYBOARD,
}

RATING_SPECS = {
    "score": ElementSpec([51, 0, 1], number),
    "ratings": ElementSpec([51, 2, 1], integer),
    "reviews": ElementSpec([51, 3, 1], integer),
    "histogram": ElementSpec([51, 1], read_histogram),
}


def fetch_device_details(app_id: str, locale: Locale) -> Operation[List[DeviceDetails]]:
    check_app_id(app_id)
    return parse_device_details((yield device_details_request(app_id, locale)), app_id)


def device_details_request(app_id: str, locale: Locale) -> HttpRequest:
    """Asks for the record once for each device type, in one request."""
    calls = []
    for code in DEVICES.values():
        item = [[app_id, 7], [[None, None, None, None, None, [None, code]]]]
        calls.append([None, None, [DEVICE_FIELDS], RECORD_OPTIONS, None, item])
    return rpc_batch_request("Ws7gDc", calls, locale)


def parse_device_details(body: str, app_id: str) -> List[DeviceDetails]:
    answers = parse_rpc_batch(body, "Ws7gDc", len(DEVICES), "device_details")
    return [read_device(answer, device, app_id) for device, answer in zip(DEVICES, answers)]


def read_device(answer: Any, device: DeviceType, app_id: str) -> DeviceDetails:
    if isinstance(answer, RpcError) and answer.code == NOT_FOUND:
        raise AppNotFound(f"App not found: {app_id}") from answer
    if isinstance(answer, GooglePlayError):
        raise answer
    record = at(answer, 1, 2)
    if not isinstance(record, list):
        raise ParsingError("Unexpected device_details response: no record")
    # For a device type without ratings, Google sends those of another type, and puts the
    # number of that type here.
    is_own_rating = not items(record, 51, 5, 2)
    return DeviceDetails(
        device=device,
        screenshots=read_images(at(record, 78, 0)),
        integrations=read_integrations(at(record, 181, 0)),
        **(extract_from_spec(record, RATING_SPECS) if is_own_rating else {}),
    )


def read_integrations(entries: Any) -> List[DeviceIntegration]:
    integrations = [
        DeviceIntegration(kind=INTEGRATIONS.get(code, IntegrationKind.UNKNOWN), name=name)
        for entry in items(entries)
        if (code := integer(at(entry, 0))) is not None and (name := nonempty(at(entry, 2, 1)))
    ]
    # Google changes the order from call to call.
    return sorted(integrations, key=lambda integration: (integration.kind, integration.name))
