"""ISO-3166 country reference (alpha-2, alpha-3, English name) + common aliases."""
from __future__ import annotations

import re
import unicodedata

_RAW = """AF AFG Afghanistan|AL ALB Albania|DZ DZA Algeria|AD AND Andorra|AO AGO Angola|AG ATG Antigua and Barbuda|
AR ARG Argentina|AM ARM Armenia|AU AUS Australia|AT AUT Austria|AZ AZE Azerbaijan|BS BHS Bahamas|BH BHR Bahrain|
BD BGD Bangladesh|BB BRB Barbados|BY BLR Belarus|BE BEL Belgium|BZ BLZ Belize|BJ BEN Benin|BT BTN Bhutan|
BO BOL Bolivia|BA BIH Bosnia and Herzegovina|BW BWA Botswana|BR BRA Brazil|BN BRN Brunei|BG BGR Bulgaria|
BF BFA Burkina Faso|BI BDI Burundi|CV CPV Cabo Verde|KH KHM Cambodia|CM CMR Cameroon|CA CAN Canada|
CF CAF Central African Republic|TD TCD Chad|CL CHL Chile|CN CHN China|CO COL Colombia|KM COM Comoros|
CG COG Congo|CD COD Democratic Republic of the Congo|CR CRI Costa Rica|CI CIV Cote d'Ivoire|HR HRV Croatia|
CU CUB Cuba|CY CYP Cyprus|CZ CZE Czechia|DK DNK Denmark|DJ DJI Djibouti|DM DMA Dominica|DO DOM Dominican Republic|
EC ECU Ecuador|EG EGY Egypt|SV SLV El Salvador|GQ GNQ Equatorial Guinea|ER ERI Eritrea|EE EST Estonia|
SZ SWZ Eswatini|ET ETH Ethiopia|FJ FJI Fiji|FI FIN Finland|FR FRA France|GA GAB Gabon|GM GMB Gambia|
GE GEO Georgia|DE DEU Germany|GH GHA Ghana|GR GRC Greece|GD GRD Grenada|GT GTM Guatemala|GN GIN Guinea|
GW GNB Guinea-Bissau|GY GUY Guyana|HT HTI Haiti|HN HND Honduras|HK HKG Hong Kong|HU HUN Hungary|IS ISL Iceland|
IN IND India|ID IDN Indonesia|IR IRN Iran|IQ IRQ Iraq|IE IRL Ireland|IL ISR Israel|IT ITA Italy|JM JAM Jamaica|
JP JPN Japan|JO JOR Jordan|KZ KAZ Kazakhstan|KE KEN Kenya|KI KIR Kiribati|KP PRK North Korea|KR KOR South Korea|
XK XKX Kosovo|KW KWT Kuwait|KG KGZ Kyrgyzstan|LA LAO Laos|LV LVA Latvia|LB LBN Lebanon|LS LSO Lesotho|
LR LBR Liberia|LY LBY Libya|LI LIE Liechtenstein|LT LTU Lithuania|LU LUX Luxembourg|MO MAC Macao|
MG MDG Madagascar|MW MWI Malawi|MY MYS Malaysia|MV MDV Maldives|ML MLI Mali|MT MLT Malta|MH MHL Marshall Islands|
MR MRT Mauritania|MU MUS Mauritius|MX MEX Mexico|FM FSM Micronesia|MD MDA Moldova|MC MCO Monaco|MN MNG Mongolia|
ME MNE Montenegro|MA MAR Morocco|MZ MOZ Mozambique|MM MMR Myanmar|NA NAM Namibia|NR NRU Nauru|NP NPL Nepal|
NL NLD Netherlands|NZ NZL New Zealand|NI NIC Nicaragua|NE NER Niger|NG NGA Nigeria|MK MKD North Macedonia|
NO NOR Norway|OM OMN Oman|PK PAK Pakistan|PW PLW Palau|PS PSE Palestine|PA PAN Panama|PG PNG Papua New Guinea|
PY PRY Paraguay|PE PER Peru|PH PHL Philippines|PL POL Poland|PT PRT Portugal|PR PRI Puerto Rico|QA QAT Qatar|
RO ROU Romania|RU RUS Russia|RW RWA Rwanda|KN KNA Saint Kitts and Nevis|LC LCA Saint Lucia|
VC VCT Saint Vincent and the Grenadines|WS WSM Samoa|SM SMR San Marino|ST STP Sao Tome and Principe|
SA SAU Saudi Arabia|SN SEN Senegal|RS SRB Serbia|SC SYC Seychelles|SL SLE Sierra Leone|SG SGP Singapore|
SK SVK Slovakia|SI SVN Slovenia|SB SLB Solomon Islands|SO SOM Somalia|ZA ZAF South Africa|SS SSD South Sudan|
ES ESP Spain|LK LKA Sri Lanka|SD SDN Sudan|SR SUR Suriname|SE SWE Sweden|CH CHE Switzerland|SY SYR Syria|
TW TWN Taiwan|TJ TJK Tajikistan|TZ TZA Tanzania|TH THA Thailand|TL TLS Timor-Leste|TG TGO Togo|TO TON Tonga|
TT TTO Trinidad and Tobago|TN TUN Tunisia|TR TUR Turkey|TM TKM Turkmenistan|TV TUV Tuvalu|UG UGA Uganda|
UA UKR Ukraine|AE ARE United Arab Emirates|GB GBR United Kingdom|US USA United States|UY URY Uruguay|
UZ UZB Uzbekistan|VU VUT Vanuatu|VA VAT Vatican City|VE VEN Venezuela|VN VNM Vietnam|YE YEM Yemen|ZM ZMB Zambia|
ZW ZWE Zimbabwe|GI GIB Gibraltar|GL GRL Greenland|IM IMN Isle of Man|JE JEY Jersey|GG GGY Guernsey|
BM BMU Bermuda|KY CYM Cayman Islands|RE REU Reunion|NC NCL New Caledonia|PF PYF French Polynesia"""

COUNTRIES: dict[str, dict] = {}
for _item in _RAW.replace("\n", "").split("|"):
    _a2, _a3, _name = _item.strip().split(" ", 2)
    COUNTRIES[_a2] = {"alpha2": _a2, "alpha3": _a3, "name": _name}

ALIASES = {
    "usa": "US", "u.s.": "US", "u.s.a.": "US", "united states of america": "US", "america": "US", "us": "US",
    "uk": "GB", "u.k.": "GB", "great britain": "GB", "britain": "GB", "england": "GB", "scotland": "GB",
    "wales": "GB", "northern ireland": "GB", "uae": "AE", "emirates": "AE", "south korea": "KR", "korea": "KR",
    "republic of korea": "KR", "russian federation": "RU", "czech republic": "CZ", "holland": "NL",
    "the netherlands": "NL", "deutschland": "DE", "turkiye": "TR", "türkiye": "TR", "viet nam": "VN",
    "ivory coast": "CI", "cote divoire": "CI", "kingdom of saudi arabia": "SA", "ksa": "SA", "macedonia": "MK",
    "swaziland": "SZ", "burma": "MM", "east timor": "TL", "drc": "CD", "dr congo": "CD", "persia": "IR",
    "espana": "ES", "españa": "ES", "brasil": "BR", "méxico": "MX", "schweiz": "CH", "suisse": "CH",
    "österreich": "AT", "osterreich": "AT", "italia": "IT", "polska": "PL", "nederland": "NL", "belgique": "BE",
    "danmark": "DK", "sverige": "SE", "norge": "NO", "suomi": "FI", "eire": "IE", "hongkong": "HK",
}

# A small set of large tech-hub cities -> country, used only to infer a country when a
# location string names the city alone. Extendable from imported data.
CITY_HINTS = {
    "new york": "US", "san francisco": "US", "seattle": "US", "austin": "US", "boston": "US", "chicago": "US",
    "los angeles": "US", "san jose": "US", "denver": "US", "atlanta": "US", "washington dc": "US",
    "london": "GB", "manchester": "GB", "edinburgh": "GB", "cambridge": "GB", "berlin": "DE", "munich": "DE",
    "münchen": "DE", "hamburg": "DE", "frankfurt": "DE", "paris": "FR", "amsterdam": "NL", "dublin": "IE",
    "madrid": "ES", "barcelona": "ES", "lisbon": "PT", "stockholm": "SE", "copenhagen": "DK", "oslo": "NO",
    "helsinki": "FI", "zurich": "CH", "zürich": "CH", "geneva": "CH", "vienna": "AT", "warsaw": "PL",
    "krakow": "PL", "prague": "CZ", "toronto": "CA", "vancouver": "CA", "montreal": "CA", "sydney": "AU",
    "melbourne": "AU", "singapore": "SG", "bangalore": "IN", "bengaluru": "IN", "hyderabad": "IN", "pune": "IN",
    "mumbai": "IN", "chennai": "IN", "new delhi": "IN", "delhi": "IN", "gurgaon": "IN", "gurugram": "IN",
    "noida": "IN", "karachi": "PK", "lahore": "PK", "islamabad": "PK", "rawalpindi": "PK", "faisalabad": "PK",
    "dubai": "AE", "abu dhabi": "AE", "riyadh": "SA", "doha": "QA", "cairo": "EG", "lagos": "NG", "nairobi": "KE",
    "cape town": "ZA", "johannesburg": "ZA", "tokyo": "JP", "seoul": "KR", "beijing": "CN", "shanghai": "CN",
    "shenzhen": "CN", "tel aviv": "IL", "istanbul": "TR", "sao paulo": "BR", "são paulo": "BR",
    "mexico city": "MX", "buenos aires": "AR", "kuala lumpur": "MY", "jakarta": "ID", "manila": "PH",
    "ho chi minh city": "VN", "hanoi": "VN", "bangkok": "TH", "dhaka": "BD", "colombo": "LK", "auckland": "NZ",
}

US_STATES = {"AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA", "HI", "ID", "IL", "IN", "IA", "KS", "KY",
             "LA", "ME", "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ", "NM", "NY", "NC", "ND",
             "OH", "OK", "OR", "PA", "RI", "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY", "DC"}


def _fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9 ]+", "", s.lower()).strip()


_BY_NAME = {_fold(v["name"]): k for k, v in COUNTRIES.items()}
_BY_NAME.update({_fold(k): v for k, v in ALIASES.items()})
_BY_A3 = {v["alpha3"]: k for k, v in COUNTRIES.items()}


def country_code(value: str | None) -> str | None:
    """Resolve a country name / alpha-2 / alpha-3 / alias to alpha-2, else None."""
    if not value:
        return None
    v = value.strip()
    if len(v) == 2 and v.upper() in COUNTRIES:
        return v.upper()
    if len(v) == 3 and v.upper() in _BY_A3:
        return _BY_A3[v.upper()]
    return _BY_NAME.get(_fold(v))


def country_name(code: str | None) -> str:
    return COUNTRIES.get((code or "").upper(), {}).get("name", "")


def alpha3(code: str | None) -> str:
    return COUNTRIES.get((code or "").upper(), {}).get("alpha3", "")


def find_country_in_text(text: str) -> str | None:
    folded = " " + _fold(text) + " "
    best = None
    for name, code in _BY_NAME.items():
        if len(name) < 4:
            continue
        if f" {name} " in folded:
            if best is None or len(name) > len(best[0]):
                best = (name, code)
    return best[1] if best else None
