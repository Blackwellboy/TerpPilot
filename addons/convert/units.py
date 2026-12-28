"""What a unit is, exactly. Every factor is a fraction made from the legal definition, so nothing is lost before the answer is rounded once.

    UNITS    key -> Unit
    WORDS    what people say or write -> what it can mean: a list with one dict for each kind of quantity, and in that {system: key}.
             "" is a unit that is the same everywhere. "gallon" is {"us": ..., "uk": ...}, and "ounce" is a weight first and a volume second.
"""
from fractions import Fraction as F
from itertools import product
from typing import NamedTuple


class Unit(NamedTuple):
    dim: str
    factor: F                   # how many of the base unit it is
    one: str
    many: str
    zero: F = F(0)              # where its zero lies, for temperatures
    flip: bool = False          # litres per 100 km: more of it is less of the other

    def base(self, n):
        return self.factor / n if self.flip else (n + self.zero) * self.factor

    def of(self, base):
        return self.factor / base if self.flip else base / self.factor - self.zero


UNITS, WORDS = {}, {}
US, UK, METRIC = ("us", "american"), ("uk", "british", "imperial"), ("metric",)


def unit(key, dim, factor, one, many="", said="", **more):
    """One unit, and the words for it alone."""
    UNITS[key] = Unit(dim, F(factor), one, many or one + "s", **more)
    say({"": key}, said)


def say(means, said):
    for w in said.split(","):
        if w.strip():
            WORDS.setdefault(w.strip(), []).append(means)


def kinds(said, **systems):
    """A word with several meanings: us="usgal", uk="ukgal". Each is also there with its country in front."""
    say(systems, said)
    for system, key in systems.items():
        for country in dict(us=US, uk=UK, metric=METRIC)[system]:
            say({system: key}, ",".join(f"{country} {w.strip()}" for w in said.split(",")))


def metre(stem="", short=""):
    """Both spellings, one and many."""
    return ",".join([f"{stem}met{e}{s}" for e in ("er", "re") for s in ("", "s")] + ([short] if short else []))


# ---- length, in metres: an inch is 2.54 cm (1959), a nautical mile 1852 m
INCH = F("0.0254")
FOOT, YARD, MILE = 12 * INCH, 36 * INCH, 63360 * INCH
LONG = [("m", 1, "meter", metre("", "m")), ("km", 1000, "kilometer", metre("kilo", "km,kms")), ("cm", F(1, 100), "centimeter", metre("centi", "cm,cms")), ("mm", F(1, 1000), "millimeter", metre("milli", "mm,mms")),
        ("in", INCH, "inch", "inch,inches,in"), ("ft", FOOT, "foot", "foot,feet,ft"), ("yd", YARD, "yard", "yard,yards,yd,yds"), ("mi", MILE, "mile", "mile,miles,mi")]
MANY = dict(inch="inches", foot="feet")
for key, factor, one, said in LONG:
    unit(key, "length", factor, one, MANY.get(one, ""), said)
    for word, power, dim in (("square", 2, "area"), ("cubic", 3, "volume")):
        unit(f"{key}{power}", dim, F(factor) ** power * (1000 if power == 3 else 1), f"{word} {one}", f"{word} {MANY.get(one, one + 's')}", ",".join(f"{a} {w}" for a in (word, word[:2] if power == 2 else "cu") for w in said.split(",")))
unit("um", "length", F(1, 10**6), "micrometer", said=metre("micro") + ",micron,microns,um")
unit("nm", "length", F(1, 10**9), "nanometer", said=metre("nano", "nm"))
unit("nmi", "length", 1852, "nautical mile", said="nautical mile,nautical miles,nmi")
unit("ly", "length", 9460730472580800, "light year", said="light year,light years,lightyear,lightyears")
say({"": "km"}, "k")                            # "a 5k". What k means next to a temperature comes further down

# ---- weight, in kilograms: a pound is 0.45359237 kg (1959)
POUND = F("0.45359237")
unit("kg", "weight", 1, "kilogram", said="kilogram,kilograms,kilogramme,kilogrammes,kilo,kilos,kg,kgs")
unit("g", "weight", F(1, 1000), "gram", said="gram,grams,gramme,grammes,g")
unit("mg", "weight", F(1, 10**6), "milligram", said="milligram,milligrams,mg")
unit("lb", "weight", POUND, "pound", said="pound,pounds,lb,lbs")
unit("oz", "weight", POUND / 16, "ounce", said="ounce,ounces,oz")
unit("ozt", "weight", F("0.0311034768"), "troy ounce", said="troy ounce,troy ounces,troy oz")
unit("ct", "weight", F("0.0002"), "carat", said="carat,carats")
unit("st", "weight", 14 * POUND, "stone", "stone", said="stone,stones")
unit("uston", "weight", 2000 * POUND, "US ton", said="short ton,short tons")
unit("ukton", "weight", 2240 * POUND, "UK ton", said="long ton,long tons")
unit("t", "weight", 1000, "metric ton", said="tonne,tonnes")
kinds("ton,tons", us="uston", uk="ukton", metric="t")

# ---- volume, in litres: a US gallon is 231 cubic inches, an imperial one 4.54609 litres
unit("l", "volume", 1, "liter", said="liter,liters,litre,litres,l,ltr")
for key, factor, stem in (("ml", 1000, "milli"), ("cl", 100, "centi"), ("dl", 10, "deci")):
    unit(key, "volume", F(1, factor), stem + "liter", said=",".join([stem + w for w in ("liter", "liters", "litre", "litres")] + [key] + (["mls", "cc", "ccs"] if key == "ml" else [])))
USGAL, UKGAL = 231 * INCH**3 * 1000, F("4.54609")
for name, one, us, uk, said in (("gal", "gallon", 1, 1, "gallon,gallons,gal,gals"), ("qt", "quart", 4, 4, "quart,quarts,qt,qts"), ("pt", "pint", 8, 8, "pint,pints,pt,pts"),
                                ("fl", "fluid ounce", 128, 160, "fluid ounce,fluid ounces,fl oz,fluid oz,liquid ounce,liquid ounces")):
    unit("us" + name, "volume", USGAL / us, "US " + one)
    unit("uk" + name, "volume", UKGAL / uk, "imperial " + one)
    kinds(said, us="us" + name, uk="uk" + name)
kinds("ounce,ounces,oz", us="usfl", uk="ukfl")  # only when the other side is a volume: the weight is found first
unit("uscup", "volume", USGAL / 16, "US cup")
unit("ukcup", "volume", UKGAL / 16, "imperial cup")
unit("mcup", "volume", F(1, 4), "metric cup")
kinds("cup,cups", us="uscup", uk="ukcup", metric="mcup")
for key, one, us, ml, said in (("tbsp", "tablespoon", 256, 15, "tablespoon,tablespoons,tbsp,tbsps,tbs"), ("tsp", "teaspoon", 768, 5, "teaspoon,teaspoons,tsp,tsps")):
    unit("us" + key, "volume", USGAL / us, "US " + one)
    unit("m" + key, "volume", F(ml, 1000), "metric " + one)
    kinds(said, us="us" + key, metric="m" + key)
    say({"uk": "m" + key}, ",".join(f"{country} {w}" for w in said.split(",") for country in UK))        # see called()
unit("bbl", "volume", 42 * USGAL, "oil barrel", said="oil barrel,oil barrels,barrel of oil,barrels of oil")

# ---- area beside the squares above, in square metres: an acre is 43,560 square feet
unit("ha", "area", 10000, "hectare", said="hectare,hectares,ha")
unit("acre", "area", 43560 * FOOT**2, "acre", said="acre,acres")

# ---- temperature, in kelvin
unit("C", "temperature", 1, "degree Celsius", "degrees Celsius", "celsius,centigrade,degrees celsius,degree celsius,degrees centigrade,degree centigrade,c,degrees c,degree c", zero=F("273.15"))
unit("F", "temperature", F(5, 9), "degree Fahrenheit", "degrees Fahrenheit", "fahrenheit,degrees fahrenheit,degree fahrenheit,f,degrees f,degree f", zero=F("459.67"))
unit("K", "temperature", 1, "kelvin", "kelvin", "kelvin,kelvins,degrees kelvin,k")
WORDS["degrees"] = WORDS["degree"] = [{"": "F"}, {"": "C"}]          # the one that the other side is not

# ---- speed, in metres per second
HOUR = ("per hour", "an hour", "a hour", "per hr", "per h")
unit("kmh", "speed", F(1000, 3600), "kilometer per hour", "kilometers per hour", ",".join(f"{w} {h}" for w in metre("kilo", "km").split(",") for h in HOUR) + ",kmh,kph,k p h")
unit("mph", "speed", MILE / 3600, "mile per hour", "miles per hour", ",".join(f"{w} {h}" for w in ("mile", "miles", "mi") for h in HOUR) + ",mph,m p h")
SECOND = ("per second", "a second", "per sec", "per s")
unit("mps", "speed", 1, "meter per second", "meters per second", ",".join(f"{w} {s}" for w in metre("", "m").split(",") for s in SECOND) + ",mps")
unit("fps", "speed", FOOT, "foot per second", "feet per second", ",".join(f"{w} {s}" for w in ("foot", "feet", "ft") for s in SECOND))
unit("kn", "speed", F(1852, 3600), "knot", said="knot,knots,kn,kt,kts")
say({"": "mph"}, "mile,miles")                  # "100 km/h in miles": the hour is left out, and the answer has it
say({"": "kmh"}, metre("kilo", "km,kms"))

# ---- fuel use, in kilometres per litre. Litres per 100 km go the other way round
unit("usmpg", "fuel use", MILE / 1000 / USGAL, "mile per US gallon", "miles per US gallon")
unit("ukmpg", "fuel use", MILE / 1000 / UKGAL, "mile per imperial gallon", "miles per imperial gallon")
kinds("mpg,m p g,miles per gallon,miles to the gallon,miles a gallon,mile per gallon", us="usmpg", uk="ukmpg")
for system, key, countries in (("us", "usmpg", US), ("uk", "ukmpg", UK)):
    say({system: key}, ",".join(x for c in countries for x in (f"mpg {c}", f"miles per {c} gallon", f"miles to the {c} gallon")))
unit("kml", "fuel use", 1, "kilometer per liter", "kilometers per liter", ",".join(f"{w} {p} {l}" for w in metre("kilo", "km").split(",") for p in ("per", "a", "to the") for l in ("liter", "litre", "l")) + ",kmpl")
unit("l100", "fuel use", 100, "liter per 100 kilometers", "liters per 100 kilometers",
     ",".join(f"{w} per {n} {k}" for w in ("liter", "liters", "litre", "litres", "l") for n in ("100", "hundred", "a hundred", "one hundred") for k in metre("kilo", "km").split(",")), flip=True)

# ---- data, in bytes. MB is a million bytes; what Windows calls MB is a mebibyte, 1024 times 1024
unit("B", "data", 1, "byte", said="byte,bytes")
unit("bit", "data", F(1, 8), "bit", said="bit,bits")
unit("Bs", "data rate", 1, "byte per second", "bytes per second", "byte per second,bytes per second,bytes a second")
unit("bits", "data rate", F(1, 8), "bit per second", "bits per second", "bit per second,bits per second,bits a second,bps")
for n, (big, small, two) in enumerate((("kilo", "k", "kibi"), ("mega", "m", "mebi"), ("giga", "g", "gibi"), ("tera", "t", "tebi"), ("peta", "p", "pebi")), 1):
    unit(small + "b", "data", 1000**n, big + "byte")
    unit(small + "ib", "data", 1024**n, two + "byte", said=f"{two}byte,{two}bytes,{small}ib")
    say(dict(decimal=small + "b", binary=small + "ib"), f"{big}byte,{big}bytes,{small}b,{small}bs" + (",gig,gigs" if small == "g" else ",meg,megs" if small == "m" else ""))
    unit(small + "bit", "data", F(1000**n, 8), big + "bit", said=f"{big}bit,{big}bits,{small}bit")
    unit(small + "bs", "data rate", 1000**n, big + "byte per second", big + "bytes per second", f"{big}byte per second,{big}bytes per second,{big}bytes a second")
    unit(small + "bits", "data rate", F(1000**n, 8), big + "bit per second", big + "bits per second", f"{big}bit per second,{big}bits per second,{big}bits a second")

# ---- pressure, in pascals: psi from the pound, the inch and standard gravity, 9.80665
PSI = POUND * F("9.80665") / INCH**2
unit("Pa", "pressure", 1, "pascal", said="pascal,pascals,pa")
unit("hPa", "pressure", 100, "hectopascal", said="hectopascal,hectopascals,hpa")
unit("kPa", "pressure", 1000, "kilopascal", said="kilopascal,kilopascals,kpa")
unit("MPa", "pressure", 10**6, "megapascal", said="megapascal,megapascals,mpa")
unit("bar", "pressure", 100000, "bar", "bar", "bar,bars")
unit("mbar", "pressure", 100, "millibar", said="millibar,millibars,mbar")
unit("psi", "pressure", PSI, "pound per square inch", "pounds per square inch", "psi,p s i,pound per square inch,pounds per square inch")
unit("atm", "pressure", 101325, "atmosphere", said="atmosphere,atmospheres,atm")
unit("mmHg", "pressure", F("133.322387415"), "millimeter of mercury", "millimeters of mercury", "mmhg,mm hg," + ",".join(w + " of mercury" for w in metre("milli", "mm").split(",")))
unit("inHg", "pressure", F("133.322387415") * F("25.4"), "inch of mercury", "inches of mercury", "inhg,inch of mercury,inches of mercury")

# ---- energy, in joules: a calorie is 4.184 J, a BTU 1055.05585262 J
unit("J", "energy", 1, "joule", said="joule,joules,j")
unit("kJ", "energy", 1000, "kilojoule", said="kilojoule,kilojoules,kj")
unit("MJ", "energy", 10**6, "megajoule", said="megajoule,megajoules,mj")
unit("Wh", "energy", 3600, "watt hour", said="watt hour,watt hours,wh")
unit("kWh", "energy", 3600000, "kilowatt hour", said="kilowatt hour,kilowatt hours,kwh,kwhs")
unit("kcal", "energy", 4184, "kilocalorie", said="kilocalorie,kilocalories,kcal,kcals")
unit("food", "energy", 4184, "food calorie", said="food calorie,food calories")
unit("cal", "energy", F("4.184"), "small calorie", said="small calorie,small calories,gram calorie,gram calories")
say(dict(food="food", small="cal"), "calorie,calories,cal,cals")
unit("btu", "energy", F("1055.05585262"), "BTU", said="btu,btus")

# ---- power, in watts
unit("W", "power", 1, "watt", said="watt,watts,w")
unit("kW", "power", 1000, "kilowatt", said="kilowatt,kilowatts,kw")
unit("MW", "power", 10**6, "megawatt", said="megawatt,megawatts,mw")
unit("hp", "power", 550 * FOOT * POUND * F("9.80665"), "mechanical horsepower", "mechanical horsepower")
unit("ps", "power", 75 * F("9.80665"), "metric horsepower", "metric horsepower", "ps")
kinds("horsepower,hp", us="hp", metric="ps")

# ---- time, in seconds
unit("s", "time", 1, "second", said="second,seconds,sec,secs,s")
unit("ms", "time", F(1, 1000), "millisecond", said="millisecond,milliseconds,ms")
unit("min", "time", 60, "minute", said="minute,minutes,min,mins")
unit("h", "time", 3600, "hour", said="hour,hours,hr,hrs,h")
unit("day", "time", 86400, "day", said="day,days")
unit("week", "time", 7 * 86400, "week", said="week,weeks")
YEAR = 365 * 86400                              # the answer says so
unit("month", "time", F(YEAR, 12), "month", said="month,months")
unit("year", "time", YEAR, "year", said="year,years")
unit("decade", "time", 10 * YEAR, "decade", said="decade,decades")
unit("century", "time", 100 * YEAR, "century", "centuries", "century,centuries")

LONGEST = max(len(w.split()) for w in WORDS)
PARTS = dict(ft="in", st="lb", lb="oz", h="min", min="s", day="h", week="day", year="month", yd="ft")       # what a rest is counted in: 5 feet 11 inches
ALONE = {"ft", "st", "h", "min", "day"}         # nobody gives a height in 5.91 feet, so these always say both
CALENDAR = {"month", "year", "decade", "century"}


def at(tokens, i=0):
    """The longest unit that begins there: (how many words, what it can mean), or nothing."""
    for n in range(min(LONGEST, len(tokens) - i), 0, -1):
        if means := WORDS.get(" ".join(tokens[i:i + n])):
            return n, means
    return None


def fits(sides):
    """What each word means here: the first meanings that are all the same kind of quantity, as rows of keys, one row for each system.
    sides: what each unit can mean, the wanted one last. Nothing when they cannot be the same kind."""
    dim = lambda means: UNITS[next(iter(means.values()))].dim
    same = [c for c in product(*sides) if len({dim(m) for m in c}) == 1]
    if not same:
        return []
    chosen = next((c for c in same if c[-1] not in c[:-1]), same[0])        # "72 degrees in Fahrenheit" are Celsius
    if any(len(m) > 1 for m in chosen):
        systems = [s for s in SYSTEMS if all(called(m, s) for m in chosen)]
        if "metric" in systems and any("" not in m and "uk" not in m for m in chosen):
            systems = [s for s in systems if s != "uk"]         # the metric spoon belongs to the metric cup, if both are there
        alone = {m[""] for m in chosen if "" in m}
        if systems[:1] == ["decimal"] and alone - {"B"} or systems[:1] == ["food"] and alone != {"kcal"}:
            systems = systems[:1]               # bits and MiB leave no doubt, and calories are those on the packet
    else:
        systems = []
    return list(dict.fromkeys(tuple(called(m, s) or next(iter(m.values())) for m in chosen) for s in systems or [""]))


SYSTEMS = "us", "uk", "metric", "decimal", "binary", "food", "small"


def called(means, system):
    """What the word means in that system, or nothing. British cooks have no spoon of their own: theirs is the metric one."""
    return means.get(system) or means.get("") or (means.get("metric") if system == "uk" else None)
