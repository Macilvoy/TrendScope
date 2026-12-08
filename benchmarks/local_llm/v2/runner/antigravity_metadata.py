import json
import sqlite3
from pathlib import Path


AGY_ROOT = Path.home() / ".gemini" / "antigravity-cli"
DB_DIR = AGY_ROOT / "conversations"
BRAIN_DIR = AGY_ROOT / "brain"

# These IDs have been verified against the local Antigravity database.
MODEL_IDS = {
    "gemini-4-hydrogen-low": 1527,
    "gemini-4-hydrogen-medium": 1526,
    "gemini-4-hydrogen-high": 1525,
    "gemini-4-hydrogen-xhigh": 1528,
}


def _signature(path):
    try:
        stat = path.stat()
        return stat.st_mtime_ns, stat.st_size
    except OSError:
        return None


def snapshot_conversations():
    """Capture existing conversation signatures and user-input step indexes."""
    snapshot = {}

    if DB_DIR.is_dir():
        for path in DB_DIR.glob("*.db"):
            snapshot[("db", path.stem)] = _signature(path)

    if BRAIN_DIR.is_dir():
        for path in BRAIN_DIR.glob(
            "*/.system_generated/logs/transcript_full.jsonl"
        ):
            conversation_id = path.parents[2].name
            snapshot[("transcript", conversation_id)] = _signature(path)

            user_steps = set()
            try:
                with path.open("r", encoding="utf-8") as handle:
                    for line in handle:
                        if not line.strip():
                            continue
                        event = json.loads(line)
                        if event.get("type") == "USER_INPUT":
                            user_steps.add(event.get("step_index"))
                snapshot[("user_steps", conversation_id)] = user_steps
            except (OSError, ValueError, TypeError):
                # Cannot safely distinguish old prompts from new ones.
                snapshot[("user_steps", conversation_id)] = None

    return snapshot


def _read_varint(data, offset):
    value = 0
    shift = 0

    while offset < len(data):
        byte = data[offset]
        offset += 1
        value |= (byte & 0x7F) << shift

        if not byte & 0x80:
            return value, offset

        shift += 7
        if shift >= 70:
            raise ValueError("Invalid protobuf varint")

    raise ValueError("Truncated protobuf varint")


def _protobuf_fields(data):
    """Decode protobuf wire fields without requiring generated schemas."""
    fields = []
    offset = 0

    while offset < len(data):
        tag, offset = _read_varint(data, offset)
        number = tag >> 3
        wire_type = tag & 7

        if number == 0:
            raise ValueError("Invalid protobuf field number")

        if wire_type == 0:
            value, offset = _read_varint(data, offset)
        elif wire_type == 1:
            value = data[offset:offset + 8]
            offset += 8
        elif wire_type == 2:
            length, offset = _read_varint(data, offset)
            value = data[offset:offset + length]
            offset += length
        elif wire_type == 5:
            value = data[offset:offset + 4]
            offset += 4
        else:
            raise ValueError(f"Unsupported protobuf wire type: {wire_type}")

        if offset > len(data):
            raise ValueError("Truncated protobuf field")

        fields.append((number, wire_type, value))

    return fields


def _first_varint(fields, number):
    for field_number, wire_type, value in fields:
        if field_number == number and wire_type == 0:
            return value
    return None


def _timestamp(fields, number):
    for field_number, wire_type, value in fields:
        if field_number != number or wire_type != 2:
            continue

        nested = _protobuf_fields(value)
        seconds = _first_varint(nested, 1)
        nanos = _first_varint(nested, 2)

        if seconds is not None:
            return seconds + (nanos or 0) / 1_000_000_000

    return None


def _usage(metadata):
    fields = _protobuf_fields(metadata)

    for number, wire_type, value in fields:
        if number != 9 or wire_type != 2:
            continue

        usage_fields = _protobuf_fields(value)

        return {
            "model_id": _first_varint(usage_fields, 1),
            "input_tokens": _first_varint(usage_fields, 2),
            "output_tokens": _first_varint(usage_fields, 3),
            "cache_read_tokens": _first_varint(usage_fields, 5) or 0,
        }

    return None


def _transcript_path(conversation_id):
    return (
        BRAIN_DIR
        / conversation_id
        / ".system_generated"
        / "logs"
        / "transcript_full.jsonl"
    )


def _find_matching_conversations(snapshot, prompt):
    changed_ids = set()

    for path in DB_DIR.glob("*.db") if DB_DIR.is_dir() else []:
        key = ("db", path.stem)
        current = _signature(path)
        if current is not None and current != snapshot.get(key):
            changed_ids.add(path.stem)

    if BRAIN_DIR.is_dir():
        for path in BRAIN_DIR.glob(
            "*/.system_generated/logs/transcript_full.jsonl"
        ):
            conversation_id = path.parents[2].name
            key = ("transcript", conversation_id)
            current = _signature(path)
            if current is not None and current != snapshot.get(key):
                changed_ids.add(conversation_id)

    matches = []

    for conversation_id in changed_ids:
        transcript = _transcript_path(conversation_id)
        if not transcript.is_file():
            continue

        try:
            with transcript.open("r", encoding="utf-8") as handle:
                for line in handle:
                    if not line.strip():
                        continue

                    event = json.loads(line)
                    if event.get("type") != "USER_INPUT":
                        continue

                    prior_user_steps = snapshot.get(
                        ("user_steps", conversation_id), set()
                    )
                    if prior_user_steps is None:
                        continue

                    step_index = event.get("step_index")
                    if step_index in prior_user_steps:
                        continue

                    content = event.get("content")
                    if isinstance(content, str) and prompt in content:
                        matches.append((conversation_id, step_index))
        except (OSError, ValueError):
            continue

    return matches


def recover_metrics(snapshot, prompt, model):
    """
    Recover usage/timing only when one changed conversation contains
    the exact prompt and its planner-response model matches the request.
    """
    result = {
        "prompt_tokens": None,
        "completion_tokens": None,
        "total_tokens": None,
        "cached_prompt_tokens": None,
        "latency_seconds": None,
        "time_to_first_token_seconds": None,
        "generation_seconds": None,
        "generation_tokens_per_second": None,
        "latency_measurement": None,
        "generation_measurement": None,
        "metadata_recovery_status": None,
    }

    if not isinstance(prompt, str) or not prompt:
        result["metadata_recovery_status"] = "invalid_prompt"
        return result

    expected_model_id = MODEL_IDS.get(model)
    if expected_model_id is None:
        result["metadata_recovery_status"] = "unverified_model_id"
        return result

    matches = _find_matching_conversations(snapshot, prompt)

    if len(matches) != 1:
        result["metadata_recovery_status"] = (
            "no_matching_conversation"
            if not matches
            else "ambiguous_matching_conversations"
        )
        return result

    conversation_id, user_step_index = matches[0]
    db_path = DB_DIR / f"{conversation_id}.db"

    if not db_path.is_file():
        result["metadata_recovery_status"] = "conversation_database_missing"
        return result

    try:
        connection = sqlite3.connect(
            f"file:{db_path.as_posix()}?mode=ro",
            uri=True,
            timeout=5,
        )
        try:
            rows = connection.execute(
                "SELECT idx, metadata FROM steps "
                "WHERE step_type = 15 ORDER BY idx"
            ).fetchall()
        finally:
            connection.close()

        usages = []

        for step_index, metadata in rows:
            if user_step_index is not None and step_index <= user_step_index:
                continue
            if not metadata:
                continue

            fields = _protobuf_fields(metadata)
            usage = _usage(metadata)
            if not usage:
                continue

            if usage["model_id"] != expected_model_id:
                continue

            input_tokens = usage["input_tokens"]
            output_tokens = usage["output_tokens"]

            if input_tokens is None or output_tokens is None:
                continue

            start = _timestamp(fields, 1)
            generation_start = _timestamp(fields, 6)
            completion = _timestamp(fields, 7)

            usages.append({
                **usage,
                "latency": (
                    completion - start
                    if start is not None and completion is not None
                    else None
                ),
                "generation": (
                    completion - generation_start
                    if generation_start is not None and completion is not None
                    else None
                ),
            })

        if not usages:
            result["metadata_recovery_status"] = (
                "no_verified_planner_usage"
            )
            return result

        result["prompt_tokens"] = sum(
            item["input_tokens"] for item in usages
        )
        result["completion_tokens"] = sum(
            item["output_tokens"] for item in usages
        )
        result["total_tokens"] = (
            result["prompt_tokens"] + result["completion_tokens"]
        )
        result["cached_prompt_tokens"] = sum(
            item["cache_read_tokens"] for item in usages
        )

        latencies = [
            item["latency"] for item in usages
            if item["latency"] is not None and item["latency"] >= 0
        ]
        generations = [
            item["generation"] for item in usages
            if item["generation"] is not None and item["generation"] >= 0
        ]

        if len(latencies) == len(usages):
            result["latency_seconds"] = round(sum(latencies), 6)
            result["latency_measurement"] = (
                "antigravity_internal_request_to_completion"
            )

        if len(generations) == len(usages):
            generation_seconds = sum(generations)
            result["generation_seconds"] = round(
                generation_seconds, 6
            )
            result["generation_measurement"] = (
                "antigravity_internal_generation_interval"
            )

            if generation_seconds > 0:
                result["generation_tokens_per_second"] = round(
                    result["completion_tokens"] / generation_seconds,
                    3,
                )

        result["metadata_recovery_status"] = (
            f"recovered:{conversation_id}"
        )
        return result

    except (OSError, sqlite3.Error, ValueError, TypeError) as exc:
        result["metadata_recovery_status"] = (
            f"recovery_error:{type(exc).__name__}:{exc}"
        )
        return result
