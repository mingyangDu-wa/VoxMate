import Foundation

struct ReminderItem: Identifiable {
    var id: String { eventId }
    let eventId: String
    let title: String
    let text: String
    let audioURL: String?   // remote URL for streaming
    let triggerDate: Date
}
