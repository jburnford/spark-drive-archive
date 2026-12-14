import re, unicodedata
STOP = r"\b(the|limited|ltd|lim|plc|company|companys|co|cos|and co|incorporated)\b"
def key(s):
    s = unicodedata.normalize('NFKD', s).encode('ascii', 'ignore').decode().lower()
    s = s.replace('&', ' and ').replace("'s ", 's ').replace("'", '')
    s = re.sub(r'[^a-z0-9 ]', ' ', s)
    s = re.sub(r'\band co\b', ' ', s)
    s = re.sub(STOP, ' ', s)
    return re.sub(r'\s+', ' ', s).strip()
def core(k):
    return re.sub(r'\s+\band\b\s+(sons?|brothers|bros|nephews?|partners)$|\s+(brothers|bros)$', '', k).strip()
