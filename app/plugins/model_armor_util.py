"""Helpers that turn a Model Armor sanitization result into readable matches."""

from google.cloud.modelarmor_v1.types import (
    FilterMatchState,
    SanitizeModelResponseResponse,
    SanitizeUserPromptResponse,
)


def parse_model_armor_response(
    response: SanitizeModelResponseResponse | SanitizeUserPromptResponse,
) -> list[str] | None:
    """Returns the names of matched filters, or None when nothing matched."""
    result = response.sanitization_result
    if not result or result.filter_match_state == FilterMatchState.NO_MATCH_FOUND:
        return None
    detected: list[str] = []
    matches = result.filter_results
    if (
        "csam" in matches
        and matches["csam"].csam_filter_filter_result.match_state
        == FilterMatchState.MATCH_FOUND
    ):
        detected.append("CSAM")
    if (
        "malicious_uris" in matches
        and matches["malicious_uris"].malicious_uri_filter_result.match_state
        == FilterMatchState.MATCH_FOUND
    ):
        detected.append("Malicious URIs")
    if "rai" in matches:
        rai = matches["rai"].rai_filter_result
        if rai.match_state == FilterMatchState.MATCH_FOUND:
            detected.extend(
                k
                for k, v in rai.rai_filter_type_results.items()
                if v.match_state == FilterMatchState.MATCH_FOUND
            )
    if (
        "pi_and_jailbreak" in matches
        and matches["pi_and_jailbreak"].pi_and_jailbreak_filter_result.match_state
        == FilterMatchState.MATCH_FOUND
    ):
        detected.append("Prompt Injection and Jailbreaking")
    if "sdp" in matches:
        sdp = matches["sdp"].sdp_filter_result
        if (
            sdp.inspect_result
            and sdp.inspect_result.match_state == FilterMatchState.MATCH_FOUND
        ):
            detected.extend(
                f.info_type.replace("_", " ").capitalize()
                for f in sdp.inspect_result.findings
            )
        if (
            sdp.deidentify_result
            and sdp.deidentify_result.match_state == FilterMatchState.MATCH_FOUND
        ):
            detected.extend(
                t.replace("_", " ").capitalize() for t in sdp.deidentify_result.info_types
            )
    return detected or ["Unclassified Model Armor match"]
