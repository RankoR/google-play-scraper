import json
import re
from typing import Any, Dict, Iterator, List, Union

from .extractor import at
from ..exceptions import GooglePlayError, ParsingError, RpcError


class ScriptDataParser:
    # Regex to find the <script> block
    _SCRIPT_REGEX = re.compile(r">AF_initDataCallback[\s\S]*?</script")
    # Regex to extract the 'ds:X' key
    _KEY_REGEX = re.compile(r"(ds:.*?)'")
    # Regex to extract the JSON data value
    _VALUE_REGEX = re.compile(r"data:([\s\S]*?), sideChannel: {}}\);</")

    # For Service Requests (RPC responses)
    _SERVICE_REGEX = re.compile(r"; var AF_dataServiceRequests[\s\S]*?; var AF_initDataChunkQueue")
    _SERVICE_VALUE_REGEX = re.compile(r"{'ds:[\s\S]*}}")

    @classmethod
    def parse(cls, html_response: str) -> dict[str, list | dict]:
        """
        Parses the HTML response and returns a dictionary where keys are 'ds:x'
        and values are the parsed JSON arrays.
        """
        data_map = {}

        # 1. Parse standard AF_initDataCallback
        matches = cls._SCRIPT_REGEX.findall(html_response)
        for match in matches:
            key_m = cls._KEY_REGEX.search(match)
            val_m = cls._VALUE_REGEX.search(match)

            if key_m and val_m:
                key = key_m.group(1)
                try:
                    data = json.loads(val_m.group(1))
                    data_map[key] = data
                except json.JSONDecodeError:
                    continue

        # 2. Parse service requests (found in some dynamic pages)
        service_match = cls._SERVICE_REGEX.search(html_response)
        if service_match:
            val_m = cls._SERVICE_VALUE_REGEX.search(service_match.group(0))
            if val_m:
                # The service request data is often raw JS object syntax, not valid JSON
                # (e.g. single quotes). However, Google usually sends valid JSON structure
                # inside the value regex. If it fails, we skip.
                # In the Node lib, they use `eval`. In Python, we must be careful.
                # Usually, this is handled by batchexecute response parsing separately.
                pass

        return data_map


def parse_rpc_response(body: str, rpc_id: str, operation: str) -> Any:
    """Decodes the answer to the call `rpc_id` of a batchexecute response."""
    for row in _rpc_rows(body):
        if row[1:2] == [rpc_id]:
            return _rpc_payload(row, operation)
    raise ParsingError(f"Unexpected {operation} response: no answer to {rpc_id}")


def parse_rpc_batch(
    body: str, rpc_id: str, count: int, operation: str
) -> List[Union[Any, GooglePlayError]]:
    """Decodes the answers to `count` calls of `rpc_id` in one request, in their order.

    Google answers in any order, with the position of the call as the tag. A call
    that failed or has no answer has an error in its place.
    """
    rows: Dict[str, list] = {}
    for row in _rpc_rows(body):
        if row[1:2] == [rpc_id]:
            rows.setdefault(str(row[-1]), row)
    if not rows:
        raise ParsingError(f"Unexpected {operation} response: no answer to {rpc_id}")
    answers = []
    for position in range(count):
        try:
            answers.append(_rpc_payload(rows.get(str(position), []), operation))
        except (ParsingError, RpcError) as error:
            answers.append(error)
    return answers


def _rpc_rows(body: str) -> Iterator[list]:
    """Finds the `["wrb.fr", RPC_ID, INNER_JSON, ...]` rows of a response.

    A response is one JSON document, or chunks of it with their lengths in between.
    """
    body = body.removeprefix(")]}'").strip()
    try:
        envelopes = [json.loads(body)]
    except json.JSONDecodeError:
        envelopes = []
        for line in body.splitlines():
            if line.strip().startswith("[["):
                try:
                    envelopes.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    for envelope in envelopes:
        yield from _find_rows(envelope)


def _find_rows(value: Any) -> Iterator[list]:
    for row in value if isinstance(value, list) else []:
        if isinstance(row, list) and row[:1] == ["wrb.fr"]:
            yield row
        else:
            yield from _find_rows(row)


def _rpc_payload(row: list, operation: str) -> Any:
    inner = at(row, 2)
    if inner is None and isinstance(code := at(row, 5, 0), int):
        # A failed call has no body and carries `[code, ...]` instead.
        raise RpcError(operation, code)
    try:
        return json.loads(inner)
    except (TypeError, json.JSONDecodeError) as error:
        raise ParsingError(f"Unexpected {operation} response: no readable body") from error
