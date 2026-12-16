"""Single Meta Graph API version configuration for live collectors.

Legacy observations retain their own API version. Change DEFAULT_VERSION only
after running the read-only compatibility workflow against CANDIDATE_VERSION.
"""
import os
import re

DEFAULT_VERSION = "v26.0"
CANDIDATE_VERSION = "v26.0"
LEGACY_VERSION = "v21.0"
VERSION_PATTERN = re.compile(r"v[1-9][0-9]*\.0\Z")


def valid_version(value):
    return isinstance(value, str) and VERSION_PATTERN.fullmatch(value) is not None


def graph_config():
    version = os.environ.get("META_GRAPH_API_VERSION", DEFAULT_VERSION)
    if not valid_version(version):
        raise ValueError("META_GRAPH_API_VERSION inválida; use vNN.0")
    return version, f"https://graph.facebook.com/{version}"
