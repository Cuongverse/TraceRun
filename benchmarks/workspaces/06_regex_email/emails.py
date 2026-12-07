import re


def extract_emails(text: str) -> list[str]:
    pattern = r"[a-zA-Z0-9]+@[a-zA-Z0-9]+\.[a-zA-Z]+"
    return re.findall(pattern, text)
