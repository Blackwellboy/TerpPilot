import Foundation

/// Where a name has one time and everybody means the same place. Not here: countries with several times, and names such as Birmingham, Cambridge, San Jose or Georgia.
enum QuickPlaces {
    private static let table = """
    Europe/London: London, England, Scotland, Wales, Edinburgh, Glasgow, Manchester, Liverpool, the UK, the United Kingdom, Great Britain, Britain
    Europe/Dublin: Dublin, Ireland
    Europe/Lisbon: Lisbon, Portugal, Porto
    Europe/Madrid: Madrid, Barcelona, Spain, Seville
    Europe/Paris: Paris, France, Lyon, Marseille
    Europe/Berlin: Berlin, Germany, Munich, Hamburg, Frankfurt, Cologne, Stuttgart
    Europe/Amsterdam: Amsterdam, the Netherlands, Holland, Rotterdam
    Europe/Brussels: Brussels, Belgium
    Europe/Luxembourg: Luxembourg
    Europe/Zurich: Zurich, Switzerland, Geneva, Basel, Bern
    Europe/Vienna: Vienna, Austria
    Europe/Rome: Rome, Italy, Milan, Florence, Venice
    Europe/Copenhagen: Copenhagen, Denmark
    Europe/Oslo: Oslo, Norway
    Europe/Stockholm: Stockholm, Sweden
    Europe/Helsinki: Helsinki, Finland
    Europe/Warsaw: Warsaw, Poland, Krakow
    Europe/Prague: Prague, the Czech Republic, Czechia
    Europe/Budapest: Budapest, Hungary
    Europe/Athens: Athens, Greece
    Europe/Bucharest: Bucharest, Romania
    Europe/Sofia: Sofia, Bulgaria
    Europe/Belgrade: Belgrade, Serbia
    Europe/Zagreb: Zagreb, Croatia
    Europe/Kiev: Kyiv, Kiev, Ukraine
    Europe/Moscow: Moscow
    Europe/Istanbul: Istanbul, Turkey, Ankara
    Atlantic/Reykjavik: Reykjavik, Iceland
    America/New_York: New York, New York City, NYC, Manhattan, Brooklyn, Boston, Massachusetts, Washington DC, Philadelphia, Atlanta, Miami, Orlando, Pittsburgh, New Jersey
    America/Detroit: Detroit
    America/Toronto: Toronto, Ottawa, Montreal
    America/Chicago: Chicago, Houston, Dallas, Austin, San Antonio, New Orleans, Minneapolis, Milwaukee, Nashville
    America/Denver: Denver, Colorado, Salt Lake City, Utah
    America/Phoenix: Phoenix
    America/Los_Angeles: Los Angeles, LA, San Francisco, San Diego, Seattle, Las Vegas, California, Silicon Valley
    America/Vancouver: Vancouver
    America/Edmonton: Calgary, Edmonton
    America/Halifax: Halifax
    America/Anchorage: Anchorage
    Pacific/Honolulu: Honolulu, Hawaii
    America/Mexico_City: Mexico City
    America/Havana: Havana, Cuba
    America/Jamaica: Jamaica
    America/Bogota: Bogota, Colombia
    America/Lima: Lima, Peru
    America/Caracas: Caracas, Venezuela
    America/Sao_Paulo: Sao Paulo, Rio de Janeiro, Rio
    America/Argentina/Buenos_Aires: Buenos Aires, Argentina
    Africa/Cairo: Cairo, Egypt
    Africa/Lagos: Lagos, Nigeria
    Africa/Nairobi: Nairobi, Kenya
    Africa/Johannesburg: Johannesburg, Cape Town, South Africa
    Asia/Jerusalem: Jerusalem, Tel Aviv, Israel
    Asia/Beirut: Beirut, Lebanon
    Asia/Riyadh: Riyadh, Saudi Arabia
    Asia/Qatar: Doha, Qatar
    Asia/Dubai: Dubai, Abu Dhabi, the United Arab Emirates, the UAE
    Asia/Tehran: Tehran, Iran
    Asia/Karachi: Karachi, Pakistan, Lahore, Islamabad
    Asia/Kolkata: India, Mumbai, Delhi, New Delhi, Bangalore, Bengaluru, Chennai, Kolkata, Calcutta
    Asia/Kathmandu: Kathmandu, Nepal
    Asia/Colombo: Colombo, Sri Lanka
    Asia/Dhaka: Dhaka, Bangladesh
    Asia/Bangkok: Bangkok, Thailand
    Asia/Ho_Chi_Minh: Hanoi, Vietnam, Ho Chi Minh City, Saigon
    Asia/Jakarta: Jakarta
    Asia/Makassar: Bali
    Asia/Singapore: Singapore
    Asia/Kuala_Lumpur: Kuala Lumpur, Malaysia
    Asia/Manila: Manila, the Philippines
    Asia/Hong_Kong: Hong Kong
    Asia/Shanghai: Shanghai, Beijing, China, Shenzhen
    Asia/Taipei: Taipei, Taiwan
    Asia/Seoul: Seoul, South Korea
    Asia/Tokyo: Tokyo, Japan, Osaka, Kyoto
    Australia/Perth: Perth
    Australia/Adelaide: Adelaide
    Australia/Brisbane: Brisbane
    Australia/Sydney: Sydney
    Australia/Melbourne: Melbourne
    Pacific/Auckland: Auckland, Wellington, New Zealand
    UTC: UTC, GMT
    """
    private static let places: [String: (name: String, zone: String)] = {
        var out: [String: (name: String, zone: String)] = [:]
        for line in table.split(separator: "\n") {
            guard let cut = line.range(of: ": ") else { continue }
            for n in line[cut.upperBound...].components(separatedBy: ", ") { out[key(n)] = (n, String(line[..<cut.lowerBound])) }
        }
        return out
    }()
    private static func key(_ n: String) -> String {
        let k = Words.joined(n.replacingOccurrences(of: "ß", with: "ss"))
        return k.hasPrefix("the ") ? String(k.dropFirst(4)) : k
    }

    /// German exonyms mapped to (German display name, canonical English key or zone lookup).
    private static let germanNames: [String: (display: String, english: String)] = [
        "munchen": ("München", "Munich"), "koln": ("Köln", "Cologne"), "wien": ("Wien", "Vienna"),
        "zurich": ("Zürich", "Zurich"), "genf": ("Genf", "Geneva"), "mailand": ("Mailand", "Milan"),
        "florenz": ("Florenz", "Florence"), "venedig": ("Venedig", "Venice"), "rom": ("Rom", "Rome"),
        "lissabon": ("Lissabon", "Lisbon"), "athen": ("Athen", "Athens"), "prag": ("Prag", "Prague"),
        "warschau": ("Warschau", "Warsaw"), "krakau": ("Krakau", "Krakow"), "moskau": ("Moskau", "Moscow"),
        "kiew": ("Kiew", "Kyiv"), "tokio": ("Tokio", "Tokyo"), "peking": ("Peking", "Beijing"),
        "kairo": ("Kairo", "Cairo"), "singapur": ("Singapur", "Singapore"), "brussel": ("Brüssel", "Brussels"),
        "kopenhagen": ("Kopenhagen", "Copenhagen"), "deutschland": ("Deutschland", "Germany"),
        "osterreich": ("Österreich", "Austria"), "schweiz": ("Schweiz", "Switzerland"),
        "frankreich": ("Frankreich", "France"), "spanien": ("Spanien", "Spain"), "italien": ("Italien", "Italy"),
        "griechenland": ("Griechenland", "Greece"), "schweden": ("Schweden", "Sweden"),
        "norwegen": ("Norwegen", "Norway"), "danemark": ("Dänemark", "Denmark"), "finnland": ("Finnland", "Finland"),
        "polen": ("Polen", "Poland"), "tschechien": ("Tschechien", "Czechia"), "ungarn": ("Ungarn", "Hungary"),
        "turkei": ("Türkei", "Turkey"), "agypten": ("Ägypten", "Egypt"), "indien": ("Indien", "India"),
        "sudkorea": ("Südkorea", "South Korea"), "neuseeland": ("Neuseeland", "New Zealand"),
        "niederlande": ("Niederlande", "Netherlands"), "belgien": ("Belgien", "Belgium"), "irland": ("Irland", "Ireland"),
        "schottland": ("Schottland", "Scotland"), "grossbritannien": ("Großbritannien", "Britain"),
        "mexiko": ("Mexiko", "Mexico"), "brasilien": ("Brasilien", "Sao Paulo"),
        "argentinien": ("Argentinien", "Argentina"), "kolumbien": ("Kolumbien", "Colombia"),
        "kalifornien": ("Kalifornien", "California"), "london": ("London", "London"),
        "new york": ("New York", "New York"), "paris": ("Paris", "Paris"), "berlin": ("Berlin", "Berlin"),
    ]
    private static let englishToGerman: [String: String] = Dictionary(germanNames.values.map { (key($0.english), $0.display) }) { a, _ in a }

    static func find(_ name: String, tongue: Tongue = .en) -> (name: String, zone: TimeZone)? {
        let k = key(name)
        if let hit = places[k], let tz = TimeZone(identifier: hit.zone) {
            let shown = tongue == .de ? (englishToGerman[k] ?? hit.name) : hit.name
            return (shown, tz)
        }
        if let alias = germanNames[k], let hit = places[key(alias.english)], let tz = TimeZone(identifier: hit.zone) {
            return (tongue == .de ? alias.display : hit.name, tz)
        }
        return nil
    }
    static var zones: [String] { Array(Set(places.values.map(\.zone))) }
}
