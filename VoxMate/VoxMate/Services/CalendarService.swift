import EventKit
import Foundation

class CalendarService {
    static let shared = CalendarService()
    private let eventStore = EKEventStore()

    func requestAccess(completion: @escaping (Bool) -> Void) {
        if #available(iOS 17.0, *) {
            eventStore.requestFullAccessToEvents { granted, _ in
                DispatchQueue.main.async { completion(granted) }
            }
        } else {
            eventStore.requestAccess(to: .event) { granted, _ in
                DispatchQueue.main.async { completion(granted) }
            }
        }
    }

    func fetchAndGenerateReminders(advanceMinutes: Int, force: Bool = false, completion: @escaping ([ReminderItem]) -> Void) {
        let now = Date()
        let endDate = Calendar.current.date(byAdding: .hour, value: 24, to: now)!
        let predicate = eventStore.predicateForEvents(withStart: now, end: endDate, calendars: nil)
        let events = eventStore.events(matching: predicate)

        let formatter = ISO8601DateFormatter()
        formatter.timeZone = TimeZone.current  // send local time to server
        let eventDicts: [[String: String]] = events.map { event in
            [
                "id": event.eventIdentifier ?? UUID().uuidString,
                "title": event.title ?? "Untitled",
                "start_time": formatter.string(from: event.startDate),
                "type": "",
            ]
        }

        guard !eventDicts.isEmpty else {
            DispatchQueue.main.async { completion([]) }
            return
        }

        let base = NetworkService.shared.serverBaseURL
        guard let url = URL(string: "\(base)/reminder/generate") else {
            DispatchQueue.main.async { completion([]) }
            return
        }

        var request = URLRequest(url: url)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.timeoutInterval = 120
        request.httpBody = try? JSONSerialization.data(withJSONObject: [
            "events": eventDicts,
            "advance_minutes": advanceMinutes,
            "force": force,
        ])

        URLSession.shared.dataTask(with: request) { data, _, _ in
            guard let data = data,
                  let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any],
                  let audios = json["audios"] as? [[String: Any]] else {
                DispatchQueue.main.async { completion([]) }
                return
            }

            var items: [ReminderItem] = []
            for audio in audios {
                let audioUrl = audio["audio_url"] as? String ?? ""
                let text = audio["text"] as? String ?? ""
                let fullURL: String? = {
                    if audioUrl.isEmpty { return nil }
                    return audioUrl.hasPrefix("http") ? audioUrl : "\(base)\(audioUrl)"
                }()

                let eid = audio["event_id"] as? String ?? ""
                let matchedEvent = events.first { $0.eventIdentifier == eid }
                let triggerDate = matchedEvent?.startDate.addingTimeInterval(-Double(advanceMinutes) * 60) ?? Date()

                items.append(ReminderItem(
                    eventId: eid,
                    title: matchedEvent?.title ?? (audio["event_title"] as? String ?? ""),
                    text: text,
                    audioURL: fullURL,
                    triggerDate: triggerDate
                ))
            }

            DispatchQueue.main.async { completion(items) }
        }.resume()
    }
}
