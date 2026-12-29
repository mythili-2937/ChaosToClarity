def clean(text: str) -> str:
    """Normalise line endings for analysis. Preserve original text separately."""
    return text.replace("\r\n", "\n").replace("\r", "\n").replace("\x00", "").strip()
