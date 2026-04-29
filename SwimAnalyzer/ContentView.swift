import SwiftUI

struct ContentView: View {
    @StateObject private var vm = AnalyzerViewModel()

    var body: some View {
        HSplitView {
            // Left panel — profile + upload
            SidebarView(vm: vm)
                .frame(minWidth: 280, maxWidth: 340)

            // Right panel — results or empty state
            Group {
                switch vm.state {
                case .idle:
                    EmptyStateView()
                case .analyzing(let step, let progress):
                    AnalyzingView(step: step, progress: progress)
                case .complete(let report):
                    ResultsView(report: report, onReset: { vm.reset() })
                case .failed(let msg):
                    ErrorView(message: msg, onRetry: { vm.reset() })
                }
            }
            .frame(maxWidth: .infinity, maxHeight: .infinity)
        }
        .frame(minWidth: 900, minHeight: 620)
    }
}

// MARK: - Sidebar

struct SidebarView: View {
    @ObservedObject var vm: AnalyzerViewModel

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {
                // Logo / title
                VStack(alignment: .leading, spacing: 2) {
                    Text("SwimAnalyzer")
                        .font(.title2).fontWeight(.semibold)
                    Text("Biomechanics · AI-powered")
                        .font(.caption).foregroundStyle(.secondary)
                }
                .padding(.top, 8)

                Divider()

                // Swimmer profile
                ProfileFormView(profile: $vm.profile)

                Divider()

                // Video drop zone
                VideoDropView(videoURL: $vm.videoURL)

                Spacer(minLength: 12)

                // Analyze button
                Button(action: vm.analyze) {
                    HStack {
                        Spacer()
                        if case .analyzing = vm.state {
                            ProgressView().scaleEffect(0.7)
                        }
                        Text(vm.analyzeButtonLabel)
                            .fontWeight(.medium)
                        Spacer()
                    }
                }
                .buttonStyle(.borderedProminent)
                .controlSize(.large)
                .disabled(!vm.canAnalyze)
            }
            .padding(16)
        }
        .background(.background)
    }
}

// MARK: - Profile Form

struct ProfileFormView: View {
    @Binding var profile: SwimmerProfile

    let levels = ["beginner", "intermediate", "competitive", "elite"]
    let strokes = ["freestyle", "butterfly", "backstroke", "breaststroke"]
    let pools = [25, 50]

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Label("Swimmer Profile", systemImage: "person.fill")
                .font(.headline)

            TextField("Name (optional)", text: $profile.name)
                .textFieldStyle(.roundedBorder)

            HStack(spacing: 8) {
                VStack(alignment: .leading, spacing: 4) {
                    Text("Height (cm)").font(.caption).foregroundStyle(.secondary)
                    TextField("cm", value: $profile.height_cm, format: .number)
                        .textFieldStyle(.roundedBorder)
                }
                VStack(alignment: .leading, spacing: 4) {
                    Text("Weight (kg)").font(.caption).foregroundStyle(.secondary)
                    TextField("kg", value: $profile.weight_kg, format: .number)
                        .textFieldStyle(.roundedBorder)
                }
            }

            VStack(alignment: .leading, spacing: 4) {
                Text("Experience level").font(.caption).foregroundStyle(.secondary)
                Picker("Level", selection: $profile.level) {
                    ForEach(levels, id: \.self) { Text($0.capitalized).tag($0) }
                }
                .pickerStyle(.segmented)
            }

            HStack(spacing: 8) {
                VStack(alignment: .leading, spacing: 4) {
                    Text("Stroke").font(.caption).foregroundStyle(.secondary)
                    Picker("Stroke", selection: $profile.stroke) {
                        ForEach(strokes, id: \.self) { Text($0.capitalized).tag($0) }
                    }
                    .pickerStyle(.menu)
                    .frame(maxWidth: .infinity, alignment: .leading)
                }
                VStack(alignment: .leading, spacing: 4) {
                    Text("Pool (m)").font(.caption).foregroundStyle(.secondary)
                    Picker("Pool", selection: $profile.pool_length) {
                        ForEach(pools, id: \.self) { Text("\($0)m").tag($0) }
                    }
                    .pickerStyle(.segmented)
                }
            }
        }
    }
}

// MARK: - Video Drop Zone

struct VideoDropView: View {
    @Binding var videoURL: URL?
    @State private var isTargeted = false

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Label("Video", systemImage: "film").font(.headline)

            ZStack {
                RoundedRectangle(cornerRadius: 10)
                    .strokeBorder(
                        isTargeted ? Color.accentColor : Color.secondary.opacity(0.4),
                        style: StrokeStyle(lineWidth: 1.5, dash: [6])
                    )
                    .background(
                        RoundedRectangle(cornerRadius: 10)
                            .fill(isTargeted ? Color.accentColor.opacity(0.05) : Color.clear)
                    )

                if let url = videoURL {
                    HStack(spacing: 8) {
                        Image(systemName: "checkmark.circle.fill")
                            .foregroundStyle(.green)
                        VStack(alignment: .leading, spacing: 2) {
                            Text(url.lastPathComponent)
                                .font(.caption).fontWeight(.medium)
                                .lineLimit(1)
                            Text("Tap to change")
                                .font(.caption2).foregroundStyle(.secondary)
                        }
                        Spacer()
                    }
                    .padding(12)
                } else {
                    VStack(spacing: 6) {
                        Image(systemName: "video.badge.plus")
                            .font(.title2).foregroundStyle(.secondary)
                        Text("Drop video here")
                            .font(.callout).foregroundStyle(.secondary)
                        Text("Side-view angle recommended")
                            .font(.caption2).foregroundStyle(.tertiary)
                    }
                    .padding(20)
                }
            }
            .onTapGesture { openFilePicker() }
            .onDrop(of: [.fileURL], isTargeted: $isTargeted) { providers in
                providers.first?.loadItem(forTypeIdentifier: "public.file-url", options: nil) { item, _ in
                    if let data = item as? Data, let url = URL(dataRepresentation: data, relativeTo: nil) {
                        DispatchQueue.main.async { videoURL = url }
                    }
                }
                return true
            }
        }
    }

    func openFilePicker() {
        let panel = NSOpenPanel()
        panel.allowedContentTypes = [.movie, .video]
        panel.allowsMultipleSelection = false
        if panel.runModal() == .OK {
            videoURL = panel.url
        }
    }
}

// MARK: - Empty / Loading / Error states

struct EmptyStateView: View {
    var body: some View {
        VStack(spacing: 16) {
            Image(systemName: "waveform.path.ecg")
                .font(.system(size: 52))
                .foregroundStyle(.quaternary)
            Text("Ready to analyze")
                .font(.title3).foregroundStyle(.secondary)
            Text("Fill in the swimmer profile, drop a video, and hit Analyze.")
                .font(.callout).foregroundStyle(.tertiary)
                .multilineTextAlignment(.center)
                .frame(maxWidth: 260)
        }
    }
}

struct AnalyzingView: View {
    let step: String
    let progress: Double

    var body: some View {
        VStack(spacing: 20) {
            ProgressView(value: progress)
                .progressViewStyle(.linear)
                .frame(maxWidth: 320)
            Text(step)
                .font(.callout).foregroundStyle(.secondary)
            Text("\(Int(progress * 100))%")
                .font(.caption).foregroundStyle(.tertiary)
        }
        .padding()
    }
}

struct ErrorView: View {
    let message: String
    let onRetry: () -> Void

    var body: some View {
        VStack(spacing: 16) {
            Image(systemName: "exclamationmark.triangle.fill")
                .font(.system(size: 40))
                .foregroundStyle(.orange)
            Text("Analysis failed")
                .font(.title3)
            Text(message)
                .font(.callout).foregroundStyle(.secondary)
                .multilineTextAlignment(.center)
                .frame(maxWidth: 320)
            Button("Try Again", action: onRetry)
                .buttonStyle(.borderedProminent)
        }
        .padding()
    }
}
