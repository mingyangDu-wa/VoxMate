import SwiftUI
import AVFoundation

struct ReminderListView: View {
    @State private var items: [ReminderItem] = []
    @State private var isLoading = false
    @State private var statusText = "Pull to refresh"
    @State private var audioError: String?
    @State private var showAudioError = false
    @State private var audioPlayer: AVAudioPlayer?
    @Environment(\.scenePhase) private var scenePhase
    @AppStorage("advanceMinutes") private var advanceMinutes: Int = 15

    var body: some View {
        NavigationView {
            VStack {
                if isLoading {
                    ProgressView("Generating...")
                }
                Text(statusText).font(.caption).foregroundColor(.secondary).padding(.top)

                List(items) { item in
                    VStack(alignment: .leading, spacing: 6) {
                        Text(item.title).font(.headline)
                        Text(item.text).font(.caption).foregroundColor(.secondary)
                        Text("Reminder: \(item.triggerDate, style: .time)")
                            .font(.caption2)

                        if let urlStr = item.audioURL, let url = URL(string: urlStr) {
                            Button(action: { play(url: url) }) {
                                HStack {
                                    Image(systemName: "play.circle.fill")
                                    Text("Play")
                                }
                                .font(.caption).foregroundColor(.blue)
                            }
                        } else {
                            Label("No audio", systemImage: "exclamationmark.triangle")
                                .font(.caption).foregroundColor(.orange)
                        }
                    }
                    .padding(.vertical, 4)
                }
            }
            .navigationTitle("Reminders")
            .toolbar {
                NavigationLink(destination: ReminderSettingsView()) {
                    Image(systemName: "gearshape")
                }
            }
            .refreshable { loadReminders(force: true) }
            .onAppear { loadReminders(force: false) }
            .onChange(of: scenePhase) { phase in
                if phase == .active { loadReminders(force: false) }
            }
            .alert("Audio Error", isPresented: $showAudioError) {
                Button("OK", role: .cancel) { }
            } message: {
                Text(audioError ?? "Unknown error")
            }
        }
    }

    func play(url: URL) {
        var request = URLRequest(url: url, timeoutInterval: 30)
        request.setValue("1", forHTTPHeaderField: "ngrok-skip-browser-warning")
        URLSession.shared.dataTask(with: request) { data, response, error in
            if let error = error {
                DispatchQueue.main.async {
                    audioError = "Download: \(error.localizedDescription)"
                    showAudioError = true
                }
                return
            }
            guard let httpResponse = response as? HTTPURLResponse else {
                DispatchQueue.main.async {
                    audioError = "No HTTP response"
                    showAudioError = true
                }
                return
            }
            guard httpResponse.statusCode == 200 else {
                DispatchQueue.main.async {
                    audioError = "HTTP \(httpResponse.statusCode)"
                    showAudioError = true
                }
                return
            }
            guard let data = data, !data.isEmpty else {
                DispatchQueue.main.async {
                    audioError = "Empty body"
                    showAudioError = true
                }
                return
            }
            let caches = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)[0]
            let tmp = caches.appendingPathComponent("voxmate_\(UUID().uuidString).wav")
            do {
                try data.write(to: tmp, options: .atomic)
            } catch {
                DispatchQueue.main.async {
                    audioError = "Write: \(error.localizedDescription)"
                    showAudioError = true
                }
                return
            }
            DispatchQueue.main.async {
                do {
                    try AVAudioSession.sharedInstance().setCategory(.playback)
                    try AVAudioSession.sharedInstance().setActive(true)
                    audioPlayer?.stop()
                    audioPlayer = try AVAudioPlayer(contentsOf: tmp)
                    audioPlayer?.prepareToPlay()
                    audioPlayer?.play()
                } catch {
                    audioError = "Play: \(error.localizedDescription)"
                    showAudioError = true
                }
            }
        }.resume()
    }

    func loadReminders(force: Bool) {
        isLoading = true
        statusText = "Reading calendar..."
        CalendarService.shared.requestAccess { granted in
            guard granted else {
                statusText = "Calendar permission denied"
                isLoading = false
                return
            }
            statusText = "Generating voice reminders..."
            CalendarService.shared.fetchAndGenerateReminders(
                advanceMinutes: advanceMinutes, force: force
            ) { items in
                self.items = items
                self.isLoading = false
                self.statusText = items.isEmpty ? "No events" : "\(items.count) reminders ready"
                if !items.isEmpty {
                    NotificationService.shared.scheduleReminders(items)
                }
            }
        }
    }
}
