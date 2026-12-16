"""Custom Alexa skill endpoint: "Alexa, open cruise director" -> text announcement.

Amazon calls this over the public internet (Tailscale Funnel), so every request
is verified per Amazon's rules for self-hosted skill endpoints:
signature cert URL format, cert chain to a trusted root, SAN echo-api.amazon.com,
SHA-256 RSA signature over the raw body, timestamp within 150s, and our skill ID.
"""

import base64
import json
import logging
import posixpath
import threading
import time
import urllib.request
from datetime import datetime, timezone
from urllib.parse import urlparse

import certifi
from cryptography import x509
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding

log = logging.getLogger("announcer.alexa")

MAX_SKEW = 150
_cert_cache = {}
_cache_lock = threading.Lock()
_roots = None


def _trusted_roots():
    global _roots
    if _roots is None:
        with open(certifi.where(), "rb") as f:
            _roots = x509.load_pem_x509_certificates(f.read())
    return _roots


def _valid_cert_url(url):
    u = urlparse(url)
    path = posixpath.normpath(u.path) if u.path else ""
    return (
        u.scheme.lower() == "https"
        and (u.hostname or "").lower() == "s3.amazonaws.com"
        and u.port in (None, 443)
        and path.startswith("/echo.api/")
    )


def _verify_chain(chain):
    now = datetime.now(timezone.utc)
    for cert in chain:
        if not cert.not_valid_before_utc <= now <= cert.not_valid_after_utc:
            raise ValueError("certificate in chain not currently valid")
    leaf = chain[0]
    san = leaf.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    if "echo-api.amazon.com" not in san.get_values_for_type(x509.DNSName):
        raise ValueError("leaf SAN missing echo-api.amazon.com")
    for child, parent in zip(chain, chain[1:]):
        child.verify_directly_issued_by(parent)
    top = chain[-1]
    for root in _trusted_roots():
        if root == top:
            return
        if root.subject == top.issuer:
            try:
                top.verify_directly_issued_by(root)
                return
            except Exception:
                continue
    raise ValueError("chain does not lead to a trusted root")


def _leaf_for(url):
    with _cache_lock:
        cached = _cert_cache.get(url)
    if cached and cached.not_valid_after_utc > datetime.now(timezone.utc):
        return cached
    with urllib.request.urlopen(url, timeout=5) as resp:
        chain = x509.load_pem_x509_certificates(resp.read())
    _verify_chain(chain)
    with _cache_lock:
        _cert_cache[url] = chain[0]
    return chain[0]


def verify_request(headers, body, skill_id):
    """Return the parsed request if it is a genuine Alexa request for our skill, else raise."""
    if not skill_id:
        raise ValueError("ALEXA_SKILL_ID not configured")
    cert_url = headers.get("SignatureCertChainUrl", "")
    sig = headers.get("Signature-256", "")
    if not cert_url or not sig or not _valid_cert_url(cert_url):
        raise ValueError("missing/invalid signature headers")
    leaf = _leaf_for(cert_url)
    leaf.public_key().verify(base64.b64decode(sig), body, padding.PKCS1v15(), hashes.SHA256())

    req = json.loads(body)
    ts = datetime.strptime(req["request"]["timestamp"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    if abs(time.time() - ts.timestamp()) > MAX_SKEW:
        raise ValueError("stale timestamp")
    app_id = (req.get("context", {}).get("System", {}).get("application", {}).get("applicationId")
              or req.get("session", {}).get("application", {}).get("applicationId"))
    if app_id != skill_id:
        raise ValueError(f"unexpected skill id {app_id}")
    return req


def _speech(text, end=True, reprompt=None):
    resp = {"outputSpeech": {"type": "PlainText", "text": text}, "shouldEndSession": end}
    if reprompt:
        resp["reprompt"] = {"outputSpeech": {"type": "PlainText", "text": reprompt}}
    return {"version": "1.0", "response": resp}


def _quiet_end():
    return {"version": "1.0", "response": {"shouldEndSession": True}}


def handle(req, announce_text):
    """Dispatch a verified request. announce_text(message) does the announcement."""
    r = req["request"]
    kind = r["type"]
    if kind == "LaunchRequest":
        # Chain straight into the announce intent so Alexa asks for the message.
        return {"version": "1.0", "response": {
            "directives": [{"type": "Dialog.Delegate",
                            "updatedIntent": {"name": "AnnounceIntent", "confirmationStatus": "NONE",
                                              "slots": {"message": {"name": "message", "confirmationStatus": "NONE"}}}}],
            "shouldEndSession": False}}
    if kind == "IntentRequest":
        intent = r["intent"]
        name = intent["name"]
        if name == "AnnounceIntent":
            if r.get("dialogState") in ("STARTED", "IN_PROGRESS"):
                return {"version": "1.0", "response": {"directives": [{"type": "Dialog.Delegate"}],
                                                       "shouldEndSession": False}}
            message = (intent.get("slots", {}).get("message", {}).get("value") or "").strip()
            if not message:
                return _speech("I didn't catch that. What's the announcement?", end=False,
                               reprompt="What's the announcement?")
            announce_text(message)
            return _quiet_end()
        if name in ("AMAZON.CancelIntent", "AMAZON.StopIntent", "AMAZON.NavigateHomeIntent"):
            return _speech("Okay, cancelled.")
        if name == "AMAZON.HelpIntent":
            return _speech("Tell me what to announce, like: dinner is ready.", end=False,
                           reprompt="What's the announcement?")
        return _speech("Sorry, I can only make announcements.")
    return _quiet_end()  # SessionEndedRequest etc.
