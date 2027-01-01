import re

_REPLY_HEADER = re.compile(
    r"(?is)(?:^|\n|\s)On .{8,240}?wrote:\s*",
)
_ORIGINAL_MESSAGE = re.compile(
    r"(?is)(?:^|\n)-{2,}\s*Original Message\s*-{2,}.*$",
)
_OUTLOOK_HEADER = re.compile(
    r"(?is)(?:^|\n)From:\s.+\nSent:\s.+$",
)
_SIGNATURE = re.compile(r"(?m)^--\s*$")


def clean_reply_text(body: str) -> str:
    """Keep only the new reply, without the quoted original or mailbox footer."""
    text = (
        (body or "")
        .replace("\r\n", "\n")
        .replace("\r", "\n")
        .replace("\u202f", " ")
        .replace("\xa0", " ")
        .strip()
    )
    if not text:
        return ""

    header = _REPLY_HEADER.search(text)
    if header:
        text = text[: header.start()].strip()

    original = _ORIGINAL_MESSAGE.search(text)
    if original:
        text = text[: original.start()].strip()

    outlook = _OUTLOOK_HEADER.search(text)
    if outlook:
        text = text[: outlook.start()].strip()

    kept: list[str] = []
    for line in text.split("\n"):
        if line.strip().startswith(">"):
            break
        kept.append(line.rstrip())
    text = "\n".join(kept).strip()

    signature = _SIGNATURE.search(text)
    if signature:
        text = text[: signature.start()].strip()

    return text
