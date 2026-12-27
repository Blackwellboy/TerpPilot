import Foundation
#if canImport(FoundationNetworking)
import FoundationNetworking
#endif

struct WeatherPlace: Codable, Equatable, Sendable {
    /// `full`: with the state or the country. `rare`: that has to be said, because there is more than one of that name or hardly anybody knows it.
    var name: String, full: String, lat: Double, lon: Double, rare: Bool
}

/// Open-Meteo.com: which town is meant, and its forecast. https://open-meteo.com/en/docs
struct WeatherService {
    let fetch: WeatherKnack.Fetch
    static let silent = Trouble("the weather service does not answer"), odd = Trouble("the weather service sent something I cannot read")

    // MARK: asking

    private final class Box: @unchecked Sendable {
        private let lock = NSLock(); private var got: Result<Data, Error>?
        func put(_ r: Result<Data, Error>) { lock.lock(); got = r; lock.unlock() }
        func take() -> Result<Data, Error>? { lock.lock(); defer { lock.unlock() }; return got }
    }
    /// One request with nothing in it but the address: no cookies, no memory of it, and not which languages this Mac speaks.
    static let web: WeatherKnack.Fetch = { url, m in
        guard url.scheme == "https" else { throw WeatherService.silent }
        let how = URLSessionConfiguration.ephemeral
        how.timeoutIntervalForRequest = 4; how.timeoutIntervalForResource = 5; how.urlCache = nil; how.httpShouldSetCookies = false
        var r = URLRequest(url: url)
        r.setValue("TerpPilot", forHTTPHeaderField: "User-Agent"); r.setValue("en", forHTTPHeaderField: "Accept-Language")
        let session = URLSession(configuration: how), box = Box()
        defer { session.invalidateAndCancel() }
        session.dataTask(with: r) { data, answer, error in
            if let data, error == nil, (answer as? HTTPURLResponse)?.statusCode == 200, data.count < 2_000_000 { box.put(.success(data)) } else { box.put(.failure(WeatherService.silent)) }
        }.resume()
        let end = Date().addingTimeInterval(5)
        while Date() < end {
            try m.check()                     // their "stop" does not wait for the internet
            if let got = box.take() { return try got.get() }
            Thread.sleep(forTimeInterval: 0.02)
        }
        throw WeatherService.silent
    }

    private func get<T: Decodable>(_ base: String, _ what: [(String, String)], _ m: Moment) throws -> T {
        try m.check()
        guard var c = URLComponents(string: base) else { throw Self.silent }
        c.queryItems = what.map { URLQueryItem(name: $0.0, value: $0.1) }
        guard let url = c.url else { throw Self.silent }
        let d = try fetch(url, m)
        guard let got = try? JSONDecoder().decode(T.self, from: d) else { throw Self.odd }
        return got
    }

    // MARK: towns

    struct Towns: Decodable { var results: [Town]? }
    struct Town: Decodable {
        var name: String, latitude: Double, longitude: Double, feature_code: String?, country_code: String?, country: String?, admin1: String?, admin2: String?, population: Double?
        var many: Double { population ?? 0 }
        var isTown: Bool { feature_code?.hasPrefix("PPL") == true }
    }
    private static let short = ["la": "Los Angeles", "l a": "Los Angeles", "sf": "San Francisco", "dc": "Washington", "d c": "Washington", "washington dc": "Washington", "washington d c": "Washington", "philly": "Philadelphia", "vegas": "Las Vegas", "nyc": "New York", "new york city": "New York"]
    private static let lands = ["uk": "united kingdom", "england": "england", "usa": "united states", "us": "united states", "america": "united states", "dc": "district of columbia"]

    static func fold(_ t: String) -> String {
        Words.clean(t.replacingOccurrences(of: "ø", with: "o").replacingOccurrences(of: "Ø", with: "O").replacingOccurrences(of: "ł", with: "l").replacingOccurrences(of: "Ł", with: "L").replacingOccurrences(of: "ß", with: "ss")).joined(separator: " ")
    }
    /// It also sends what only begins like that: Bathinda for "Bath". "Frankfurt am Main", and a big town with another name for it, like Munich for "München", are what is meant.
    static func named(_ t: Town, _ said: String) -> Bool {
        let name = fold(t.name), said = fold(said)
        return name == said || Int(said) != nil || name.hasPrefix(said + " ") && t.many > 20_000 || !name.hasPrefix(said) && t.many > 100_000
    }
    private static func lies(_ t: Town, _ land: String) -> Bool {
        [t.admin1, t.admin2, t.country, t.country_code].contains { $0.map(fold) == (lands[land] ?? land) }
    }

    /// The service knows names only, so what stands behind one is compared here: "London, Ontario", "Portland Maine".
    func find(_ said: String, _ m: Moment) throws -> WeatherPlace {
        let said = said.flat, name = Self.short[Self.fold(said)] ?? said
        if let wide = WeatherKnack.state(name) { throw wide }
        let front = String(name.prefix { $0 != "," }).flat, behind = Self.fold(String(name.dropFirst(front.count))), words = front.split(separator: " ").map(String.init)
        guard !front.isEmpty else { throw Trouble("I need the name of a town") }
        var tries = [(front, behind)]
        if behind.isEmpty, words.count > 1 {
            for n in (max(words.count - 2, 1)..<words.count).reversed() { tries.append((words[..<n].joined(separator: " "), Self.fold(words[n...].joined(separator: " ")))) }
        }
        for (first, land) in tries {
            let got: Towns = try get("https://geocoding-api.open-meteo.com/v1/search", [("name", first), ("count", "30"), ("language", "en"), ("format", "json")], m)
            let all = got.results ?? [], same = Self.fold(first)
            let hits = all.filter { $0.isTown && (land.isEmpty || Self.lies($0, land)) && Self.named($0, first) }
            if land.isEmpty, let top = all.first, top.feature_code?.hasPrefix("PCL") == true, Self.fold(top.name) == same,
               !hits.contains(where: { $0.feature_code == "PPLC" && $0.country_code == top.country_code && Self.fold($0.name) == same }) {               // Singapore is both
                throw Trouble("\(top.name) is a whole country, so say which town")
            }
            guard let nearest = hits.first, let most = hits.max(by: { $0.many < $1.many }) else { continue }
            let t = most.many > 5 * nearest.many ? most : nearest
            if land.isEmpty, all.contains(where: { $0.feature_code == "ISL" && Self.fold($0.name) == same && $0.many > t.many }) { throw Trouble("\(first) is a whole island, so say which town") }          // there is a town called Bali, but in India
            let wide = ["US", "CA", "AU", "GB"].contains(t.country_code ?? "") ? t.admin1 : t.country
            let twin = hits.contains { ($0.latitude, $0.longitude) != (t.latitude, t.longitude) && Self.fold($0.name) == Self.fold(t.name) && $0.many > t.many / 3 }
            return WeatherPlace(name: t.name, full: wide.map { $0 == t.name ? t.name : t.name + ", " + $0 } ?? t.name, lat: (t.latitude * 100).rounded() / 100, lon: (t.longitude * 100).rounded() / 100, rare: !land.isEmpty || t.many < 300_000 || twin)
        }
        throw Trouble("I do not know a town called \(name)")
    }

    // MARK: the forecast

    func sky(_ p: WeatherPlace, _ units: WeatherUnits, _ m: Moment) throws -> WeatherSky {
        let got: WeatherSky.Answer = try get("https://api.open-meteo.com/v1/forecast", [
            ("latitude", String(p.lat)), ("longitude", String(p.lon)), ("timezone", "auto"), ("forecast_days", String(WeatherSky.ahead)),
            ("current", "temperature_2m,apparent_temperature,weather_code,wind_speed_10m"),
            ("hourly", "temperature_2m,apparent_temperature,precipitation_probability,weather_code,wind_speed_10m"), ("daily", "sunrise,sunset")], m)
        guard let sky = WeatherSky(got, p, units) else { throw Self.odd }
        return sky
    }
}
