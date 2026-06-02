import UserNotifications
import Foundation

class NotificationService: NSObject, UNUserNotificationCenterDelegate {
    static let shared = NotificationService()

    private static let soundsDir: URL = {
        let lib = FileManager.default.urls(for: .libraryDirectory, in: .userDomainMask)[0]
        let dir = lib.appendingPathComponent("Sounds")
        try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        return dir
    }()

    override private init() {
        super.init()
        UNUserNotificationCenter.current().delegate = self
    }

    func requestAuthorization(completion: @escaping (Bool) -> Void) {
        UNUserNotificationCenter.current().requestAuthorization(options: [.alert, .sound, .badge]) { granted, _ in
            DispatchQueue.main.async { completion(granted) }
        }
    }

    // MARK: - UNUserNotificationCenterDelegate

    func userNotificationCenter(
        _ center: UNUserNotificationCenter,
        willPresent notification: UNNotification,
        withCompletionHandler completionHandler: @escaping (UNNotificationPresentationOptions) -> Void
    ) {
        completionHandler([.banner, .sound, .badge])
    }

    func fireTestNotification() {
        let content = UNMutableNotificationContent()
        content.title = "VoxMate"
        content.body = "Install success! VoxMate is ready."
        content.sound = .default
        let trigger = UNTimeIntervalNotificationTrigger(timeInterval: 5, repeats: false)
        let request = UNNotificationRequest(identifier: "test", content: content, trigger: trigger)
        UNUserNotificationCenter.current().add(request)
    }

    func scheduleReminders(_ items: [ReminderItem]) {
        UNUserNotificationCenter.current().removeAllPendingNotificationRequests()

        for item in items {
            let components = Calendar.current.dateComponents(
                [.year, .month, .day, .hour, .minute], from: item.triggerDate
            )
            let trigger = UNCalendarNotificationTrigger(dateMatching: components, repeats: false)

            // Reuse local audio if already downloaded (eventId is stable per-event-content)
            let soundFile = Self.soundsDir.appendingPathComponent("\(item.eventId).wav")
            if FileManager.default.fileExists(atPath: soundFile.path) {
                let soundName = UNNotificationSoundName(rawValue: "\(item.eventId).wav")
                let content = UNMutableNotificationContent()
                content.title = "VoxMate"
                content.body = item.text
                content.sound = UNNotificationSound(named: soundName)
                let req = UNNotificationRequest(identifier: item.eventId, content: content, trigger: trigger)
                UNUserNotificationCenter.current().add(req)
                continue
            }

            // Download only if not already cached locally
            if let urlStr = item.audioURL, let url = URL(string: urlStr) {
                downloadAndSchedule(
                    url: url,
                    eventId: item.eventId,
                    body: item.text,
                    trigger: trigger
                )
            } else {
                let content = UNMutableNotificationContent()
                content.title = "VoxMate"
                content.body = item.text
                content.sound = .default
                let request = UNNotificationRequest(identifier: item.eventId, content: content, trigger: trigger)
                UNUserNotificationCenter.current().add(request)
            }
        }
    }

    private func downloadAndSchedule(
        url: URL,
        eventId: String,
        body: String,
        trigger: UNNotificationTrigger
    ) {
        var request = URLRequest(url: url, timeoutInterval: 30)
        request.setValue("1", forHTTPHeaderField: "ngrok-skip-browser-warning")
        URLSession.shared.dataTask(with: request) { data, _, error in
            guard let data = data, !data.isEmpty else {
                let content = UNMutableNotificationContent()
                content.title = "VoxMate"
                content.body = body
                content.sound = .default
                let req = UNNotificationRequest(identifier: eventId, content: content, trigger: trigger)
                UNUserNotificationCenter.current().add(req)
                return
            }
            let soundFile = Self.soundsDir.appendingPathComponent("\(eventId).wav")
            do {
                try data.write(to: soundFile, options: .atomic)
            } catch {
                let content = UNMutableNotificationContent()
                content.title = "VoxMate"
                content.body = body
                content.sound = .default
                let req = UNNotificationRequest(identifier: eventId, content: content, trigger: trigger)
                UNUserNotificationCenter.current().add(req)
                return
            }
            let soundName = UNNotificationSoundName(rawValue: "\(eventId).wav")
            let content = UNMutableNotificationContent()
            content.title = "VoxMate"
            content.body = body
            content.sound = UNNotificationSound(named: soundName)
            let req = UNNotificationRequest(identifier: eventId, content: content, trigger: trigger)
            UNUserNotificationCenter.current().add(req)
        }.resume()
    }
}
