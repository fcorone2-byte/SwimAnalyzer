import Foundation

// MARK: - Swimmer Profile

struct SwimmerProfile: Codable {
    var height_cm: Double = 178
    var weight_kg: Double = 72
    var level: String = "intermediate"
    var stroke: String = "freestyle"
    var pool_length: Int = 50
    var name: String = ""
}

// MARK: - Analysis Report (decoded from Python JSON output)

struct AnalysisReport: Codable, Identifiable {
    var id = UUID()
    let overall_score: Int
    let verdict: String
    let verdict_detail: String
    let metric_scores: [MetricScore]
    let phase_summary: [String: PhaseTiming]
    let raw_metrics: RawMetrics
    let velocity_profile: [VelocityPoint]
    let frames_analyzed: Int
    let frames_detected: Int
    let profile: SwimmerProfile

    enum CodingKeys: String, CodingKey {
        case overall_score, verdict, verdict_detail, metric_scores,
             phase_summary, raw_metrics, velocity_profile,
             frames_analyzed, frames_detected, profile
    }

    var verdictColor: String {
        switch overall_score {
        case 80...100: return "green"
        case 60...79:  return "yellow"
        default:       return "red"
        }
    }
}

struct MetricScore: Codable, Identifiable {
    var id: String { name }
    let name: String
    let value: Double
    let unit: String
    let score: Int
    let status: String
    let target_low: Double
    let target_high: Double
    let feedback: String
    let priority: String

    var statusColor: String {
        switch status {
        case "optimal":     return "green"
        case "acceptable":  return "yellow"
        default:            return "red"
        }
    }
}

struct PhaseTiming: Codable {
    let start: Double
    let end: Double
    let duration: Double
}

struct RawMetrics: Codable {
    let top_speed_ms: Double
    let avg_speed_ms: Double
    let stroke_rate_spm: Double
    let underwater_distance_m: Double
    let propulsive_force_n: Double
    let distance_per_stroke_m: Double
    let body_roll_deg: Double
    let dive_angle_deg: Double
    let scale_m_per_px: Double
}

struct VelocityPoint: Codable, Identifiable {
    var id: Int { frame_idx }
    let frame_idx: Int
    let timestamp: Double
    let velocity_ms: Double
    let position_m: Double
}

// MARK: - Analysis State

enum AnalysisState: Equatable {
    case idle
    case analyzing(step: String, progress: Double)
    case complete(AnalysisReport)
    case failed(String)
}
