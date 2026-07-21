"""Feed only excerpts to prompt builder for verification results."""
from daemon.qpp_daemon.verification.engine import VerificationReport


def build_prompt_excerpts(report: VerificationReport) -> list[str]:
    """Only excerpts and short signatures go to prompt; full logs stay as artifacts."""
    excerpts = list(report.excerpts)
    # Include brief signatures, not full output
    for sig in report.error_signatures:
        short = sig[:200]  # Truncate long signatures
        if short not in excerpts:
            excerpts.append(short)
    return excerpts
