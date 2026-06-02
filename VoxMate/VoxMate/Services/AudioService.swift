import Foundation
import AVFoundation

class AudioService {
    static let shared = AudioService()
    private var recorder: AVAudioRecorder?
    private var recordingURL: URL?

    func requestMicrophonePermission(completion: @escaping (Bool) -> Void) {
        AVAudioSession.sharedInstance().requestRecordPermission { granted in
            DispatchQueue.main.async { completion(granted) }
        }
    }

    func startRecording() -> URL? {
        let tmp = URL(fileURLWithPath: NSTemporaryDirectory())
            .appendingPathComponent("voxmate_record_\(UUID().uuidString).wav")
        let settings: [String: Any] = [
            AVFormatIDKey: Int(kAudioFormatLinearPCM),
            AVSampleRateKey: 16000,
            AVNumberOfChannelsKey: 1,
            AVLinearPCMBitDepthKey: 16,
            AVEncoderAudioQualityKey: AVAudioQuality.high.rawValue,
        ]
        do {
            try AVAudioSession.sharedInstance().setCategory(.playAndRecord, options: [.defaultToSpeaker])
            try AVAudioSession.sharedInstance().setActive(true)
            recorder = try AVAudioRecorder(url: tmp, settings: settings)
            recorder?.record()
            recordingURL = tmp
            return tmp
        } catch {
            print("Record error: \(error)")
            return nil
        }
    }

    func stopRecording() -> URL? {
        recorder?.stop()
        recorder = nil
        // Reset audio session to playback for chat TTS
        try? AVAudioSession.sharedInstance().setCategory(.playback)
        return recordingURL
    }
}
