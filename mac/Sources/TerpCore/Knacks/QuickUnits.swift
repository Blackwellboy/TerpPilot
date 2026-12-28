import Foundation

/// One measure in another. Only between things that are always the same: no money, no kilobytes (1000 or 1024?), no "ton" that is another one in every country.
enum QuickUnits {
    enum Kind { case mass, length, volume, speed, time, area, heat }
    struct Unit: Equatable {
        let one: String, many: String, kind: Kind, size: Decimal
        static func == (a: Unit, b: Unit) -> Bool { a.one == b.one }
    }

    private static func row(_ names: String, _ kind: Kind, _ size: String) -> [(String, Unit)] {
        let n = names.components(separatedBy: ","), u = Unit(one: n[0], many: n[1], kind: kind, size: Decimal(string: size, locale: Locale(identifier: "en_US_POSIX")) ?? 0)
        return n.map { ($0, u) }
    }
    private static func table(_ rows: [(String, Kind, String)]) -> [String: Unit] {
        Dictionary(rows.flatMap { row($0.0, $0.1, $0.2) }, uniquingKeysWith: { a, _ in a })
    }

    private static let common: [String: Unit] = table([
        ("milligram,milligrams,mg", .mass, "0.001"), ("gram,grams,g,gramme,grammes", .mass, "1"), ("kilo,kilos,kg,kgs", .mass, "1000"), ("kilogram,kilograms", .mass, "1000"),
        ("metric ton,metric tons,tonne,tonnes", .mass, "1000000"), ("ounce,ounces,oz", .mass, "28.349523125"), ("pound,pounds,lb,lbs", .mass, "453.59237"), ("stone,stone", .mass, "6350.29318"),
        ("millimeter,millimeters,mm,millimetre,millimetres", .length, "0.001"), ("centimeter,centimeters,cm,centimetre,centimetres", .length, "0.01"), ("meter,meters,metre,metres", .length, "1"),
        ("kilometer,kilometers,km,kms,kilometre,kilometres", .length, "1000"), ("inch,inches", .length, "0.0254"), ("foot,feet,ft", .length, "0.3048"), ("yard,yards", .length, "0.9144"),
        ("mile,miles,mi", .length, "1609.344"), ("nautical mile,nautical miles", .length, "1852"),
        ("milliliter,milliliters,ml,millilitre,millilitres", .volume, "1"), ("centiliter,centiliters,cl,centilitre,centilitres", .volume, "10"), ("deciliter,deciliters,dl,decilitre,decilitres", .volume, "100"),
        ("liter,liters,litre,litres", .volume, "1000"),
        ("kilometer per hour,kilometers per hour,kilometre per hour,kilometres per hour,km per hour,kmh,kph", .speed, "1"), ("mile per hour,miles per hour,mph", .speed, "1.609344"),
        ("knot,knots", .speed, "1.852"), ("meter per second,meters per second,metre per second,metres per second", .speed, "3.6"),
        ("second,seconds", .time, "1"), ("minute,minutes", .time, "60"), ("hour,hours", .time, "3600"), ("day,days", .time, "86400"), ("week,weeks", .time, "604800"),
        ("square meter,square meters,square metre,square metres", .area, "1"), ("square foot,square feet", .area, "0.09290304"), ("square yard,square yards", .area, "0.83612736"),
        ("acre,acres", .area, "4046.8564224"), ("hectare,hectares", .area, "10000"), ("square kilometer,square kilometers,square kilometre,square kilometres", .area, "1000000"),
        ("square mile,square miles", .area, "2589988.110336"),
        ("degree Celsius,degrees Celsius,celsius,centigrade,c,degree celsius,degrees celsius,degrees centigrade,degrees c", .heat, "0"),
        ("degree Fahrenheit,degrees Fahrenheit,fahrenheit,f,degree fahrenheit,degrees fahrenheit,degrees f", .heat, "1"), ("kelvin,kelvin", .heat, "2"),
    ])
    private static let american: [String: Unit] = table([
        ("gallon,gallons", .volume, "3785.411784"), ("quart,quarts", .volume, "946.352946"), ("pint,pints", .volume, "473.176473"), ("cup,cups", .volume, "236.5882365"),
        ("fluid ounce,fluid ounces", .volume, "29.5735295625"), ("tablespoon,tablespoons", .volume, "14.78676478125"), ("teaspoon,teaspoons", .volume, "4.92892159375"),
    ])
    private static let british: [String: Unit] = table([
        ("gallon,gallons", .volume, "4546.09"), ("quart,quarts", .volume, "1136.5225"), ("pint,pints", .volume, "568.26125"), ("fluid ounce,fluid ounces", .volume, "28.4130625"),
    ])
    /// A pint is not the same everywhere, and a cup hardly anywhere.
    private static func local(_ region: String) -> [String: Unit] { region == "US" ? american : ["GB", "IE"].contains(region) ? british : [:] }

    private static let many = Rule(#"how many (.+?) (?:(?:is|are)(?: there)?(?: in)?|in|make(?: up)?) (.+)"#)
    private static let turned = Rule(#"(.+) (?:in|to|into) (.+)"#)

    private static let deUnitNames: [String: (one: String, many: String)] = [
        "milligram": ("Milligramm", "Milligramm"), "gram": ("Gramm", "Gramm"), "kilo": ("Kilo", "Kilo"), "kilogram": ("Kilogramm", "Kilogramm"),
        "metric ton": ("Tonne", "Tonnen"), "ounce": ("Unze", "Unzen"), "pound": ("Pfund", "Pfund"), "millimeter": ("Millimeter", "Millimeter"),
        "centimeter": ("Zentimeter", "Zentimeter"), "meter": ("Meter", "Meter"), "kilometer": ("Kilometer", "Kilometer"),
        "inch": ("Zoll", "Zoll"), "foot": ("Fuß", "Fuß"), "yard": ("Yard", "Yards"), "mile": ("Meile", "Meilen"),
        "nautical mile": ("Seemeile", "Seemeilen"), "milliliter": ("Milliliter", "Milliliter"), "centiliter": ("Zentiliter", "Zentiliter"),
        "deciliter": ("Deziliter", "Deziliter"), "liter": ("Liter", "Liter"),
        "kilometer per hour": ("Kilometer pro Stunde", "Kilometer pro Stunde"), "mile per hour": ("Meile pro Stunde", "Meilen pro Stunde"),
        "knot": ("Knoten", "Knoten"), "meter per second": ("Meter pro Sekunde", "Meter pro Sekunde"),
        "second": ("Sekunde", "Sekunden"), "minute": ("Minute", "Minuten"), "hour": ("Stunde", "Stunden"), "day": ("Tag", "Tage"), "week": ("Woche", "Wochen"),
        "square meter": ("Quadratmeter", "Quadratmeter"), "square foot": ("Quadratfuß", "Quadratfuß"), "square yard": ("Quadratyard", "Quadratyards"),
        "acre": ("Acre", "Acres"), "hectare": ("Hektar", "Hektar"), "square kilometer": ("Quadratkilometer", "Quadratkilometer"), "square mile": ("Quadratmeile", "Quadratmeilen"),
        "degree Celsius": ("Grad Celsius", "Grad Celsius"), "degree Fahrenheit": ("Grad Fahrenheit", "Grad Fahrenheit"), "kelvin": ("Kelvin", "Kelvin"),
    ]
    private static func unitLabel(_ u: Unit, plural: Bool, german: Bool) -> String {
        if german, let de = deUnitNames[u.one] { return plural ? de.many : de.one }
        return plural ? u.many : u.one
    }

    /// `said` is without "what is".
    static func answer(_ said: String, region: String, tongue: Tongue = .en) -> String? {
        let here = local(region), de = tongue == .de
        func unit(_ n: String) -> Unit? { common[n] ?? here[n] }
        guard let m = many.full(said) ?? turned.full(said), let a = m[1], let b = m[2] else { return nil }
        let asks = said.hasPrefix("how many "), target = asks ? a : b, w = (asks ? b : a).split(separator: " ").map(String.init)
        guard let (n, name, inches) = amount(w) else { return nil }
        // "72 degrees in Celsius": it can only be the other one.
        let other: [String: String] = ["celsius": "fahrenheit", "fahrenheit": "celsius"]
        guard var to = unit(target), var from = unit(name) ?? (["degrees", "degree"].contains(name) ? other[target.replacingOccurrences(of: "degrees ", with: "")].flatMap(unit) : nil) else { return nil }
        if from.one == "ounce", to.kind == .volume { guard let f = here["fluid ounce"] else { return nil }; from = f }
        if to.one == "ounce", from.kind == .volume { guard let f = here["fluid ounce"] else { return nil }; to = f }
        guard from != to, from.kind == to.kind, inches == nil || from.one == "foot", n >= 0 || from.kind == .heat else { return nil }
        guard let given = QuickSums.said(n, german: de) else { return nil }
        var start = given.text + " " + unitLabel(from, plural: n != 1, german: de)
        if to.kind == .heat {
            guard let v = heat(n, from, to), let r = QuickSums.said(v, places: 1, german: de) else { return nil }
            let toName = unitLabel(to, plural: v != 1, german: de)
            if de { return "\(start) sind \(r.exact ? "" : "ungefähr ")\(r.text) \(toName).".capital }
            return "\(start) is \(r.exact ? "" : "about ")\(r.text) \(toName).".capital
        }
        var base = n * from.size
        if let inches {
            guard inches < 12, let i = QuickSums.said(inches, german: de) else { return nil }
            base += inches * Decimal(254) / 10000; start += " \(i.text) \(de ? "Zoll" : inches == 1 ? "inch" : "inches")"
        }
        let v = base / to.size
        guard let r = QuickSums.said(v, german: de) else { return nil }
        let toName = unitLabel(to, plural: r.text != "1", german: de)
        if de { return "\(start) sind \(r.exact ? "" : "ungefähr ")\(r.text) \(toName).".capital }
        return "\(start) is \(r.exact ? "" : "about ")\(r.text) \(toName)\(to.one == "foot" ? tall(v) : "").".capital
    }

    /// People are 5 feet 11, not 5.91 feet.
    private static func tall(_ feet: Decimal) -> String {
        guard feet > 1, feet < 20, feet != QuickSums.rounded(feet, 0) else { return "" }
        let i = NSDecimalNumber(decimal: QuickSums.rounded(feet * 12, 0)).intValue
        return i % 12 == 0 ? "" : ", or \(i / 12) \(i / 12 == 1 ? "foot" : "feet") \(i % 12)"
    }

    private static func amount(_ w: [String]) -> (Decimal, String, Decimal?)? {
        var i = 0, n = Decimal(1), minus = false
        if ["minus", "negative"].contains(w.first ?? "") { minus = true; i = 1 }
        guard i < w.count else { return nil }
        if let (v, end) = QuickSums.number(w, i) { n = v; i = end }
        else if w[i] == "half", i + 1 < w.count, ["a", "an"].contains(w[i + 1]) { n = Decimal(1) / 2; i += 2 }
        else if ["a", "an"].contains(w[i]) { i += 1 }
        else { return nil }          // "how many ounces in the box"
        let rest = Array(w[i...])
        if rest.count > 1, ["foot", "feet"].contains(rest[0]), let (inches, end) = QuickSums.number(rest, 1), end == rest.count || end == rest.count - 1 && ["inch", "inches"].contains(rest[end]) { return minus ? nil : (n, "feet", inches) }
        return rest.isEmpty ? nil : (minus ? -n : n, rest.joined(separator: " "), nil)
    }

    private static func heat(_ n: Decimal, _ from: Unit, _ to: Unit) -> Decimal? {
        let zero = Decimal(27315) / 100, c: Decimal
        switch from.size { case 0: c = n; case 1: c = (n - 32) * 5 / 9; default: c = n - zero }
        guard c >= -zero else { return nil }          // colder than it gets
        switch to.size { case 0: return c; case 1: return QuickSums.rounded(c * 9 / 5 + 32, 20); default: return c + zero }
    }
}
