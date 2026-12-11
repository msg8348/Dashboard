// 옆집얼마 홈 화면 위젯 — 관심지역(없으면 전국)의 오늘 신규 매매·신고가·전월세 + 신고가 단지 | 주요거래 단지
// 데이터: https://nextdoorprice.com/widget.json (사이트 배포 때 만들어짐) · 관심지역: 앱이 App Group 에 저장
import WidgetKit
import SwiftUI

private let GROUP = "group.com.nextdoorprice.app"
private let NAVY = Color(red: 0.173, green: 0.208, blue: 0.388)     // #2c3563
private let RED = Color(red: 1.0, green: 0.55, blue: 0.45)
private let GREEN = Color(red: 0.624, green: 0.780, blue: 0.722)   // #9fc7b8

struct Hl: Decodable { let n: String; let p: Int; let u: String }
struct Region: Decodable { let n: String; let c: Int; let h: Int; let r: Int; let u: String; let hl: [Hl]; let mj: [Hl]? }
struct Feed: Decodable { let d: String; let all: Region; let s: [String: Region] }

struct Entry: TimelineEntry {
    let date: Date
    let region: Region?
    let day: String
}

func won(_ v: Int) -> String {
    let e = v / 10000, r = v % 10000
    if e > 0 && r > 0 { return "\(e)억 \(r.formatted())" }
    return e > 0 ? "\(e)억" : "\(r.formatted())"
}

struct Provider: TimelineProvider {
    func placeholder(in context: Context) -> Entry {
        Entry(date: .now, region: Region(n: "부산", c: 72, h: 3, r: 176, u: "busan/index.html",
                                         hl: [Hl(n: "엘시티", p: 450000, u: ""), Hl(n: "경남마리나", p: 210000, u: "")],
                                         mj: [Hl(n: "마린시티자이", p: 162000, u: ""), Hl(n: "더샵센텀파크1차", p: 120000, u: "")]), day: "12.11")
    }
    func getSnapshot(in context: Context, completion: @escaping (Entry) -> Void) {
        fetch { completion($0 ?? placeholder(in: context)) }
    }
    func getTimeline(in context: Context, completion: @escaping (Timeline<Entry>) -> Void) {
        fetch { e in
            let next = Calendar.current.date(byAdding: .hour, value: 1, to: .now) ?? .now
            completion(Timeline(entries: [e ?? Entry(date: .now, region: nil, day: "")], policy: .after(next)))
        }
    }
    private func fetch(_ done: @escaping (Entry?) -> Void) {
        let key = UserDefaults(suiteName: GROUP)?.string(forKey: "region") ?? ""
        guard let url = URL(string: "https://nextdoorprice.com/widget.json") else { return done(nil) }
        var req = URLRequest(url: url); req.cachePolicy = .reloadIgnoringLocalCacheData; req.timeoutInterval = 15
        URLSession.shared.dataTask(with: req) { data, _, _ in
            guard let data, let f = try? JSONDecoder().decode(Feed.self, from: data) else { return done(nil) }
            done(Entry(date: .now, region: (key.isEmpty ? nil : f.s[key]) ?? f.all, day: f.d))
        }.resume()
    }
}

struct NdpWidgetView: View {
    @Environment(\.widgetFamily) var family
    let e: Entry

    var body: some View {
        Group {
            if let r = e.region {
                HStack(alignment: .top, spacing: 10) {
                    VStack(alignment: .leading, spacing: 4) {
                        Text("\(r.n) 아파트 실거래").font(.system(size: 12.5, weight: .heavy)).lineLimit(1).minimumScaleFactor(0.8)
                        Text("신규 매매 · \(e.day)").font(.system(size: 10.5, weight: .semibold)).opacity(0.7)
                        HStack(alignment: .firstTextBaseline, spacing: 2) {
                            Text("\(r.c)").font(.system(size: 32, weight: .heavy)).minimumScaleFactor(0.6).lineLimit(1)
                            Text("건").font(.system(size: 13, weight: .bold))
                        }
                        if family == .systemSmall {
                            HStack(spacing: 3) {
                                Text("신고가").opacity(0.8); Text("\(r.h)").foregroundColor(RED).fontWeight(.heavy)
                                Text("·").opacity(0.6); Text("전월세 \(r.r)").opacity(0.8)
                            }.font(.system(size: 11, weight: .semibold)).lineLimit(1)
                        } else {
                            VStack(alignment: .leading, spacing: 2) {
                                HStack(spacing: 3) { Text("신고가").opacity(0.8); Text("\(r.h)").foregroundColor(RED).fontWeight(.heavy) }
                                Text("전월세 \(r.r)").opacity(0.8)
                            }.font(.system(size: 10.5, weight: .semibold)).lineLimit(1)
                        }
                    }
                    .frame(width: family == .systemSmall ? nil : 104, alignment: .leading)
                    if family != .systemSmall {
                        column("오늘 신고가", RED, r.hl)
                        Rectangle().fill(Color.white.opacity(0.18)).frame(width: 1).frame(maxHeight: .infinity)
                        column("오늘 주요거래", GREEN, r.mj ?? [])
                    }
                }
                .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading)
                .widgetURL(URL(string: "nextdoorprice://open?u=\(r.u)"))
            } else {
                VStack(spacing: 6) {
                    Text("옆집얼마").font(.system(size: 15, weight: .heavy))
                    Text("실거래를 불러오지 못했어요").font(.system(size: 11)).opacity(0.7)
                }
            }
        }
        .foregroundColor(.white)
        .ndpBackground(NAVY)
    }

    // 단지 3곳 세로 목록 (이름 한 줄 · 가격 한 줄)
    func column(_ title: String, _ color: Color, _ list: [Hl]) -> some View {
        VStack(alignment: .leading, spacing: 6) {
            Text(title).font(.system(size: 10.5, weight: .heavy)).foregroundColor(color).lineLimit(1)
            if list.isEmpty {
                Text("아직 없어요").font(.system(size: 11.5, weight: .semibold)).opacity(0.7)
            }
            ForEach(Array(list.prefix(3).enumerated()), id: \.offset) { _, h in
                VStack(alignment: .leading, spacing: 0) {
                    Text(h.n).font(.system(size: 11.5, weight: .bold)).lineLimit(1).truncationMode(.tail)
                    Text(won(h.p)).font(.system(size: 11.5, weight: .heavy)).opacity(0.85).lineLimit(1)
                }
            }
        }.frame(maxWidth: .infinity, alignment: .leading)
    }
}

extension View {
    @ViewBuilder func ndpBackground(_ c: Color) -> some View {
        if #available(iOS 17.0, *) {
            self.containerBackground(c, for: .widget)
        } else {
            self.padding().background(c)
        }
    }
}

@main
struct NdpWidget: Widget {
    var body: some WidgetConfiguration {
        StaticConfiguration(kind: "NdpWidget", provider: Provider()) { e in NdpWidgetView(e: e) }
            .configurationDisplayName("옆집얼마 실거래")
            .description("관심지역(없으면 전국)의 오늘 신규 매매·신고가·주요거래를 보여줘요.")
            .supportedFamilies([.systemSmall, .systemMedium])
    }
}
