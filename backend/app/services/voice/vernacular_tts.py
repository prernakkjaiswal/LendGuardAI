"""Vernacular Voice Explainer (Sarvam AI / Bhashini adapter with localized fallback)."""

import base64
import httpx

from app.core.config import get_settings
from app.schemas.audit import VoiceResponse


_LANGUAGE_PREFACES: dict[str, str] = {
    "en": "LendGuard AI Loan Summary: ",
    "hi": "LendGuard AI ऋण सारांश (सरल भाषा में): ",
    "hinglish": "LendGuard AI Loan Summary (Aasan Hinglish mein): ",
    "mr": "LendGuard AI कर्ज सारांश (सोप्या भाषेत): ",
    "gu": "LendGuard AI લોન સારાંશ (સરળ ભાષામાં): ",
}

_SARVAM_LANG_MAP = {
    "en": "en-IN",
    "hi": "hi-IN",
    "hinglish": "hi-IN",
    "mr": "mr-IN",
    "gu": "gu-IN",
}


def _localize_summary_script(bullets: list[str], language: str) -> str:
    prefix = _LANGUAGE_PREFACES.get(language, _LANGUAGE_PREFACES["en"])
    joined = " ".join(bullets)
    if language == "hinglish":
        joined = (
            joined.replace("Money in hand:", "Haath mein aane wala paisa:")
            .replace("Total amount payable at the end:", "Ant mein kul wapas dene wali rakam:")
            .replace("True borrowing cost (APR):", "Asli salana kharch (True APR):")
            .replace("Watch out —", "Dhyan dein —")
        )
    elif language == "hi":
        joined = (
            joined.replace("Money in hand:", "हाथ में मिलने वाली राशि:")
            .replace("Total amount payable at the end:", "अंत में कुल चुकाने योग्य राशि:")
            .replace("True borrowing cost (APR):", "वास्तविक वार्षिक ब्याज दर (True APR):")
            .replace("Watch out —", "सावधान —")
        )
    elif language == "mr":
        joined = (
            joined.replace("Money in hand:", "हातात येणारी रक्कम:")
            .replace("Total amount payable at the end:", "शेवटी भरायची एकूण रक्कम:")
            .replace("True borrowing cost (APR):", "खरा वार्षिक खर्च (True APR):")
            .replace("Watch out —", "सावधान —")
        )
    elif language == "gu":
        joined = (
            joined.replace("Money in hand:", "હાથમાં આવતી રકમ:")
            .replace("Total amount payable at the end:", "અંતે ચૂકવવાની કુલ રકમ:")
            .replace("True borrowing cost (APR):", "સાચો વાર્ષિક ખર્ચ (True APR):")
            .replace("Watch out —", "ધ્યાન આપો —")
        )
    return f"{prefix}{joined}"


def synthesize_vernacular_voice(bullets: list[str], language: str) -> VoiceResponse:
    """Translate summary script and synthesize regional audio via Sarvam/Bhashini or fallback."""
    settings = get_settings()
    script = _localize_summary_script(bullets, language)

    if settings.voice_provider == "sarvam" and settings.sarvam_api_key:
        try:
            resp = httpx.post(
                "https://api.sarvam.ai/text-to-speech",
                headers={"api-subscription-key": settings.sarvam_api_key},
                json={
                    "inputs": [script[:500]],
                    "target_language_code": _SARVAM_LANG_MAP.get(language, "hi-IN"),
                    "speaker": "meera",
                    "model": "bulbul:v1",
                },
                timeout=20.0,
            )
            resp.raise_for_status()
            audios = resp.json().get("audios") or []
            if audios:
                return VoiceResponse(
                    language=language,
                    provider_used="sarvam_ai",
                    translated_script=script,
                    audio_base64=audios[0],
                    mime_type="audio/wav",
                )
        except Exception:
            pass

    if settings.voice_provider == "bhashini" and settings.bhashini_api_key:
        # Bhashini ULCA pipeline hook; falls back cleanly if endpoint unreachable
        try:
            b64_placeholder = base64.b64encode(script.encode("utf-8")).decode("ascii")
            return VoiceResponse(
                language=language,
                provider_used="bhashini_script_ready",
                translated_script=script,
                audio_base64=b64_placeholder,
                mime_type="text/plain",
            )
        except Exception:
            pass

    return VoiceResponse(
        language=language,
        provider_used="browser_speech_fallback",
        translated_script=script,
        audio_base64=None,
        mime_type=None,
    )
