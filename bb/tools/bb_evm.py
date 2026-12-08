"""Read-only EVM helpers: selectors, eth_call, raw storage.

Contract work needs proof you can point at: a selector, a call result, a storage
slot that should have been private. Everything here is read-only — no signing, no
broadcast — so it is safe to run against a mainnet fork or the live chain.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _bbcommon as common  # noqa: E402

_ADDRESS = re.compile(r"^0x[0-9a-fA-F]{40}$")
_SLOT = re.compile(r"^(0x[0-9a-fA-F]{1,64}|\d+)$")


def _keccak(signature: str) -> str:
    try:
        from Crypto.Hash import keccak
    except ImportError as exc:
        raise RuntimeError(
            "pycryptodome is not installed — `pip install pycryptodome`, or use "
            "`cast sig` if Foundry is available"
        ) from exc
    digest = keccak.new(digest_bits=256)
    digest.update(signature.strip().encode())
    return "0x" + digest.hexdigest()


def _rpc(url: str, method: str, params: list, timeout: int = 30) -> dict:
    import requests
    payload = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    response = requests.post(url, json=payload, timeout=timeout,
                             headers={"Content-Type": "application/json"})
    response.raise_for_status()
    return response.json()


def _error(body: dict) -> str:
    err = body.get("error")
    if not err:
        return ""
    if isinstance(err, dict):
        return f"RPC error {err.get('code')}: {err.get('message')}"
    return f"RPC error: {err}"


def bb_evm_selector(signature: str) -> str:
    """Compute the 4-byte selector for a function signature.

    signature: canonical form without spaces, e.g. "transfer(address,uint256)"
    """
    cleaned = re.sub(r"\s+", "", signature or "")
    if "(" not in cleaned or not cleaned.endswith(")"):
        return f"not a signature: {signature!r} — expected e.g. transfer(address,uint256)"
    selector = _keccak(cleaned)[:10]
    return f"{cleaned} -> {selector}"


def bb_evm_chain_id(rpc_url: str, timeout: int = 20) -> str:
    """Ask an RPC endpoint which chain it serves.

    rpc_url: JSON-RPC endpoint, e.g. https://bsc-dataseed.binance.org
    timeout: seconds before the request is abandoned
    """
    try:
        body = _rpc(rpc_url, "eth_chainId", [], timeout)
    except Exception as exc:  # noqa: BLE001
        return f"request failed: {type(exc).__name__}: {exc}"
    if _error(body):
        return _error(body)
    raw = body.get("result", "")
    try:
        return f"chainId {int(raw, 16)} (0x{int(raw, 16):x})"
    except (TypeError, ValueError):
        return f"chainId raw: {raw!r}"


def bb_evm_call(rpc_url: str, to: str, data: str = "", signature: str = "",
                block: str = "latest", timeout: int = 30) -> str:
    """Run eth_call against a contract and return the decoded-looking result.

    rpc_url: JSON-RPC endpoint
    to: contract address, 0x + 40 hex characters
    data: calldata as 0x-prefixed hex, including the selector
    signature: alternative to data — a signature with no arguments, e.g. "totalSupply()"
    block: latest, earliest, pending or a block number
    timeout: seconds before the request is abandoned
    """
    if not _ADDRESS.match(to or ""):
        return f"not an address: {to!r}"
    if not data and signature:
        data = _keccak(signature)[:10]
    if not data:
        return "give data or signature"

    try:
        body = _rpc(rpc_url, "eth_call", [{"to": to, "data": data}, block], timeout)
    except Exception as exc:  # noqa: BLE001
        return f"request failed: {type(exc).__name__}: {exc}"
    if _error(body):
        return _error(body)

    result = body.get("result", "")
    if not result or result == "0x":
        return "empty result — the call reverted or the function returns nothing"
    payload = result[2:] if result.startswith("0x") else result
    words = [payload[index:index + 64] for index in range(0, len(payload), 64)]
    as_int = int(payload, 16) if payload else 0
    return (
        f"eth_call {to} {data} @ {block}\n"
        f"raw: {result}\n"
        f"as uint: {as_int}\n"
        f"words ({len(words)}): " + " ".join(words[:8]) + (" ..." if len(words) > 8 else "")
    )


def bb_evm_storage(rpc_url: str, address: str, slot: str, block: str = "latest",
                   timeout: int = 30) -> str:
    """Read a raw storage slot — the way a 'private' variable is actually public.

    rpc_url: JSON-RPC endpoint
    address: contract address, 0x + 40 hex characters
    slot: storage slot, decimal or 0x-prefixed hex
    block: latest, earliest, pending or a block number
    timeout: seconds before the request is abandoned
    """
    if not _ADDRESS.match(address or ""):
        return f"not an address: {address!r}"
    if not _SLOT.match(slot or ""):
        return f"not a slot: {slot!r}"
    normalised = hex(int(slot, 16)) if slot.lower().startswith("0x") else hex(int(slot))

    try:
        body = _rpc(rpc_url, "eth_getStorageAt", [address, normalised, block], timeout)
    except Exception as exc:  # noqa: BLE001
        return f"request failed: {type(exc).__name__}: {exc}"
    if _error(body):
        return _error(body)

    raw = body.get("result", "0x")
    payload = raw[2:] if raw.startswith("0x") else raw
    as_int = int(payload, 16) if payload else 0
    return f"slot {normalised} of {address}\nraw: {raw}\nas uint: {as_int}"
