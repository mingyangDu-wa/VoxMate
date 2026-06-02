import Foundation

struct ChatMessage: Identifiable {
    let id = UUID()
    let role: String  // "user" or "assistant"
    let content: String
    let audioURL: String?
    let timestamp = Date()

    init(role: String, content: String, audioURL: String? = nil) {
        self.role = role
        self.content = content
        self.audioURL = audioURL
    }
}
