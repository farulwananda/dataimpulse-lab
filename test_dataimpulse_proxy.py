#!/usr/bin/env python3
"""Simple credential test for a DataImpulse proxy."""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from typing import Dict


DEFAULT_TEST_URL = "https://api.ipify.org?format=json"


def load_dotenv(dotenv_path: Path) -> None:
    if not dotenv_path.exists():
        return

    for raw_line in dotenv_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue

        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip("'").strip('"')
        os.environ.setdefault(key, value)


def build_proxy_url(
    scheme: str,
    host: str,
    port: str,
    username: str,
    password: str,
) -> str:
    encoded_username = urllib.parse.quote(username, safe="")
    encoded_password = urllib.parse.quote(password, safe="")
    return f"{scheme}://{encoded_username}:{encoded_password}@{host}:{port}"


def load_settings(args: argparse.Namespace) -> Dict[str, str]:
    settings = {
        "scheme": args.scheme or os.getenv("DATAIMPULSE_PROXY_SCHEME", "http"),
        "host": args.host or os.getenv("DATAIMPULSE_PROXY_HOST", ""),
        "port": str(args.port or os.getenv("DATAIMPULSE_PROXY_PORT", "")),
        "username": args.username or os.getenv("DATAIMPULSE_PROXY_USERNAME", ""),
        "password": args.password or os.getenv("DATAIMPULSE_PROXY_PASSWORD", ""),
        "url": args.url or os.getenv("DATAIMPULSE_TEST_URL", DEFAULT_TEST_URL),
        "ca_file": args.ca_file or os.getenv("DATAIMPULSE_CA_FILE", ""),
    }

    missing = [key for key in ("host", "port", "username", "password") if not settings[key]]
    if missing:
        missing_env = ", ".join(f"DATAIMPULSE_PROXY_{name.upper()}" for name in missing)
        raise ValueError(
            "Missing proxy settings. Provide CLI args or set these env vars: "
            f"{missing_env}"
        )

    return settings


def str_to_bool(value: str | None) -> bool:
    if value is None:
        return False
    return value.strip().lower() in {"1", "true", "yes", "on"}


def build_ssl_context(ca_file: str, insecure: bool) -> ssl.SSLContext:
    if insecure:
        return ssl._create_unverified_context()

    if ca_file:
        return ssl.create_default_context(cafile=ca_file)

    return ssl.create_default_context()


def make_opener(
    proxy_url: str,
    *,
    ca_file: str,
    insecure: bool,
) -> urllib.request.OpenerDirector:
    proxy_handler = urllib.request.ProxyHandler(
        {
            "http": proxy_url,
            "https": proxy_url,
        }
    )
    https_handler = urllib.request.HTTPSHandler(
        context=build_ssl_context(ca_file=ca_file, insecure=insecure)
    )
    return urllib.request.build_opener(proxy_handler, https_handler)


def run_test(settings: Dict[str, str], timeout: int, insecure: bool) -> int:
    proxy_url = build_proxy_url(
        scheme=settings["scheme"],
        host=settings["host"],
        port=settings["port"],
        username=settings["username"],
        password=settings["password"],
    )
    opener = make_opener(
        proxy_url,
        ca_file=settings["ca_file"],
        insecure=insecure,
    )
    request = urllib.request.Request(
        settings["url"],
        headers={
            "User-Agent": "dataimpulse-credential-test/1.0",
            "Accept": "application/json,text/plain,*/*",
        },
    )

    safe_proxy = build_proxy_url(
        scheme=settings["scheme"],
        host=settings["host"],
        port=settings["port"],
        username=settings["username"],
        password="***",
    )

    print(f"Testing proxy: {safe_proxy}")
    print(f"Target URL: {settings['url']}")
    if settings["ca_file"]:
        print(f"CA file: {settings['ca_file']}")
    if insecure:
        print("SSL verify: disabled (`--insecure`) for troubleshooting")

    start = time.perf_counter()
    try:
        with opener.open(request, timeout=timeout) as response:
            elapsed = time.perf_counter() - start
            raw_body = response.read().decode("utf-8", errors="replace")
            print(f"Status: {response.status}")
            print(f"Elapsed: {elapsed:.2f}s")
            print("Response:")
            try:
                parsed = json.loads(raw_body)
                print(json.dumps(parsed, indent=2))
            except json.JSONDecodeError:
                print(raw_body)
            print("\nResult: SUCCESS - proxy credentials are working.")
            return 0
    except urllib.error.HTTPError as exc:
        elapsed = time.perf_counter() - start
        body = exc.read().decode("utf-8", errors="replace")
        print(f"Status: {exc.code}")
        print(f"Elapsed: {elapsed:.2f}s")
        print("Result: FAILED - proxy responded with an HTTP error.")
        if body:
            print("Response:")
            print(body)
        return 1
    except urllib.error.URLError as exc:
        elapsed = time.perf_counter() - start
        print(f"Elapsed: {elapsed:.2f}s")
        print("Result: FAILED - could not reach proxy or target URL.")
        print(f"Reason: {exc.reason}")
        if isinstance(exc.reason, ssl.SSLCertVerificationError):
            print("\nSSL verification failed.")
            print("Possible fixes:")
            print("1. Run `/Applications/Python 3.12/Install Certificates.command` on macOS.")
            print("2. Or install a CA bundle and pass it with `--ca-file /path/to/cert.pem`.")
            print("3. Or use `--insecure` only for temporary debugging.")
        return 2
    except TimeoutError:
        elapsed = time.perf_counter() - start
        print(f"Elapsed: {elapsed:.2f}s")
        print("Result: FAILED - request timed out.")
        return 3


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Test DataImpulse proxy credentials by making a real outbound request."
    )
    parser.add_argument("--host", help="Proxy host")
    parser.add_argument("--port", help="Proxy port")
    parser.add_argument("--username", help="Proxy username")
    parser.add_argument("--password", help="Proxy password")
    parser.add_argument(
        "--scheme",
        default=None,
        help="Proxy scheme, default: env DATAIMPULSE_PROXY_SCHEME or http",
    )
    parser.add_argument(
        "--url",
        default=None,
        help=f"Test URL, default: env DATAIMPULSE_TEST_URL or {DEFAULT_TEST_URL}",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=20,
        help="Request timeout in seconds (default: 20)",
    )
    parser.add_argument(
        "--ca-file",
        default=None,
        help="Custom CA bundle path for HTTPS verification",
    )
    parser.add_argument(
        "--insecure",
        action="store_true",
        help="Disable HTTPS certificate verification for troubleshooting only",
    )
    return parser.parse_args()


def main() -> int:
    load_dotenv(Path(".env"))
    args = parse_args()
    try:
        settings = load_settings(args)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 4

    insecure = args.insecure or str_to_bool(os.getenv("DATAIMPULSE_INSECURE"))
    return run_test(settings, timeout=args.timeout, insecure=insecure)


if __name__ == "__main__":
    raise SystemExit(main())
