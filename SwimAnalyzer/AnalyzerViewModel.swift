import Foundation
import Combine

@MainActor
class AnalyzerViewModel: ObservableObject {
    @Published var profile = SwimmerProfile()
    @Published var videoURL: URL? = nil
    @Published var state: AnalysisState = .idle

    var canAnalyze: Bool {
        videoURL != nil && state != .analyzing(step: "", progress: 0)
    }

    var analyzeButtonLabel: String {
        if case .analyzing = state { return "Analyzing..." }
        return "Analyze Swim"
    }

    func reset() {
        state = .idle
        videoURL = nil
    }

    func analyze() {
        guard let videoURL else { return }

        state = .analyzing(step: "Starting Python backend...", progress: 0.05)

        Task {
            do {
                let report = try await runPythonAnalysis(videoURL: videoURL, profile: profile)
                self.state = .complete(report)
            } catch {
                self.state = .failed(error.localizedDescription)
            }
        }
    }

    private func runPythonAnalysis(videoURL: URL, profile: SwimmerProfile) async throws -> AnalysisReport {
        // Encode profile to JSON
        let encoder = JSONEncoder()
        let profileData = try encoder.encode(profile)
        let profileJSON = String(data: profileData, encoding: .utf8) ?? "{}"

        // Find Python script path relative to app bundle
        let scriptPath = pythonScriptPath()

        let steps: [(String, Double)] = [
            ("Extracting pose keypoints...", 0.15),
            ("Segmenting swim phases...", 0.40),
            ("Computing performance metrics...", 0.65),
            ("Scoring against benchmarks...", 0.85),
            ("Generating report...", 0.95),
        ]

        // Update progress in parallel with process running
        let progressTask = Task {
            for (step, progress) in steps {
                try await Task.sleep(nanoseconds: 2_000_000_000)
                await MainActor.run {
                    if case .analyzing = self.state {
                        self.state = .analyzing(step: step, progress: progress)
                    }
                }
            }
        }

        let process = Process()
        process.executableURL = URL(fileURLWithPath: "/usr/bin/env")
        process.arguments = [
            "python3",
            scriptPath,
            "--video", videoURL.path,
            "--profile", profileJSON,
        ]

        let stdout = Pipe()
        let stderr = Pipe()
        process.standardOutput = stdout
        process.standardError = stderr

        try process.run()
        process.waitUntilExit()
        progressTask.cancel()

        let outputData = stdout.fileHandleForReading.readDataToEndOfFile()
        let errorData = stderr.fileHandleForReading.readDataToEndOfFile()

        guard process.terminationStatus == 0 else {
            let errorMsg = String(data: errorData, encoding: .utf8) ?? "Unknown error"
            throw AnalysisError.pythonFailed(errorMsg)
        }

        // Parse JSON output
        let decoder = JSONDecoder()
        do {
            let report = try decoder.decode(AnalysisReport.self, from: outputData)
            return report
        } catch {
            // Check if Python returned an error JSON
            if let errJSON = try? JSONSerialization.jsonObject(with: outputData) as? [String: Any],
               let errMsg = errJSON["error"] as? String {
                throw AnalysisError.analysisError(errMsg)
            }
            throw AnalysisError.parseError(error.localizedDescription)
        }
    }

    private func pythonScriptPath() -> String {
        // Look for analyzer/main.py relative to the app bundle
        if let bundlePath = Bundle.main.resourcePath {
            let candidate = (bundlePath as NSString).appendingPathComponent("analyzer/main.py")
            if FileManager.default.fileExists(atPath: candidate) {
                return candidate
            }
        }
        // Fallback: assume running from repo root (development)
        let devPath = FileManager.default.currentDirectoryPath
        return "\(devPath)/analyzer/main.py"
    }
}

enum AnalysisError: LocalizedError {
    case pythonFailed(String)
    case analysisError(String)
    case parseError(String)

    var errorDescription: String? {
        switch self {
        case .pythonFailed(let msg):
            return "Python backend error:\n\(msg)"
        case .analysisError(let msg):
            return msg
        case .parseError(let msg):
            return "Could not parse analysis output: \(msg)"
        }
    }
}
