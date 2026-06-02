import Foundation

struct CalendarEvent: Identifiable {
    let id: String
    let title: String
    let startDate: Date
    let type: String?

    init?(from dict: [String: Any]) {
        guard let id = dict["id"] as? String,
              let title = dict["title"] as? String,
              let timeStr = dict["time"] as? String else { return nil }
        self.id = id
        self.title = title
        self.type = dict["type"] as? String
        // Parse ISO 8601
        let fmt = ISO8601DateFormatter()
        fmt.formatOptions = [.withInternetDateTime, .withFractionalSeconds]
        self.startDate = fmt.date(from: timeStr) ??
            ISO8601DateFormatter().date(from: timeStr) ??
            Date()
    }
}

struct AudioItem: Identifiable {
    let id = UUID()
    let eventID: String
    let audioURL: String
    let text: String

    init?(from dict: [String: Any]) {
        guard let audioURL = dict["audio_url"] as? String else { return nil }
        self.eventID = dict["event_id"] as? String ?? ""
        self.audioURL = audioURL
        self.text = dict["text"] as? String ?? ""
    }
}
