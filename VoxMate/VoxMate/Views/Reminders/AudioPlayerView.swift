import SwiftUI
import AVFoundation

struct AudioPlayerView: View {
    let url: URL
    @State private var player: AVPlayer?
    @State private var isPlaying = false

    var body: some View {
        Button(action: togglePlay) {
            HStack {
                Image(systemName: isPlaying ? "pause.circle" : "play.circle")
                Text(isPlaying ? "Pause" : "Play")
            }
            .font(.caption)
        }
        .onDisappear { player?.pause() }
    }

    func togglePlay() {
        if player == nil {
            player = AVPlayer(url: url)
        }
        if isPlaying {
            player?.pause()
        } else {
            player?.seek(to: .zero)
            player?.play()
        }
        isPlaying.toggle()
    }
}
