import SwiftUI
import Charts

struct ResultsView: View {
    let report: AnalysisReport
    let onReset: () -> Void

    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 20) {

                // Header
                HStack(alignment: .top) {
                    VStack(alignment: .leading, spacing: 4) {
                        Text(report.profile.name.isEmpty ? "Swim Analysis" : report.profile.name)
                            .font(.title2).fontWeight(.semibold)
                        Text("\(report.profile.stroke.capitalized) · \(report.profile.level.capitalized) · \(report.profile.pool_length)m pool")
                            .font(.callout).foregroundStyle(.secondary)
                    }
                    Spacer()
                    Button("New Analysis", action: onReset)
                        .buttonStyle(.bordered)
                }

                // Score + verdict
                ScoreHeaderView(report: report)

                // Phase timeline
                PhaseTimelineView(phaseSummary: report.phase_summary)

                // Key metrics grid
                MetricsGridView(metrics: report.raw_metrics)

                // Speed chart
                if !report.velocity_profile.isEmpty {
                    SpeedChartView(profile: report.velocity_profile)
                }

                // Per-metric breakdown
                MetricBreakdownView(scores: report.metric_scores)

                // Detection quality
                HStack(spacing: 4) {
                    Image(systemName: "info.circle")
                        .font(.caption)
                    Text("\(report.frames_detected)/\(report.frames_analyzed) frames with pose detected")
                        .font(.caption)
                }
                .foregroundStyle(.tertiary)
                .padding(.bottom, 8)
            }
            .padding(20)
        }
    }
}

// MARK: - Score Header

struct ScoreHeaderView: View {
    let report: AnalysisReport

    var scoreColor: Color {
        switch report.overall_score {
        case 80...100: return .green
        case 60...79:  return .yellow
        default:       return .red
        }
    }

    var body: some View {
        HStack(spacing: 20) {
            // Score ring
            ZStack {
                Circle()
                    .stroke(scoreColor.opacity(0.15), lineWidth: 8)
                Circle()
                    .trim(from: 0, to: CGFloat(report.overall_score) / 100)
                    .stroke(scoreColor, style: StrokeStyle(lineWidth: 8, lineCap: .round))
                    .rotationEffect(.degrees(-90))
                VStack(spacing: 0) {
                    Text("\(report.overall_score)")
                        .font(.system(size: 32, weight: .semibold, design: .rounded))
                    Text("/ 100")
                        .font(.caption2).foregroundStyle(.secondary)
                }
            }
            .frame(width: 90, height: 90)

            VStack(alignment: .leading, spacing: 6) {
                Text(report.verdict)
                    .font(.title3).fontWeight(.semibold)
                    .foregroundStyle(scoreColor)
                Text(report.verdict_detail)
                    .font(.callout).foregroundStyle(.secondary)
                    .fixedSize(horizontal: false, vertical: true)
            }

            Spacer()
        }
        .padding(16)
        .background(.background)
        .clipShape(RoundedRectangle(cornerRadius: 12))
        .overlay(RoundedRectangle(cornerRadius: 12).stroke(.separator, lineWidth: 0.5))
    }
}

// MARK: - Phase Timeline

struct PhaseTimelineView: View {
    let phaseSummary: [String: PhaseTiming]

    var totalDuration: Double {
        phaseSummary.values.map(\.duration).reduce(0, +)
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("Phase breakdown").font(.headline)
            GeometryReader { geo in
                HStack(spacing: 2) {
                    ForEach(["dive", "underwater", "swimming"], id: \.self) { phase in
                        if let timing = phaseSummary[phase], totalDuration > 0 {
                            let ratio = timing.duration / totalDuration
                            ZStack {
                                Rectangle().fill(phaseColor(phase))
                                if ratio > 0.12 {
                                    VStack(spacing: 2) {
                                        Text(phase.capitalized).font(.caption2).foregroundStyle(.white)
                                        Text(String(format: "%.1fs", timing.duration))
                                            .font(.caption2).foregroundStyle(.white.opacity(0.8))
                                    }
                                }
                            }
                            .frame(width: geo.size.width * ratio)
                            .clipShape(RoundedRectangle(cornerRadius: phase == "dive" ? 6 : 0))
                        }
                    }
                }
            }
            .frame(height: 36)
            .clipShape(RoundedRectangle(cornerRadius: 6))

            // Legend
            HStack(spacing: 16) {
                ForEach(["dive", "underwater", "swimming"], id: \.self) { phase in
                    if let timing = phaseSummary[phase] {
                        HStack(spacing: 4) {
                            RoundedRectangle(cornerRadius: 2)
                                .fill(phaseColor(phase))
                                .frame(width: 10, height: 10)
                            Text("\(phase.capitalized) \(String(format: "%.1fs", timing.duration))")
                                .font(.caption).foregroundStyle(.secondary)
                        }
                    }
                }
            }
        }
    }

    func phaseColor(_ phase: String) -> Color {
        switch phase {
        case "dive":        return Color(red: 0.094, green: 0.373, blue: 0.647)
        case "underwater":  return Color(red: 0.059, green: 0.431, blue: 0.337)
        case "swimming":    return Color(red: 0.231, green: 0.427, blue: 0.067)
        default:            return .gray
        }
    }
}

// MARK: - Metrics Grid

struct MetricsGridView: View {
    let metrics: RawMetrics

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("Key metrics").font(.headline)
            LazyVGrid(columns: [GridItem(.flexible()), GridItem(.flexible()),
                                GridItem(.flexible()), GridItem(.flexible())], spacing: 10) {
                MetricTile(label: "Top speed", value: String(format: "%.2f", metrics.top_speed_ms), unit: "m/s")
                MetricTile(label: "Stroke rate", value: String(format: "%.0f", metrics.stroke_rate_spm), unit: "spm")
                MetricTile(label: "Underwater", value: String(format: "%.1f", metrics.underwater_distance_m), unit: "m")
                MetricTile(label: "Est. force", value: String(format: "%.0f", metrics.propulsive_force_n), unit: "N")
                MetricTile(label: "DPS", value: String(format: "%.2f", metrics.distance_per_stroke_m), unit: "m/stroke")
                MetricTile(label: "Body roll", value: String(format: "%.1f", metrics.body_roll_deg), unit: "°")
                MetricTile(label: "Dive angle", value: String(format: "%.1f", metrics.dive_angle_deg), unit: "°")
                MetricTile(label: "Avg speed", value: String(format: "%.2f", metrics.avg_speed_ms), unit: "m/s")
            }
        }
    }
}

struct MetricTile: View {
    let label: String
    let value: String
    let unit: String

    var body: some View {
        VStack(alignment: .leading, spacing: 4) {
            Text(label).font(.caption).foregroundStyle(.secondary)
            HStack(alignment: .firstTextBaseline, spacing: 2) {
                Text(value).font(.title3).fontWeight(.medium)
                Text(unit).font(.caption).foregroundStyle(.secondary)
            }
        }
        .padding(12)
        .frame(maxWidth: .infinity, alignment: .leading)
        .background(.background.secondary)
        .clipShape(RoundedRectangle(cornerRadius: 8))
    }
}

// MARK: - Speed Chart

struct SpeedChartView: View {
    let profile: [VelocityPoint]

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("Speed profile").font(.headline)
            Chart {
                ForEach(profile) { point in
                    LineMark(
                        x: .value("Position (m)", point.position_m),
                        y: .value("Speed (m/s)", point.velocity_ms)
                    )
                    .foregroundStyle(Color.accentColor)
                    .interpolationMethod(.catmullRom)

                    AreaMark(
                        x: .value("Position (m)", point.position_m),
                        y: .value("Speed (m/s)", point.velocity_ms)
                    )
                    .foregroundStyle(Color.accentColor.opacity(0.08))
                    .interpolationMethod(.catmullRom)
                }
            }
            .frame(height: 140)
            .chartXAxisLabel("Pool position (m)")
            .chartYAxisLabel("m/s")
        }
    }
}

// MARK: - Metric Breakdown

struct MetricBreakdownView: View {
    let scores: [MetricScore]

    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            Text("Coaching feedback").font(.headline)
            VStack(spacing: 0) {
                ForEach(scores) { metric in
                    MetricRowView(metric: metric)
                    if metric.id != scores.last?.id {
                        Divider().padding(.leading, 16)
                    }
                }
            }
            .background(.background)
            .clipShape(RoundedRectangle(cornerRadius: 10))
            .overlay(RoundedRectangle(cornerRadius: 10).stroke(.separator, lineWidth: 0.5))
        }
    }
}

struct MetricRowView: View {
    let metric: MetricScore
    @State private var expanded = false

    var statusDot: Color {
        switch metric.status {
        case "optimal":     return .green
        case "acceptable":  return .yellow
        default:            return .red
        }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 0) {
            Button(action: { withAnimation(.easeInOut(duration: 0.15)) { expanded.toggle() } }) {
                HStack(spacing: 12) {
                    Circle().fill(statusDot).frame(width: 8, height: 8)
                    VStack(alignment: .leading, spacing: 2) {
                        Text(metric.name).font(.callout).fontWeight(.medium)
                        Text("\(formattedValue(metric.value))\(metric.unit)  ·  target \(formattedValue(metric.target_low))–\(formattedValue(metric.target_high))\(metric.unit)")
                            .font(.caption).foregroundStyle(.secondary)
                    }
                    Spacer()
                    // Mini score bar
                    ZStack(alignment: .leading) {
                        RoundedRectangle(cornerRadius: 3)
                            .fill(.secondary.opacity(0.15))
                            .frame(width: 60, height: 5)
                        RoundedRectangle(cornerRadius: 3)
                            .fill(statusDot)
                            .frame(width: 60 * CGFloat(metric.score) / 100, height: 5)
                    }
                    Text("\(metric.score)")
                        .font(.caption).fontWeight(.medium)
                        .foregroundStyle(.secondary)
                        .frame(width: 28, alignment: .trailing)
                    Image(systemName: expanded ? "chevron.up" : "chevron.down")
                        .font(.caption2).foregroundStyle(.tertiary)
                }
                .padding(.horizontal, 16)
                .padding(.vertical, 12)
                .contentShape(Rectangle())
            }
            .buttonStyle(.plain)

            if expanded {
                Text(metric.feedback)
                    .font(.callout).foregroundStyle(.secondary)
                    .padding(.horizontal, 36)
                    .padding(.bottom, 12)
                    .transition(.opacity.combined(with: .move(edge: .top)))
            }
        }
    }

    func formattedValue(_ v: Double) -> String {
        v.truncatingRemainder(dividingBy: 1) == 0 ? String(format: "%.0f", v) : String(format: "%.1f", v)
    }
}
