"""Which city has which time. Windows has no table that Python can read, so this is one, written down in November 2026 and checked in test.py against the IANA data 2026f.

A line is a country, its hours ahead of UTC in winter, the rule for its summer time or "-", and its cities. "=" gives another name for the same thing.
"*" behind a country: all of it has one time, so its name alone means the first city. Without it the name alone is not enough.
Left out on purpose: Cuba, which keeps its summer time from 2026 to the end of 2027 and plans to change its clocks again after that.
"""
import datetime as dt
import functools
import unicodedata

FROM = "November 2026"
SUN, THU, FRI = 6, 3, 4
# When summer time starts and ends: month, weekday, the first day of the month it can be (0: the last such weekday), the hour, and whose hour: "u" is UTC, "s" the city's winter time.
RULES = dict(
    eu=((3, SUN, 0, 1, "u"), (10, SUN, 0, 1, "u")),
    us=((3, SUN, 8, 2, "s"), (11, SUN, 1, 1, "s")),
    au=((10, SUN, 1, 2, "s"), (4, SUN, 1, 2, "s")),
    nz=((9, SUN, 0, 2, "s"), (4, SUN, 1, 2, "s")),
    chile=((9, SUN, 2, 4, "u"), (4, SUN, 2, 3, "u")),
    egypt=((4, FRI, 0, 0, "s"), (10, THU, 0, 23, "s")),
    israel=((3, FRI, 23, 2, "s"), (10, SUN, 0, 1, "s")),
    lebanon=((3, SUN, 0, 0, "s"), (10, SUN, 0, -1, "s")))

TABLE = """
UTC=GMT=Greenwich Mean Time=Universal Time * | 0 | - | UTC
Eastern Time=US Eastern Time=Eastern * | -5 | us | Eastern Time
Central Time=US Central Time * | -6 | us | Central Time
Mountain Time=US Mountain Time * | -7 | us | Mountain Time
Pacific Time=US Pacific Time=Pacific * | -8 | us | Pacific Time
United States=USA=US=U S=U S A=America | -5 | us | New York=New York City=NYC=Manhattan=Brooklyn, Washington DC=Washington D C=D C, Boston, Philadelphia, Miami, Atlanta, Orlando, Tampa, Charlotte, Detroit, Pittsburgh, Cleveland, Portland Maine
United States=USA=US=U S=U S A=America | -6 | us | Chicago, Houston, Dallas, Austin, San Antonio, New Orleans, Minneapolis, Nashville, Memphis, Milwaukee, Kansas City, Birmingham Alabama
United States=USA=US=U S=U S A=America | -7 | us | Denver, Salt Lake City, Albuquerque
United States=USA=US=U S=U S A=America | -7 | - | Phoenix
United States=USA=US=U S=U S A=America | -8 | us | Los Angeles=LA=L A=California=Hollywood, San Francisco, Seattle, San Diego, Las Vegas=Vegas, Sacramento, Portland Oregon, San Jose California
United States=USA=US=U S=U S A=America | -9 | us | Anchorage
United States=USA=US=U S=U S A=America | -10 | - | Honolulu=Hawaii
Canada | -3.5 | us | St John's=Saint John's=Newfoundland
Canada | -4 | us | Halifax
Canada | -5 | us | Toronto, Montreal, Ottawa, Quebec City
Canada | -5 | - | Winnipeg
Canada | -6 | - | Calgary, Edmonton, Regina
Canada | -7 | - | Vancouver
Mexico | -6 | - | Mexico City, Guadalajara, Monterrey
Mexico | -5 | - | Cancun
Mexico | -8 | us | Tijuana
Guatemala * | -6 | - | Guatemala City
Costa Rica * | -6 | - | San Jose Costa Rica
Panama * | -5 | - | Panama City Panama
Jamaica * | -5 | - | Kingston Jamaica
Dominican Republic * | -4 | - | Santo Domingo
Puerto Rico * | -4 | - | San Juan
Colombia * | -5 | - | Bogota, Medellin
Peru * | -5 | - | Lima
Ecuador | -5 | - | Quito, Guayaquil
Venezuela * | -4 | - | Caracas
Bolivia * | -4 | - | La Paz
Chile | -4 | chile | Santiago
Paraguay * | -3 | - | Asuncion
Brazil | -3 | - | Sao Paulo, Rio de Janeiro=Rio, Brasilia
Argentina * | -3 | - | Buenos Aires
Uruguay * | -3 | - | Montevideo
Iceland * | 0 | - | Reykjavik
United Kingdom=UK=U K=England=Britain=Great Britain * | 0 | eu | London, Manchester, Liverpool, Birmingham England, Edinburgh=Scotland, Glasgow, Cardiff=Wales, Belfast
Ireland * | 0 | eu | Dublin
Portugal | 0 | eu | Lisbon, Porto
Spain | 1 | eu | Madrid, Barcelona
France * | 1 | eu | Paris, Lyon, Marseille
Germany * | 1 | eu | Berlin, Munich, Hamburg, Frankfurt, Cologne
Netherlands=Holland * | 1 | eu | Amsterdam, Rotterdam
Belgium * | 1 | eu | Brussels
Luxembourg * | 1 | eu | Luxembourg City
Switzerland * | 1 | eu | Zurich, Geneva
Austria * | 1 | eu | Vienna
Italy * | 1 | eu | Rome, Milan
Malta * | 1 | eu | Valletta
Denmark * | 1 | eu | Copenhagen
Norway * | 1 | eu | Oslo
Sweden * | 1 | eu | Stockholm
Poland * | 1 | eu | Warsaw, Krakow
Czech Republic=Czechia * | 1 | eu | Prague
Slovakia * | 1 | eu | Bratislava
Hungary * | 1 | eu | Budapest
Slovenia * | 1 | eu | Ljubljana
Croatia * | 1 | eu | Zagreb
Serbia * | 1 | eu | Belgrade
Finland * | 2 | eu | Helsinki
Estonia * | 2 | eu | Tallinn
Latvia * | 2 | eu | Riga
Lithuania * | 2 | eu | Vilnius
Greece * | 2 | eu | Athens
Cyprus * | 2 | eu | Nicosia
Bulgaria * | 2 | eu | Sofia
Romania * | 2 | eu | Bucharest
Moldova * | 2 | eu | Chisinau
Ukraine * | 2 | eu | Kyiv=Kiev
Belarus * | 3 | - | Minsk
Russia | 3 | - | Moscow, St Petersburg Russia=Saint Petersburg Russia
Russia | 5 | - | Yekaterinburg
Russia | 7 | - | Novosibirsk
Russia | 10 | - | Vladivostok
Turkey=Turkiye * | 3 | - | Istanbul, Ankara
Morocco * | 0 | - | Casablanca, Marrakesh=Marrakech, Rabat
Algeria * | 1 | - | Algiers
Tunisia * | 1 | - | Tunis
Egypt * | 2 | egypt | Cairo
Senegal * | 0 | - | Dakar
Ghana * | 0 | - | Accra
Nigeria * | 1 | - | Lagos, Abuja
Kenya * | 3 | - | Nairobi
Uganda * | 3 | - | Kampala
Ethiopia * | 3 | - | Addis Ababa
Zimbabwe * | 2 | - | Harare
South Africa * | 2 | - | Johannesburg, Cape Town, Durban
Israel * | 2 | israel | Tel Aviv, Jerusalem
Lebanon * | 2 | lebanon | Beirut
Jordan * | 3 | - | Amman
Syria * | 3 | - | Damascus
Iraq * | 3 | - | Baghdad
Kuwait * | 3 | - | Kuwait City
Saudi Arabia * | 3 | - | Riyadh, Jeddah
Qatar * | 3 | - | Doha
Iran * | 3.5 | - | Tehran
United Arab Emirates=UAE=U A E * | 4 | - | Dubai, Abu Dhabi
Azerbaijan * | 4 | - | Baku
Armenia * | 4 | - | Yerevan
Georgia | 4 | - | Tbilisi
Afghanistan * | 4.5 | - | Kabul
Pakistan * | 5 | - | Karachi, Lahore, Islamabad
Uzbekistan * | 5 | - | Tashkent
Kazakhstan * | 5 | - | Almaty, Astana
India * | 5.5 | - | Delhi=New Delhi, Mumbai=Bombay, Bangalore=Bengaluru, Chennai, Kolkata=Calcutta, Hyderabad, Pune
Sri Lanka * | 5.5 | - | Colombo
Nepal * | 5.75 | - | Kathmandu
Bangladesh * | 6 | - | Dhaka
Myanmar=Burma * | 6.5 | - | Yangon
Thailand * | 7 | - | Bangkok, Phuket
Vietnam * | 7 | - | Ho Chi Minh City=Saigon, Hanoi
Cambodia * | 7 | - | Phnom Penh
Indonesia | 7 | - | Jakarta
Indonesia | 8 | - | Bali=Denpasar
China * | 8 | - | Beijing, Shanghai, Shenzhen, Guangzhou
Hong Kong * | 8 | - | Hong Kong
Taiwan * | 8 | - | Taipei
Singapore * | 8 | - | Singapore
Malaysia * | 8 | - | Kuala Lumpur
Philippines * | 8 | - | Manila
Japan * | 9 | - | Tokyo, Osaka, Kyoto
South Korea=Korea * | 9 | - | Seoul, Busan
Australia | 8 | - | Perth
Australia | 9.5 | - | Darwin
Australia | 9.5 | au | Adelaide
Australia | 10 | - | Brisbane
Australia | 10 | au | Sydney, Melbourne, Canberra, Hobart
New Zealand | 12 | nz | Auckland, Wellington, Christchurch
Fiji * | 12 | - | Suva
"""
# Names that two places share, where people often mean either.
TWINS = {"portland": "Portland Oregon or Portland Maine", "san jose": "San Jose California or San Jose Costa Rica", "birmingham": "Birmingham England or Birmingham Alabama",
         "washington": "Washington DC, or Seattle for the state", "georgia": "Tbilisi for the country, or Atlanta for the state",
         "kingston": "Kingston Jamaica, or Toronto for the one in Ontario", "panama city": "Panama City Panama, or Chicago for the time of the one in Florida",
         "st petersburg": "St Petersburg Russia, or Tampa for the one in Florida", "saint petersburg": "St Petersburg Russia, or Tampa for the one in Florida"}


def fold(name):
    """A name as it is compared: small letters, no accents, no dots, no commas, no "the" in front. "São Paulo" and "sao paulo" are one, and so are "the UK" and "UK"."""
    name = "".join(c for c in unicodedata.normalize("NFKD", str(name).casefold()) if not unicodedata.combining(c) and c not in "'’")
    return " ".join("".join(c if c.isalnum() else " " for c in name).split()).removeprefix("the ")


def read():
    cities, names, wide = {}, {}, {}            # city: (minutes, rule). a name, folded: its city. a country with several times: some of its cities
    for line in TABLE.strip().splitlines():
        country, hours, rule, towns = (x.strip() for x in line.split("|"))
        lands = [fold(x) for x in country.rstrip(" *").split("=")]
        for n, town in enumerate(towns.split(", ")):
            called = town.split("=")
            cities[called[0]] = round(float(hours) * 60), rule
            for x in map(fold, called):
                names.update({x: called[0], **{f"{x} {land}": called[0] for land in lands}})
            if country.endswith("*") and not n:
                names.update({land: called[0] for land in lands if land not in names})
            elif not n:
                for land in lands:
                    wide.setdefault(land, []).append(called[0])
    return cities, names, wide


CITIES, NAMES, WIDE = read()
LONGEST = max(len(x.split()) for x in NAMES) + 1         # and "the" in front
# Behind a city these say where it is, and are no second place: "Perth Scotland" is not Perth and Scotland. Singapore is both, so it is not here.
LANDS = {fold(x) for line in TABLE.strip().splitlines() for land, *_, towns in [line.split(" | ")] if land.endswith("*") for x in land.rstrip(" *").split("=")} - {fold(x) for x in CITIES}
LANDS |= {"california", "hawaii", "scotland", "wales", "newfoundland"}


@functools.lru_cache(400)
def turns(year, rule, base):
    """When summer time starts and ends in that year, in UTC."""
    out = []
    for month, weekday, first, hour, whose in RULES[rule]:
        if first:
            day = dt.date(year, month, first)
            day += dt.timedelta((weekday - day.weekday()) % 7)
        else:
            day = dt.date(year, month + 1, 1) - dt.timedelta(1)         # no rule has December
            day -= dt.timedelta((day.weekday() - weekday) % 7)
        out.append(dt.datetime.combine(day, dt.time()) + dt.timedelta(hours=hour, minutes=-base if whose == "s" else 0))
    return out


def ahead(city, utc):
    """How many minutes that city is ahead of UTC at this moment. utc: a datetime without a zone."""
    base, rule = CITIES[city]
    if rule == "-":
        return base
    start, end = turns(utc.year, rule, base)
    summer = start <= utc < end if start < end else not end <= utc < start              # south of the equator it goes over New Year
    return base + 60 * summer
