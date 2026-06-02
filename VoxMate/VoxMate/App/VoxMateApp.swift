import SwiftUI

@main
struct VoxMateApp: App {
    var body: some Scene {
        WindowGroup {
            ContentView()
                .onAppear {
                    NotificationService.shared.requestAuthorization { granted in
                        if granted { NotificationService.shared.fireTestNotification() }
                    }
                    CalendarService.shared.requestAccess { _ in }
                }
        }
    }
}
