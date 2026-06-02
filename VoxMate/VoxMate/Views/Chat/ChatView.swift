import SwiftUI
import AVFoundation
import Speech

struct ChatView: View {
    @State private var messages: [ChatMessage] = [
        ChatMessage(role: "assistant", content: "你好呀，我是 VoxMate，想聊什么都可以跟我说~")
    ]
    @State private var inputText = ""
    @State private var isRecording = false
    @State private var isLoading = false
    @State private var audioPlayer: AVAudioPlayer?
    @State private var showError = false
    @State private var errorMsg = ""
    @State private var speechRecognizer = SFSpeechRecognizer(locale: Locale(identifier: "zh-CN"))

    var body: some View {
        VStack(spacing: 0) {
            ScrollViewReader { proxy in
                ScrollView {
                    LazyVStack(spacing: 8) {
                        ForEach(messages) { msg in
                            VStack(alignment: msg.role == "user" ? .trailing : .leading, spacing: 2) {
                                ChatBubble(message: msg)
                                if msg.role == "assistant", let urlStr = msg.audioURL, let url = URL(string: urlStr) {
                                    Button(action: { playAudio(url: url) }) {
                                        HStack(spacing: 4) {
                                            Image(systemName: "play.circle.fill")
                                            Text("Play").font(.caption)
                                        }
                                        .foregroundColor(.blue)
                                        .padding(.leading, msg.role == "assistant" ? 16 : 0)
                                    }
                                }
                            }
                            .padding(.horizontal, 8)
                        }
                        if isLoading {
                            HStack { Spacer()
                                ProgressView().padding()
                            }
                        }
                    }
                }
                .onChange(of: messages.count) { _ in
                    if let last = messages.last {
                        withAnimation { proxy.scrollTo(last.id, anchor: .bottom) }
                    }
                }
            }

            Divider()
            HStack(spacing: 8) {
                // Voice button — press & hold
                Circle()
                    .fill(isRecording ? Color.red : Color.blue.opacity(0.7))
                    .frame(width: 44, height: 44)
                    .overlay(Image(systemName: "mic.fill").foregroundColor(.white).font(.system(size: 18)))
                    .gesture(
                        DragGesture(minimumDistance: 0)
                            .onChanged { _ in
                                if !isRecording { startVoice() }
                            }
                            .onEnded { _ in
                                if isRecording { stopVoice() }
                            }
                    )

                TextField("Say something...", text: $inputText)
                    .textFieldStyle(.roundedBorder)
                    .disabled(isLoading)

                Button(action: sendText) {
                    Image(systemName: "paperplane.fill")
                        .font(.system(size: 20))
                        .foregroundColor(inputText.trimmingCharacters(in: .whitespaces).isEmpty ? .gray : .blue)
                }
                .disabled(inputText.trimmingCharacters(in: .whitespaces).isEmpty || isLoading)
            }
            .padding(.horizontal, 8)
            .padding(.vertical, 6)
        }
        .alert("Error", isPresented: $showError) {
            Button("OK", role: .cancel) {}
        } message: {
            Text(errorMsg)
        }
    }

    // MARK: - Voice

    func startVoice() {
        AudioService.shared.requestMicrophonePermission { granted in
            guard granted else {
                errorMsg = "Microphone permission denied"
                showError = true
                return
            }
            SFSpeechRecognizer.requestAuthorization { status in
                guard status == .authorized else {
                    DispatchQueue.main.async {
                        errorMsg = "Speech recognition not authorized"
                        showError = true
                    }
                    return
                }
                DispatchQueue.main.async {
                    isRecording = true
                    _ = AudioService.shared.startRecording()
                }
            }
        }
    }

    func stopVoice() {
        isRecording = false
        guard let url = AudioService.shared.stopRecording() else { return }
        guard let recognizer = speechRecognizer, recognizer.isAvailable else {
            errorMsg = "Speech recognizer unavailable"
            showError = true
            return
        }
        let request = SFSpeechURLRecognitionRequest(url: url)
        recognizer.recognitionTask(with: request) { result, error in
            if let result = result, result.isFinal {
                DispatchQueue.main.async {
                    inputText = result.bestTranscription.formattedString
                }
            }
        }
    }

    // MARK: - Send

    func sendText() {
        let text = inputText.trimmingCharacters(in: .whitespaces)
        guard !text.isEmpty else { return }
        let userMsg = ChatMessage(role: "user", content: text)
        messages.append(userMsg)
        inputText = ""
        isLoading = true

        Task {
            do {
                let json = try await NetworkService.shared.sendChatMessage(text)
                let reply = json["text"] as? String ?? ""
                let audioURL = json["audio_url"] as? String ?? ""
                let fullAudioURL: String? = {
                    if audioURL.isEmpty { return nil }
                    return audioURL.hasPrefix("http") ? audioURL : "\(NetworkService.shared.serverBaseURL)\(audioURL)"
                }()
                let assistantMsg = ChatMessage(role: "assistant", content: reply, audioURL: fullAudioURL)
                await MainActor.run {
                    messages.append(assistantMsg)
                    isLoading = false
                }
            } catch {
                await MainActor.run {
                    errorMsg = error.localizedDescription
                    showError = true
                    isLoading = false
                }
            }
        }
    }

    // MARK: - Play

    func playAudio(url: URL) {
        var request = URLRequest(url: url, timeoutInterval: 30)
        request.setValue("1", forHTTPHeaderField: "ngrok-skip-browser-warning")
        URLSession.shared.dataTask(with: request) { data, _, error in
            guard let data = data, !data.isEmpty else { return }
            let caches = FileManager.default.urls(for: .cachesDirectory, in: .userDomainMask)[0]
            let tmp = caches.appendingPathComponent("voxmate_chat_\(UUID().uuidString).wav")
            do { try data.write(to: tmp, options: .atomic) } catch { return }
            DispatchQueue.main.async {
                do {
                    try AVAudioSession.sharedInstance().setCategory(.playback)
                    try AVAudioSession.sharedInstance().setActive(true)
                    audioPlayer?.stop()
                    audioPlayer = try AVAudioPlayer(contentsOf: tmp)
                    audioPlayer?.prepareToPlay()
                    audioPlayer?.play()
                } catch {
                    errorMsg = error.localizedDescription
                    showError = true
                }
            }
        }.resume()
    }
}
