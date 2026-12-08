#!/usr/bin/env python3
"""Detect bot-defense SDK frameworks in an AppGoblin get_app_sdks payload.

AppGoblin returns mapped vendors under company_categories and detected but
unmapped frameworks under unmapped_sdks. The Bot SDK column is deliberately
conservative: it lists explicit bot-defense SDK framework names (for example
PerimeterX_SDK.framework, DataDomeSDK.framework, AkamaiBMP.framework), not
every framework with "bot" in its name (Scanbot, chatbots, BottomSheet, ...).
"""
import re

_FRAMEWORK_PATTERNS = [
    re.compile(r"perimeterx", re.I),
    re.compile(r"^HUMAN\.framework$", re.I),
    re.compile(r"datadome", re.I),
    re.compile(r"arkose", re.I),
    re.compile(r"akamai(bap|bmp)", re.I),
    re.compile(r"wafmobilesdk", re.I),
    re.compile(r"kasada|netacea|imperva|radware", re.I),
    re.compile(r"distil", re.I),
    re.compile(r"recaptcha(?!interop)", re.I),
    re.compile(r"hcaptcha", re.I),
    re.compile(r"castlesdk|castle_flutter|^Castle\.framework$", re.I),
    re.compile(r"devicecheck|appattest", re.I),
]

_ACCOUNT_COMMERCE_FRAUD_PATTERNS = [
    re.compile(r"^Sift(\.bundle|SDK|Science)", re.I),
    re.compile(r"riskified", re.I),
    re.compile(r"fortersdk|^FTR(Auth|Common|3DS)", re.I),
    re.compile(r"Signifyd", re.I),
    re.compile(r"^CSBehavior\.framework$", re.I),
    re.compile(r"sardine", re.I),
    re.compile(r"bpkount|kountdatacollector|^Kount\.", re.I),
]

_ACCOUNT_COMMERCE_FRAUD_VENDOR_PATTERNS = [
    re.compile(r"sift\.com$", re.I),
    re.compile(r"riskified\.com$", re.I),
]

_DEVICE_BEHAVIORAL_PATTERNS = [
    re.compile(r"fingerprintpro", re.I),
    re.compile(r"TMXProfiling\.framework$", re.I),
    re.compile(r"^DeviceRisk\.(framework|bundle)$", re.I),
    re.compile(r"radarsdkfraud", re.I),
    re.compile(r"incognia", re.I),
    re.compile(r"seon", re.I),
    re.compile(r"fingerprintjs|fingerprintffi", re.I),
    re.compile(r"fraudforce", re.I),
]

_DEVICE_BEHAVIORAL_VENDOR_PATTERNS = [
    re.compile(r"fingerprint\.com$", re.I),
]

_MARKETING_AD_FRAUD_PATTERNS = [
    re.compile(r"cheqdetection|^cheq.*sdk", re.I),
]

_MARKETING_AD_FRAUD_VENDOR_PATTERNS = [
    re.compile(r"cheq", re.I),
]

_IDENTITY_VERIFICATION_PATTERNS = [
    re.compile(r"socuredocv", re.I),
    re.compile(r"^Persona2\.framework$", re.I),
    re.compile(r"^(AW)?Onfido\.framework$", re.I),
    re.compile(r"jumio", re.I),
    re.compile(r"veriff", re.I),
    re.compile(r"au10tix", re.I),
    re.compile(r"stripeidentity", re.I),
    re.compile(r"yotisdk|yotidocument|yotiface", re.I),
    re.compile(r"fourthline", re.I),
    re.compile(r"daon(document|face)", re.I),
]

_IDENTITY_VERIFICATION_VENDOR_PATTERNS = [
    re.compile(r"veriff\.com$", re.I),
    re.compile(r"onfido\.com$", re.I),
    re.compile(r"jumio\.com$", re.I),
]

_IDENTITY_RESOLUTION_PATTERNS = [
    re.compile(r"^UID2(\.framework|GMAPlugin\.framework)$", re.I),
]

_IDENTITY_RESOLUTION_VENDOR_PATTERNS = [
    re.compile(r"lotame\.com$", re.I),
    re.compile(r"id5\.io$", re.I),
]

_PAYMENT_RISK_PATTERNS = [
    re.compile(r"ppriskmagnes", re.I),
    re.compile(r"BraintreeDataCollector(?!_PrivacyInfo)", re.I),
    re.compile(r"^DyScanFraud\.framework$", re.I),
]

_LIVERAMP_PATTERNS = [
    re.compile(r"liveramp", re.I),
    re.compile(r"^IdentityLinkFeatureResourceBundle\.bundle$", re.I),
]

_LIVERAMP_VENDOR_PATTERNS = [
    re.compile(r"liveramp\.com$", re.I),
]

_VENDOR_PATTERNS = [
    re.compile(r"datadome\.co$", re.I),
    re.compile(r"humansecurity\.com$", re.I),
    re.compile(r"perimeterx\.net$", re.I),
    re.compile(r"kasada", re.I),
    re.compile(r"arkose", re.I),
    re.compile(r"netacea|imperva|radware", re.I),
    re.compile(r"cloudflare\.com$", re.I),
]


def _collect_artifact_names(value, out, suffixes):
    if isinstance(value, dict):
        for key, child in value.items():
            if isinstance(key, str) and key.endswith(suffixes):
                out.add(key)
            _collect_artifact_names(child, out, suffixes)
    elif isinstance(value, list):
        for child in value:
            _collect_artifact_names(child, out, suffixes)
    elif isinstance(value, str) and value.endswith(suffixes):
        out.add(value)


def _collect_framework_names(value, out):
    _collect_artifact_names(value, out, (".framework",))


def _collect_strings(value, out):
    if isinstance(value, dict):
        for key, child in value.items():
            if isinstance(key, str):
                out.append(key)
            _collect_strings(child, out)
    elif isinstance(value, list):
        for child in value:
            _collect_strings(child, out)
    elif isinstance(value, str):
        out.append(value)


def _dedupe_artifacts(names):
    """Prefer a .framework over a same-base .bundle resource artifact."""
    by_base = {}
    for name in names:
        base = re.sub(r"\.(framework|bundle)$", "", name, flags=re.I).lower()
        current = by_base.get(base)
        if current is None or (current.endswith(".bundle") and name.endswith(".framework")):
            by_base[base] = name
    return sorted(by_base.values())


def extract_bot_sdks(sdks):
    """Return sorted bot-defense SDK framework names found in sdks payload."""
    if not sdks:
        return []
    frameworks = set()
    _collect_framework_names(sdks.get("company_categories") or {}, frameworks)
    _collect_framework_names(sdks.get("unmapped_sdks") or {}, frameworks)
    hits = sorted(
        fw for fw in frameworks
        if any(pattern.search(fw) for pattern in _FRAMEWORK_PATTERNS)
    )
    if hits:
        return hits

    vendors = set()
    for vendor_map in (sdks.get("company_categories") or {}).values():
        if isinstance(vendor_map, dict):
            vendors.update(vendor_map.keys())
    return sorted(
        vendor for vendor in vendors
        if any(pattern.search(vendor) for pattern in _VENDOR_PATTERNS)
    )


def _extract_artifacts(sdks, patterns, vendor_patterns=()):
    if not sdks:
        return []
    artifacts = set()
    _collect_artifact_names(sdks.get("company_categories") or {}, artifacts, (".framework", ".bundle"))
    _collect_artifact_names(sdks.get("unmapped_sdks") or {}, artifacts, (".framework", ".bundle"))
    hits = _dedupe_artifacts(
        name for name in artifacts
        if any(pattern.search(name) for pattern in patterns)
    )
    if hits or not vendor_patterns:
        return hits

    vendors = set()
    for vendor_map in (sdks.get("company_categories") or {}).values():
        if isinstance(vendor_map, dict):
            vendors.update(vendor_map.keys())
    return sorted(
        vendor for vendor in vendors
        if any(pattern.search(vendor) for pattern in vendor_patterns)
    )


def extract_account_commerce_fraud_sdks(sdks):
    """Return sorted account/commerce fraud SDK artifacts found in sdks payload."""
    hits = _extract_artifacts(sdks, _ACCOUNT_COMMERCE_FRAUD_PATTERNS, _ACCOUNT_COMMERCE_FRAUD_VENDOR_PATTERNS)
    if hits:
        return hits
    strings = []
    _collect_strings(sdks or {}, strings)
    if any("clearsale.com.br" in s.lower() for s in strings):
        return ["clearsale.com.br"]
    if any("clearsaleapikey" in s.lower() for s in strings):
        return ["ClearSaleApiKey"]
    return []


def extract_device_behavioral_intelligence_sdks(sdks):
    """Return sorted device/behavioral intelligence SDK artifacts found in sdks payload."""
    return _extract_artifacts(sdks, _DEVICE_BEHAVIORAL_PATTERNS, _DEVICE_BEHAVIORAL_VENDOR_PATTERNS)


def extract_marketing_advertising_fraud_sdks(sdks):
    """Return sorted marketing/advertising fraud SDK artifacts found in sdks payload."""
    return _extract_artifacts(sdks, _MARKETING_AD_FRAUD_PATTERNS, _MARKETING_AD_FRAUD_VENDOR_PATTERNS)


def extract_device_intelligence_sdks(sdks):
    return extract_device_behavioral_intelligence_sdks(sdks)


def extract_fraud_decisioning_sdks(sdks):
    return extract_account_commerce_fraud_sdks(sdks)


def extract_fraud_device_sdks(sdks):
    """Backward-compatible union of device/behavioral and account/commerce fraud SDKs."""
    return sorted(set(extract_device_behavioral_intelligence_sdks(sdks)) | set(extract_account_commerce_fraud_sdks(sdks)))


def extract_identity_verification_sdks(sdks):
    """Return sorted identity-verification SDK artifacts found in sdks payload."""
    return _extract_artifacts(sdks, _IDENTITY_VERIFICATION_PATTERNS, _IDENTITY_VERIFICATION_VENDOR_PATTERNS)


def extract_identity_resolution_sdks(sdks):
    """Return sorted identity-resolution SDK artifacts found in sdks payload."""
    return _extract_artifacts(sdks, _IDENTITY_RESOLUTION_PATTERNS, _IDENTITY_RESOLUTION_VENDOR_PATTERNS)


def extract_payment_risk_sdks(sdks):
    """Return sorted payment-risk SDK artifacts found in sdks payload."""
    return _extract_artifacts(sdks, _PAYMENT_RISK_PATTERNS)


def extract_liveramp_sdks(sdks):
    """Return LiveRamp SDK evidence found in sdks payload.

    Counts mapped liveramp.com vendor detections, LiveRamp/IdentityLink
    framework or bundle artifacts, and LiveRamp ATS config strings. Ad
    mediation placement strings alone do not count as SDK evidence.
    """
    hits = _extract_artifacts(sdks, _LIVERAMP_PATTERNS, _LIVERAMP_VENDOR_PATTERNS)
    if hits:
        return hits
    strings = []
    _collect_strings(sdks or {}, strings)
    if any("liverampatsconfigid" in s.lower() for s in strings):
        return ["LiveRampATSConfigId"]
    if any("liverampatstestmode" in s.lower() for s in strings):
        return ["LiveRampATSTestMode"]
    return []
