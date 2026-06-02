import Foundation

class NetworkService {
    static let shared = NetworkService()

    var serverBaseURL: String {
        UserDefaults.standard.string(forKey: "serverBaseURL") ?? "http://192.168.1.100:8000"
    }

    func checkHealth() async throws -> String {
        let url = URL(string: "\(serverBaseURL)/health")!
        var request = URLRequest(url: url, timeoutInterval: 15)
        request.setValue("1", forHTTPHeaderField: "ngrok-skip-browser-warning")
        let (data, _) = try await URLSession.shared.data(for: request)
        if let json = try? JSONSerialization.jsonObject(with: data) as? [String: Any] {
            let status = json["status"] as? String ?? "unknown"
            let llm = json["llm"] as? String ?? "?"
            return "Server: \(status)\nLLM: \(llm)"
        }
        return String(data: data, encoding: .utf8) ?? "invalid response"
    }

    func fetchUpcomingEvents(hours: Int) async throws -> [[String: Any]] {
        let url = URL(string: "\(serverBaseURL)/reminder/upcoming?hours=\(hours)")!
        let (data, _) = try await URLSession.shared.data(from: url)
        let json = try JSONSerialization.jsonObject(with: data) as? [String: Any]
        return json?["events"] as? [[String: Any]] ?? []
    }

    func generateReminders(events: [CalendarEvent]) async throws -> [AudioItem] {
        let url = URL(string: "\(serverBaseURL)/reminder/generate")!
        var request = URLRequest(url: url)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")

        let body: [String: Any] = [
            "events": events.map { ev in
                [
                    "id": ev.id,
                    "title": ev.title,
                    "time": ISO8601DateFormatter().string(from: ev.startDate),
                    "type": ev.type ?? "",
                ]
            },
            "force": false,
        ]
        request.httpBody = try JSONSerialization.data(withJSONObject: body)

        let (data, _) = try await URLSession.shared.data(for: request)
        let json = try JSONSerialization.jsonObject(with: data) as? [String: Any]
        let audios = json?["audios"] as? [[String: Any]] ?? []
        return audios.compactMap { AudioItem(from: $0) }
    }

    func sendChatMessage(_ message: String) async throws -> [String: Any] {
        let url = URL(string: "\(serverBaseURL)/chat/send")!
        var request = URLRequest(url: url)
        request.httpMethod = "POST"
        request.setValue("application/json", forHTTPHeaderField: "Content-Type")
        request.httpBody = try JSONSerialization.data(withJSONObject: ["message": message])
        let (data, _) = try await URLSession.shared.data(for: request)
        return (try? JSONSerialization.jsonObject(with: data) as? [String: Any]) ?? [:]
    }
}
