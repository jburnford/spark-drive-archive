"""How an OS works label is read before the draft list's patterns are applied (shared by the map export and
the directory resolver)."""
import re

# spellings as printed on the OS sheets or typed by the coders
SPELL = [(r'\btanniery\b', 'tannery'), (r'\bjapaning\b', 'japanning'), (r'\bplanning\b', 'planing'),
         (r'\binstument\b', 'instrument'), (r'\bliqour\b', 'liquor'), (r'\bgraying dock', 'graving dock'),
         (r'\bindiarubber\b', 'india rubber'), (r'\bstationary\b', 'stationery'), (r'\bfurnature\b', 'furniture'),
         (r'\bmaufactory\b', 'manufactory'), (r'\bconfectionary\b', 'confectionery'), (r'\bplumbargo\b', 'plumbago'),
         (r'\benameling\b', 'enamelling'), (r'\bexcelsoir\b', 'excelsior'), (r'`', "'")]
PREM = r'(works|manufactory|factory|factories|mills?|distillery|refinery|yard)'


def os_text(name, prod=''):
    """'Fairfield Works (match)' -> '... match works'; 'Tobacco and Snuff Manufactory' -> '... snuff manufactory
    tobacco manufactory'; 'Tar and Resin Distillery' -> '... tar distillery resin distillery'."""
    t = f'{name} {prod}'.lower()
    for a, b in SPELL:
        t = re.sub(a, b, t)
    extra = [f'{p} works' for p in re.findall(r'\(([^)]*)\)', t)]
    for m in re.finditer(r'([a-z][a-z ,&]*?) ' + PREM + r'\b', re.sub(r'\(.*?\)', ' ', t)):
        parts = [x.strip() for x in re.split(r',| and | & ', m.group(1)) if x.strip()]
        if len(parts) > 1:
            extra += [f'{x} {m.group(2)}' for x in parts]
    return ' '.join([t] + extra)
