import SwiftUI

struct ReminderSettingsView: View {
    @AppStorage("advanceMinutes") private var advanceMinutes: Int = 15
    @AppStorage("serverBaseURL") private var serverURL: String = "http://192.168.1.100:8000"

    var body: some View {
        Form {
            Section("Server") {
                TextField("Server URL", text: $serverURL)
                    .keyboardType(.URL)
                    .autocapitalization(.none)
            }
            Section("Reminder") {
                Stepper(value: $advanceMinutes, in: 5...60, step: 5) {
                    Text("\(advanceMinutes) min before")
                }
            }
        }
        .navigationTitle("Settings")
    }
}
