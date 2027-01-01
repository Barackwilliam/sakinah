"""Links that advertisers type: a website address, or a phone number that opens a WhatsApp chat."""


def as_url(link):
    l = (link or "").strip()
    if not l: return ""
    digits = "".join(c for c in l if c.isdigit())
    if not l.lower().startswith(("http://", "https://")) and 9 <= len(digits) <= 15:
        if digits.startswith("0"): digits = "255" + digits[1:]
        return f"https://wa.me/{digits}"
    return l if l.lower().startswith(("http://", "https://")) else "https://" + l
