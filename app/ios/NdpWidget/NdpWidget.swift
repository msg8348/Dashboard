// 옆집얼마 위젯 — 홈 화면(작은·중간·큰 칸) + 잠금화면(한 줄·직사각형·원)
// 보여줄 목록 (위젯 길게 눌러 '위젯 편집'):
//   관심단지 — 앱 관심단지 목록 위에서부터: 단지명 · 최근 매매가 · 직전 같은 평형 대비 · 거래일 (오늘 새 거래면 초록 점)
//   관심지역 — 그 시도의 가장 최근 공개일 매매를 높은 가격부터: 단지명 · 가격 · 직전 같은 평형 대비 · 평형
// 데이터: 관심단지 목록·관심지역 = 앱이 App Group 에 저장 (static/search.js → WidgetBridge)
//         단지 거래 = data.nextdoorprice.com/{시도}/apt/{번호}.json · 분양권은 페이지 안 pdata
//         지역 거래 = nextdoorprice.pages.dev/major/{시도}.json · 오늘 새 거래 = push.json
import WidgetKit
import SwiftUI
import AppIntents

private let GROUP = "group.com.nextdoorprice.app"
private let SITE = "https://nextdoorprice.pages.dev/"        // 봇 차단과 무관한 Pages 주소
private let DATA = "https://data.nextdoorprice.com/"
private let BLUE = Color(red: 0.184, green: 0.357, blue: 0.827)   // #2f5bd3 매매
private let UP = Color(red: 0.898, green: 0.282, blue: 0.302)     // #e5484d
private let DOWN = Color(red: 0.184, green: 0.357, blue: 0.827)
private let NEWDOT = Color(red: 0.059, green: 0.541, blue: 0.455)   // #0f8a74 오늘 새 거래 점 (초록)
private let GRAY = Color(red: 0.541, green: 0.580, blue: 0.639)   // #8a94a3

// MARK: - 위젯 편집 (보여줄 목록 · 지역)

enum ShowMode: String, AppEnum {
    case fav, region
    static let typeDisplayRepresentation: TypeDisplayRepresentation = "보여줄 목록"
    static let caseDisplayRepresentations: [ShowMode: DisplayRepresentation] = [.fav: "관심단지", .region: "관심지역"]
}

enum Sido: String, AppEnum {
    case app, seoul, gyeonggi, incheon, busan, daegu, gwangjuJeonnam, daejeon, ulsan, sejong, gangwon, chungbuk, chungnam, jeonbuk, gyeongbuk, gyeongnam, jeju
    static let typeDisplayRepresentation: TypeDisplayRepresentation = "지역"
    static let caseDisplayRepresentations: [Sido: DisplayRepresentation] = [
        .app: "앱에서 정한 관심지역", .seoul: "서울", .gyeonggi: "경기", .incheon: "인천", .busan: "부산", .daegu: "대구",
        .gwangjuJeonnam: "광주·전남", .daejeon: "대전", .ulsan: "울산", .sejong: "세종", .gangwon: "강원", .chungbuk: "충북",
        .chungnam: "충남", .jeonbuk: "전북", .gyeongbuk: "경북", .gyeongnam: "경남", .jeju: "제주"]
    var dir: String { self == .gwangjuJeonnam ? "gwangju-jeonnam" : rawValue }
    var name: String { String(localized: Sido.caseDisplayRepresentations[self]?.title ?? "") }
}

struct ConfigIntent: WidgetConfigurationIntent {
    static let title: LocalizedStringResource = "옆집얼마 위젯"
    static let description = IntentDescription("관심단지 또는 관심지역의 최근 실거래를 보여줘요.")
    @Parameter(title: "보여줄 목록", default: .fav) var mode: ShowMode
    @Parameter(title: "지역 (관심지역일 때)", default: .app) var sido: Sido
}

// MARK: - 업데이트 시각 · 새로고침

/// 자동 업데이트: 화~토 오전 7:10 · 8:00 · 9:00 (한국 시각). 그 사이엔 위젯의 '새로고침' 버튼 또는 앱을 열 때
func nextUpdate(after now: Date) -> Date {
    var cal = Calendar(identifier: .gregorian); cal.timeZone = TimeZone(identifier: "Asia/Seoul")!
    let today = cal.startOfDay(for: now)
    for d in 0..<8 {
        guard let day = cal.date(byAdding: .day, value: d, to: today) else { continue }
        let wd = cal.component(.weekday, from: day)          // 1=일 … 7=토
        guard (3...7).contains(wd) else { continue }         // 화~토
        for (h, m) in [(7, 10), (8, 0), (9, 0)] {
            if let t = cal.date(bySettingHour: h, minute: m, second: 0, of: day), t > now { return t }
        }
    }
    return now.addingTimeInterval(86400)
}

/// 위젯 오른쪽 위 '새로고침' — 누르면 위젯이 바로 다시 불러옴
struct RefreshIntent: AppIntent {
    static let title: LocalizedStringResource = "새로고침"
    static let isDiscoverable = false
    func perform() async throws -> some IntentResult { .result() }
}

// MARK: - 데이터

struct Row: Hashable {
    let name: String
    let price: Int          // 만원
    let diff: Int?          // 직전 같은 평형 대비 (만원)
    let right: String       // 거래일 '12.12' 또는 평형 '34평'
    let isNew: Bool
    let url: String         // 사이트 안 경로
}

struct Entry: TimelineEntry {
    let date: Date
    let title: String       // '관심단지' · '부산'
    let day: String         // '26.12.12'
    let rows: [Row]
    let newCount: Int
    let empty: String?      // 보여줄 게 없을 때 안내
    let emptyURL: String
}

func eok(_ v: Int) -> String {
    if v >= 10000 {
        let s = String(format: "%.1f", Double(v) / 10000).replacingOccurrences(of: ".0", with: "")
        return "\(s)억"
    }
    return "\(v.formatted())만"
}

func diffText(_ d: Int?) -> (String, Color)? {
    guard let d, d != 0 else { return d == 0 ? ("－보합", GRAY) : nil }
    let a = abs(d)
    let t = a >= 10000 ? String(format: "%.1f억", Double(a) / 10000) : a.formatted()
    return ((d > 0 ? "▲" : "▼") + t, d > 0 ? UP : DOWN)
}

private func md(_ ymd: Int) -> String { String(format: "%02d.%02d", ymd / 100 % 100, ymd % 100) }
private func yymmdd(_ ymd: Int) -> String { String(format: "%02d.%02d.%02d", ymd / 10000 % 100, ymd / 100 % 100, ymd % 100) }

private func get(_ s: String) async -> Data? {
    guard let u = URL(string: s) else { return nil }
    var req = URLRequest(url: u); req.cachePolicy = .reloadIgnoringLocalCacheData; req.timeoutInterval = 15
    guard let (d, r) = try? await URLSession.shared.data(for: req), (r as? HTTPURLResponse)?.statusCode == 200 else { return nil }
    return d
}
private func json(_ s: String) async -> Any? { guard let d = await get(s) else { return nil }; return try? JSONSerialization.jsonObject(with: d) }

/// 단지 하나의 최근 매매: (계약일, 금액, 직전 같은 평형 대비)
private func latest(_ url: String) async -> (Int, Int, Int?)? {
    var list: [[Any]] = []
    var key: ([Any]) -> String = { _ in "" }
    if url.contains("/pre/") {   // 분양권: 페이지 안 pdata 의 t [계약일, 금액, 층, 타입, …]
        guard let d = await get(SITE + url), let html = String(data: d, encoding: .utf8),
              let r = html.range(of: #"<script type="application/json" id="pdata">([\s\S]*?)</script>"#, options: .regularExpression) else { return nil }
        let body = html[r].replacingOccurrences(of: #"^<script[^>]*>|</script>$"#, with: "", options: .regularExpression)
        guard let o = try? JSONSerialization.jsonObject(with: Data(body.utf8)) as? [String: Any], let t = o["t"] as? [[Any]] else { return nil }
        list = t; key = { $0.count > 3 ? "\($0[3])".replacingOccurrences(of: #"[A-Z]$"#, with: "", options: .regularExpression) : "" }
    } else {                     // 단지: s [계약일, 금액, 층, 동, 전용면적, …] 최신순
        guard let o = await json(DATA + url.replacingOccurrences(of: ".html", with: ".json")) as? [String: Any], let s = o["s"] as? [[Any]] else { return nil }
        list = s; key = { $0.count > 4 ? "\(Int(($0[4] as? Double) ?? Double("\($0[4])") ?? 0))" : "" }
    }
    let num: (Any) -> Int = { ($0 as? Int) ?? Int(($0 as? Double) ?? 0) }
    guard let f = list.first, f.count > 1 else { return nil }
    let k = key(f)
    let prev = list.dropFirst().first { key($0) == k }
    return (num(f[0]), num(f[1]), prev.map { num(f[1]) - num($0[1]) })
}

/// 단지 json 에서 금액이 같은 가장 최근 거래를 찾아, 직전 같은 평형 거래 대비 (만원)
private func diffOf(_ url: String, price: Int) async -> Int? {
    guard let o = await json(DATA + url.replacingOccurrences(of: ".html", with: ".json")) as? [String: Any], let s = o["s"] as? [[Any]] else { return nil }
    let num: (Any) -> Int = { ($0 as? Int) ?? Int(($0 as? Double) ?? 0) }
    let area: ([Any]) -> Int = { $0.count > 4 ? Int(($0[4] as? Double) ?? Double("\($0[4])") ?? 0) : 0 }
    guard let i = s.firstIndex(where: { $0.count > 1 && num($0[1]) == price }) else { return nil }
    let a = area(s[i])
    return s[(i + 1)...].first { area($0) == a }.map { price - num($0[1]) }
}

private func load(_ c: ConfigIntent, max: Int) async -> Entry {
    let g = UserDefaults(suiteName: GROUP)
    let push = await json(SITE + "push.json") as? [String: Any]
    let fresh = Set(((push?["apts"] as? [String: Any]) ?? [:]).keys)
    if c.mode == .region {
        var dir = c.sido.dir, name = c.sido.name
        if c.sido == .app {
            dir = g?.string(forKey: "regionDir") ?? ""; name = Sido.allCases.first { $0 != .app && $0.dir == dir }?.name ?? dir
            if dir.isEmpty { return Entry(date: .now, title: "관심지역", day: "", rows: [], newCount: 0, empty: "앱 홈에서 관심지역(★)을 정하거나\n위젯 편집에서 지역을 골라 주세요", emptyURL: "index.html") }
        }
        guard let o = await json(SITE + "major/\(dir).json") as? [String: Any], let cs = o["c"] as? [[Any]] else {
            return Entry(date: .now, title: name, day: "", rows: [], newCount: 0, empty: "잠시 후 다시 불러올게요", emptyURL: "\(dir)/index.html")
        }
        let top = Array(cs.filter { ($0.count > 8) && ($0[6] as? Int ?? 0) == 0 }.prefix(max))   // 분양권 빼고 매매만, 높은 가격 순
        let urls = top.map { x -> String in let u = "\(x[8])"; return u.isEmpty ? "" : "\(dir)/\(u).html" }
        let diffs = await withTaskGroup(of: (Int, Int?).self) { tg in
            for (i, x) in top.enumerated() where !urls[i].isEmpty { tg.addTask { (i, await diffOf(urls[i], price: (x[5] as? Int) ?? 0)) } }
            var m: [Int: Int] = [:]
            for await (i, v) in tg { if let v { m[i] = v } }
            return m
        }
        let rows = top.enumerated().map { (i, x) in
            Row(name: "\(x[0])", price: (x[5] as? Int) ?? 0, diff: diffs[i], right: "\(x[3])평", isNew: false,   // 지역 목록은 전부 그날 공개 거래라 점 없음
               
                url: urls[i].isEmpty ? "\(dir)/index.html" : urls[i])
        }
        return Entry(date: .now, title: name.isEmpty ? dir : name, day: "\(o["d"] ?? "")", rows: rows, newCount: 0, empty: rows.isEmpty ? "최근 매매가 없어요" : nil, emptyURL: "\(dir)/index.html")
    }
    // 관심단지: [[이름, 위치, 주소]] — 목록 위에서부터
    let favs = ( ((try? JSONSerialization.jsonObject(with: Data((g?.string(forKey: "fav") ?? "[]").utf8))) as? [[String]]) ?? []).filter { !($0.count > 2 && $0[2].hasPrefix("sub.html")) }   // 관심 청약은 위젯에서 뺌 (실거래 단지만)
    if favs.isEmpty { return Entry(date: .now, title: "관심단지", day: "", rows: [], newCount: 0, empty: "앱에서 단지의 '관심'을 누르면\n여기에 최근 거래가 보여요", emptyURL: "fav.html") }
    let pick = Array(favs.prefix(max))
    let got = await withTaskGroup(of: (Int, (Int, Int, Int?)?).self) { tg in
        for (i, f) in pick.enumerated() where f.count > 2 { tg.addTask { (i, await latest(f[2])) } }
        var m: [Int: (Int, Int, Int?)] = [:]
        for await (i, v) in tg { if let v { m[i] = v } }
        return m
    }
    var rows: [Row] = [], top = 0
    for (i, f) in pick.enumerated() where f.count > 2 {
        guard let v = got[i] else { continue }
        top = Swift.max(top, v.0)
        rows.append(Row(name: f[0], price: v.1, diff: v.2, right: md(v.0), isNew: fresh.contains(f[2]), url: f[2]))
    }
    return Entry(date: .now, title: "관심단지", day: top > 0 ? yymmdd(top) : "", rows: rows,
                 newCount: favs.filter { $0.count > 2 && fresh.contains($0[2]) }.count,
                 empty: rows.isEmpty ? "잠시 후 다시 불러올게요" : nil, emptyURL: "fav.html")
}

struct Provider: AppIntentTimelineProvider {
    func placeholder(in context: Context) -> Entry {
        Entry(date: .now, title: "관심단지", day: "26.12.12", rows: [
            Row(name: "래미안원베일리", price: 602000, diff: 12000, right: "12.12", isNew: true, url: ""),
            Row(name: "아크로리버파크", price: 585000, diff: -5000, right: "12.10", isNew: false, url: ""),
            Row(name: "반포자이", price: 455000, diff: 0, right: "12.08", isNew: false, url: ""),
            Row(name: "래미안퍼스티지", price: 480000, diff: 4000, right: "12.05", isNew: false, url: ""),
            Row(name: "반포르엘", price: 572000, diff: 8000, right: "12.03", isNew: false, url: ""),
            Row(name: "신반포2", price: 452000, diff: -3000, right: "11.29", isNew: false, url: "")],
              newCount: 1, empty: nil, emptyURL: "fav.html")
    }
    private func cap(_ f: WidgetFamily) -> Int {
        switch f { case .systemSmall: return 3; case .systemMedium: return 6; case .systemLarge: return 14; default: return 3 }
    }
    func snapshot(for c: ConfigIntent, in context: Context) async -> Entry {
        context.isPreview ? placeholder(in: context) : await load(c, max: cap(context.family))
    }
    func timeline(for c: ConfigIntent, in context: Context) async -> Timeline<Entry> {
        let e = await load(c, max: cap(context.family))
        return Timeline(entries: [e], policy: .after(nextUpdate(after: Date())))   // 화~토 7:10 · 8:00 · 9:00, 그 외엔 새로고침 버튼
    }
}

// MARK: - 화면

private func link(_ path: String) -> URL { URL(string: "nextdoorprice://open?u=" + (path.addingPercentEncoding(withAllowedCharacters: .urlQueryAllowed) ?? ""))! }

struct Logo: View {   // 옆집얼마 로고 (집 두 채)
    var body: some View {
        Canvas { ctx, size in
            let k = size.width / 60
            func P(_ pts: [(CGFloat, CGFloat)]) -> Path { var p = Path(); p.addLines(pts.map { CGPoint(x: $0.0 * k, y: $0.1 * k) }); p.closeSubpath(); return p }
            func Rr(_ x: CGFloat, _ y: CGFloat, _ w: CGFloat, _ h: CGFloat) -> Path { Path(roundedRect: CGRect(x: x * k, y: y * k, width: w * k, height: h * k), cornerRadius: 1.5 * k) }
            ctx.fill(P([(3, 19), (17, 5), (31, 19), (31, 41), (3, 41)]), with: .color(Color(red: 0.173, green: 0.208, blue: 0.388)))
            ctx.fill(Rr(9, 22, 7, 7), with: .color(.white))
            ctx.fill(P([(25, 26), (40, 12), (55, 26), (55, 41), (25, 41)]), with: .color(Color(red: 0.373, green: 0.604, blue: 0.525)))
            ctx.fill(Rr(36, 27, 8, 8), with: .color(Color(red: 0.843, green: 0.655, blue: 0.478)))
        }.frame(width: 20, height: 15)
    }
}

struct Cell: View {   // 두 줄: 단지명(·초록 점) / 가격 · 변화 · 거래일(또는 평형)
    let r: Row
    var body: some View {
        VStack(alignment: .leading, spacing: 1) {
            HStack(spacing: 3) {
                Text(r.name).font(.system(size: 12.5, weight: .heavy)).lineLimit(1).truncationMode(.tail)
                if r.isNew { Circle().fill(NEWDOT).frame(width: 6, height: 6) }
            }
            HStack(alignment: .firstTextBaseline, spacing: 5) {
                Text(eok(r.price)).font(.system(size: 14.5, weight: .black)).foregroundColor(BLUE)
                if let (t, c) = diffText(r.diff) { Text(t).font(.system(size: 10.5, weight: .heavy)).foregroundColor(c) }
                Spacer(minLength: 0)
                Text(r.right).font(.system(size: 10, weight: .semibold)).foregroundColor(GRAY)
            }.lineLimit(1)
        }
    }
}

struct Column: View {   // 칸을 고르게 나누고 칸 사이에 옅은 줄
    let rows: [Row]
    let slots: Int
    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            ForEach(0..<slots, id: \.self) { i in
                VStack(spacing: 0) {
                    if i > 0 { Rectangle().fill(Color.primary.opacity(0.07)).frame(height: 1) }
                    Group {
                        if i < rows.count { Link(destination: link(rows[i].url)) { Cell(r: rows[i]) } } else { Color.clear }
                    }.frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .leading)
                }
            }
        }
    }
}

struct Header: View {
    let e: Entry
    var compact = false   // 작은 칸: 기호만
    var body: some View {
        HStack(spacing: 5) {
            Logo()
            Text(e.title).font(.system(size: 12, weight: .heavy)).foregroundColor(Color(red: 0.42, green: 0.463, blue: 0.518)).lineLimit(1)
            if !e.day.isEmpty { Text("(\(e.day))").font(.system(size: 12, weight: .semibold)).foregroundColor(Color(red: 0.627, green: 0.659, blue: 0.71)).lineLimit(1) }
            Spacer(minLength: 0)
            Button(intent: RefreshIntent()) {
                HStack(spacing: 2) {
                    Image(systemName: "arrow.clockwise").font(.system(size: 10, weight: .bold))
                    if !compact { Text("새로고침").font(.system(size: 11, weight: .semibold)) }
                }.foregroundColor(Color(red: 0.627, green: 0.659, blue: 0.71))
            }.buttonStyle(.plain)
        }
    }
}

struct NdpWidgetView: View {
    @Environment(\.widgetFamily) var family
    let e: Entry

    var body: some View {
        switch family {
        case .accessoryInline:
            if let r = e.rows.first { Text("\(r.name) \(eok(r.price)) \(diffText(r.diff)?.0 ?? "")") } else { Text("옆집얼마") }
        case .accessoryRectangular:
            if let r = e.rows.first {
                VStack(alignment: .leading, spacing: 0) {
                    Text(r.name).font(.system(size: 13, weight: .bold)).lineLimit(1)
                    Text(eok(r.price)).font(.system(size: 18, weight: .heavy)).lineLimit(1)
                    Text([diffText(r.diff)?.0, r.right].compactMap { $0 }.joined(separator: " · ")).font(.system(size: 12, weight: .semibold)).lineLimit(1)
                }.widgetURL(link(r.url))
            } else { Text("옆집얼마\n관심단지를 추가해 주세요").font(.system(size: 12, weight: .semibold)) }
        case .accessoryCircular:
            ZStack {
                AccessoryWidgetBackground()
                VStack(spacing: -1) {
                    Text("\(e.newCount)").font(.system(size: 20, weight: .heavy)).opacity(e.newCount == 0 ? 0.45 : 1)
                    Text("새 거래").font(.system(size: 9, weight: .bold))
                }
            }.widgetURL(link(e.emptyURL))
        default:
            home
        }
    }

    @ViewBuilder var home: some View {
        VStack(alignment: .leading, spacing: 4) {
            Header(e: e, compact: family == .systemSmall)
            if let msg = e.empty {
                Spacer(minLength: 0)
                Text(msg).font(.system(size: 12, weight: .semibold)).foregroundColor(.secondary).fixedSize(horizontal: false, vertical: true)
                Spacer(minLength: 0)
            } else if family == .systemSmall {
                Column(rows: Array(e.rows.prefix(3)), slots: 3)
            } else {
                let per = family == .systemMedium ? 3 : 7   // 왼쪽 열 위→아래를 채운 뒤 오른쪽 열
                HStack(alignment: .top, spacing: 16) {
                    Column(rows: Array(e.rows.prefix(per)), slots: per)
                    Column(rows: Array(e.rows.dropFirst(per).prefix(per)), slots: per)
                }
            }
        }
        .widgetURL(link(family == .systemSmall ? (e.rows.first?.url ?? e.emptyURL) : e.emptyURL))
    }
}

@main
struct NdpWidget: Widget {
    var body: some WidgetConfiguration {
        AppIntentConfiguration(kind: "NdpWidget", intent: ConfigIntent.self, provider: Provider()) { e in
            NdpWidgetView(e: e).containerBackground(for: .widget) { Color(UIColor.systemBackground) }
        }
        .configurationDisplayName("옆집얼마")
        .description("관심단지·관심지역의 최근 실거래")
        .supportedFamilies([.systemSmall, .systemMedium, .systemLarge, .accessoryInline, .accessoryRectangular, .accessoryCircular])
    }
}
