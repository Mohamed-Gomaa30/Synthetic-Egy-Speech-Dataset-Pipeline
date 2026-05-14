SELECTION_REASONS = (
    "lowest_wer_degradation",
    "highest_mos_tiebreak",
    "lowest_synth_cer_tiebreak",
    "alphabetical_tiebreak",
    "lowest_synth_wer_fallback",
    "lowest_synth_wer_null_degradation",
)


def select_best(entries: list[dict], model_names: list[str]) -> dict:
    if not entries:
        return None

    accepted = [e for e in entries if e.get("accepted") is True]

    if accepted:
        with_deg = [e for e in accepted if e.get("wer_degradation") is not None]
        if with_deg:
            min_deg = min(e["wer_degradation"] for e in with_deg)
            tied = [e for e in with_deg if e["wer_degradation"] == min_deg]
            if len(tied) == 1:
                return {"entry": tied[0], "selection_reason": "lowest_wer_degradation"}
            best = _tiebreak(tied)
            reason = "lowest_wer_degradation" if best["model"] == tied[0]["model"] and len(tied) == 1 else _tiebreak_reason(tied, best)
            if reason == "lowest_wer_degradation":
                reason = _tiebreak_reason(tied, best)
            return {"entry": best, "selection_reason": reason}

        with_synth_wer = [e for e in accepted if e.get("synth_wer") is not None]
        if with_synth_wer:
            min_wer = min(e["synth_wer"] for e in with_synth_wer)
            best = [e for e in with_synth_wer if e["synth_wer"] == min_wer][0]
            return {"entry": best, "selection_reason": "lowest_synth_wer_null_degradation"}

        best = sorted(accepted, key=lambda e: e.get("model", ""))[0]
        return {"entry": best, "selection_reason": "lowest_synth_wer_null_degradation"}

    with_synth_wer = [e for e in entries if e.get("synth_wer") is not None]
    if with_synth_wer:
        min_wer = min(e["synth_wer"] for e in with_synth_wer)
        best = [e for e in with_synth_wer if e["synth_wer"] == min_wer][0]
        return {"entry": best, "selection_reason": "lowest_synth_wer_fallback"}

    best = sorted(entries, key=lambda e: e.get("model", ""))[0]
    return {"entry": best, "selection_reason": "lowest_synth_wer_fallback"}


def _tiebreak(tied: list[dict]) -> dict:
    with_mos = [e for e in tied if e.get("mos") is not None]
    if with_mos:
        max_mos = max(e["mos"] for e in with_mos)
        mos_tied = [e for e in with_mos if e["mos"] == max_mos]
        if len(mos_tied) == 1:
            return mos_tied[0]

    with_cer = [e for e in tied if e.get("synth_cer") is not None]
    if with_cer:
        min_cer = min(e["synth_cer"] for e in with_cer)
        cer_tied = [e for e in with_cer if e["synth_cer"] == min_cer]
        if len(cer_tied) == 1:
            return cer_tied[0]

    return sorted(tied, key=lambda e: e.get("model", ""))[0]


def _tiebreak_reason(tied: list[dict], best: dict) -> str:
    with_mos = [e for e in tied if e.get("mos") is not None]
    if with_mos:
        max_mos = max(e["mos"] for e in with_mos)
        mos_tied = [e for e in with_mos if e["mos"] == max_mos]
        if len(mos_tied) == 1:
            return "highest_mos_tiebreak"

    with_cer = [e for e in tied if e.get("synth_cer") is not None]
    if with_cer:
        min_cer = min(e["synth_cer"] for e in with_cer)
        cer_tied = [e for e in with_cer if e["synth_cer"] == min_cer]
        if len(cer_tied) == 1:
            return "lowest_synth_cer_tiebreak"

    return "alphabetical_tiebreak"
