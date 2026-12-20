"""One-shot PipeWire graph diagnostics for the remote CLI."""
from collections import defaultdict
import json
import subprocess

from sonora_wave import playback_nodes


def describe_audio(nodes, top, mode, pid):
    candidates = playback_nodes(nodes, pid if mode == "local" else None,
                                pid if mode == "spotify" else None)
    stream = max(candidates, key=lambda item: item["info"].get("state") == "running", default=None)
    if not stream:
        return {"state": "no-stream"}
    links = defaultdict(set)
    sinks = {}
    for item in nodes:
        info = item.get("info") or {}
        props = info.get("props", {})
        if item.get("type") == "PipeWire:Interface:Link":
            links[info.get("output-node-id")].add(info.get("input-node-id"))
        elif props.get("media.class") == "Audio/Sink":
            sinks[item["id"]] = props.get("node.description") or props.get("node.name")

    stream_id = stream["id"]
    visited, pending = set(), [stream_id]
    while pending:
        node_id = pending.pop()
        if node_id not in visited:
            visited.add(node_id)
            pending.extend(links[node_id] - visited)
    result = {"state": stream["info"].get("state"), "node": stream_id,
              "sinks": [sinks[i] for i in sorted(visited & sinks.keys()) if sinks[i]],
              "format": None, "channels": None, "sample_rate_hz": None,
              "buffer_period_ms": None, "xruns_and_errors": None}
    for line in reversed(top.splitlines()):
        fields = line.split()
        if len(fields) < 9 or fields[1] != str(stream_id):
            continue
        quantum, rate, errors = fields[2], fields[3], fields[8]
        if quantum.isdecimal() and rate.isdecimal() and int(rate):
            result["buffer_period_ms"] = round(1000 * int(quantum) / int(rate), 2)
        if errors.isdecimal():
            result["xruns_and_errors"] = int(errors)
        if len(fields) >= 12 and fields[10].isdecimal() and fields[11].isdecimal():
            result.update(format=fields[9], channels=int(fields[10]), sample_rate_hz=int(fields[11]))
        break
    return result


def diagnostics(mode, pid):
    def query(*command):
        return subprocess.check_output(command, text=True, timeout=4, stderr=subprocess.DEVNULL)

    try:
        nodes = json.loads(query("pw-dump", "-N"))
        return describe_audio(nodes, query("pw-top", "-b", "-n", "2"), mode, pid)
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        raise RuntimeError("Diagnostik memerlukan pw-dump, pw-top dan sesi PipeWire") from error
