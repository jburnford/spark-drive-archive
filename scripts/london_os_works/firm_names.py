"""Firm names as the directory prints them."""
import re

PARTNER = (r"(?:,\s+[A-Z][A-Za-z'.-]+(?:\s+[A-Z][A-Za-z'.-]+)?)*(?:\s*&\s*(?:Co\.?|Sons?|Brothers|Bros\.?|"
           r"[A-Z][A-Za-z'.-]+(?:\s+[A-Z][A-Za-z'.-]+)?))?(?:\s+(?:Ltd|Lim|Limited)\.?)?")


def full_firm(name, text):
    """The parser cuts a partnership at its first comma ('Peek' for 'Peek, Frean & Co.'): take the partners back."""
    if not name or ',' in name:
        return name
    m = re.match(r'\s*(?:\d[\dA-Za-z&, ]*?\s)?' + re.escape(name) + PARTNER, text or '')
    extra = m.group(0)[m.group(0).find(name) + len(name):] if m else ''
    return m.group(0).strip().lstrip('0123456789& ,') if extra.startswith(',') and '&' in extra else name
