"""A directory firm name in the form Grace's Guide titles firms, for a link-out search (nothing is fetched)."""
import re
from urllib.parse import quote_plus

FORENAME = {'hy': 'Henry', 'wm': 'William', 'jas': 'James', 'thos': 'Thomas', 'chas': 'Charles', 'geo': 'George',
            'jno': 'John', 'jn': 'John', 'saml': 'Samuel', 'robt': 'Robert', 'richd': 'Richard', 'edwd': 'Edward',
            'fredk': 'Frederick', 'benj': 'Benjamin', 'jsph': 'Joseph', 'alfd': 'Alfred'}
NAMES = set('''henry john james william thomas charles george david abram abraham joseph richard robert edward
frederick samuel alfred arthur walter benjamin peter daniel isaac jacob francis hugh andrew alexander matthew
nathaniel stephen philip ernest herbert'''.split())


def graces_name(firm):
    firm = re.sub(r"^([A-Z][\w']+) \(([A-Z][A-Z. ]*)\) ", r'\2 \1 ', firm)   # "Henley's (W. T.) Tel..." -> "W. T. Henley's Tel..."
    t = re.split(r';|\s\(', firm)[0]                                  # drop notes
    parts = t.split(', ')
    keep = [parts[0]]
    for x in parts[1:]:      # 'Brunner, Mond & Co.' continues the name; 'Thames sugar refinery' is the trade
        if re.search(r'\b(?!and\b)[a-z]', x):
            break
        keep.append(x)
    t = ', '.join(keep)
    t = re.sub(r',?\s*\b(Limited|Lim|Ltd|Limtd)\b\.?', '', t)
    t = re.sub(r'\(The\)|^The\s|"The"', '', t).strip(' ,.')
    w = t.split()
    if len(w) >= 2 and w[0][0].isupper() and w[0].isalpha():
        rest, fn = w[1:], []
        while rest and (re.fullmatch(r'[A-Z]\.', rest[0]) or rest[0].lower().strip('.') in NAMES
                        or rest[0].lower().strip('.') in FORENAME):
            x = rest.pop(0)
            fn.append(FORENAME.get(x.lower().strip('.'), x))
        if fn:   # 'Tate Hy. & Sons' -> 'Henry Tate & Sons'
            w = fn + [w[0]] + rest
    t = ' '.join(w).replace('&', 'and')
    t = re.sub(r'\bCo\.?$', 'Co', t)
    t = re.sub(r'\bCompy?\.?\b', 'Co', t)
    return re.sub(r'\s+', ' ', t).strip(' ,.')


def graces_url(name):
    return 'https://www.gracesguide.co.uk/index.php?search=' + quote_plus(name) + '&title=Special%3ASearch&go=Go'


if __name__ == '__main__':
    for f in ['Tate Henry & Sons, Thames sugar refinery', 'Tate Hy. & Sons', 'Lyle Abram & Sons Ltd, sugar refiners',
              'Bryant & May Ltd, match manufacturers', 'Brunner, Mond & Co. Ltd, chemical manufacturers',
              'Knight John & Sons, soap works & oil mills', 'Walmsley H. B. & Sons, malt roasters',
              'Thames Iron Works & Ship Building Co. Ltd', 'Gas Light & Coke Co.', 'Keiller James & Son, confectioners',
              'India Rubber, Gutta Percha & Telegraph Works Co. Ltd', 'Howards & Sons, manufacturing chemists',
              "Henley's (W. T.) Telegraph Works Co.", 'Limmer Asphalte Paving Co. Ltd', 'Farmer Thomas & Co. Ltd',
              'Clayton, Howlett & Co.', 'Simpson William & Co., petroleum merchants']:
        print(f'{f[:45]:45} -> {graces_name(f)}')
