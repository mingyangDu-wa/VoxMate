import SwiftUI

struct ContentView: View {
    var body: some View {
        TabView {
            ReminderListView()
                .tabItem {
                    Label("Reminders", systemImage: "bell.fill")
                }
            ChatView()
                .tabItem {
                    Label("Chat", systemImage: "message.fill")
                }
        }
    }
}
