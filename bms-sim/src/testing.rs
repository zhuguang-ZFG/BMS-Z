//! Headless automated acceptance test bench.
//!
//! Each plan runs deterministic `PhysicsSim` instances independently from the
//! live simulator, checks protection/diagnostic behaviour and returns evidence.

use crate::physics::{PhysicsFrame, PhysicsSim};
use serde::Serialize;
use std::time::Instant;

#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct TestPlanInfo {
    pub id: &'static str,
    pub name: &'static str,
    pub category: &'static str,
    pub description: &'static str,
    pub case_names: Vec<&'static str>,
}

#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct TestCaseResult {
    pub id: &'static str,
    pub name: &'static str,
    pub passed: bool,
    pub simulated_time_s: f64,
    pub detail: String,
}

#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct TestReport {
    pub plan_id: &'static str,
    pub plan_name: &'static str,
    pub category: &'static str,
    pub passed: bool,
    pub passed_cases: usize,
    pub total_cases: usize,
    pub total_simulated_time_s: f64,
    pub elapsed_ms: u64,
    pub cases: Vec<TestCaseResult>,
}

struct PlanSpec {
    id: &'static str,
    name: &'static str,
    category: &'static str,
    description: &'static str,
    case_names: &'static [&'static str],
    run: fn() -> Vec<TestCaseResult>,
}

const PLANS: [PlanSpec; 4] = [
    PlanSpec {
        id: "nominal-discharge",
        name: "标称放电精度验收",
        category: "基础模型",
        description: "以 2 A 从 80% SOC 放电 75 s（仿真时间），验证电流调节、SOC 积分、内阻/极化压降、温升和开关状态。",
        case_names: &[
            "2 A 恒流电流",
            "SOC 随放电下降",
            "内阻/极化压降",
            "放电温升",
            "全程无保护动作",
        ],
        run: run_nominal_discharge,
    },
    PlanSpec {
        id: "protection-boundaries",
        name: "保护边界验收（OVP/UVP/OT/OCP/SCD）",
        category: "保护逻辑",
        description: "分别触发过压、欠压、过温、过流与短路保护，验证故障锁存、开关断开和故障不复位。",
        case_names: &[
            "OVP 过压锁存",
            "OVP 后开关实际断开",
            "UVP 欠压锁存",
            "OT 过温锁存",
            "OCP 过流锁存",
            "SCD 短路锁存",
            "故障锁存不自动恢复",
        ],
        run: run_protection_boundaries,
    },
    PlanSpec {
        id: "sensor-diagnosis",
        name: "采样偏置与冻结帧诊断验收",
        category: "诊断台",
        description: "注入电压/电流/温度采样偏置与冷却失效，验证保护误报、DTC 和冻结帧能区分真实值与采样值。",
        case_names: &[
            "电压偏置触发 OVP 与 DTC",
            "冻结帧区分真实/采样电压",
            "电流零点漂移触发 OCP",
            "冻结帧区分真实/采样电流",
            "温度偏置触发 OT",
            "冷却失效加速温升",
        ],
        run: run_sensor_diagnosis,
    },
    PlanSpec {
        id: "safe-derate",
        name: "高温降流策略验收",
        category: "策略验证",
        description: "在 40 °C 环境用 2 A 放电到 SOC 40% 以下，验证全程无保护动作且最高温度保持在 45 °C 以下。",
        case_names: &[
            "到达 SOC 40% 目标",
            "全程无保护动作",
            "温度保持在 45 °C 以下",
            "设定电流与环境温度符合约束",
        ],
        run: run_safe_derate,
    },
];

fn round_time(value: f64) -> f64 {
    (value * 1000.0).round() / 1000.0
}

fn case(
    id: &'static str,
    name: &'static str,
    passed: bool,
    simulated_time_s: f64,
    detail: String,
) -> TestCaseResult {
    TestCaseResult {
        id,
        name,
        passed,
        simulated_time_s: round_time(simulated_time_s),
        detail,
    }
}

fn run_until<F>(
    sim: &mut PhysicsSim,
    speed: f64,
    limit: usize,
    mut predicate: F,
) -> (PhysicsFrame, bool)
where
    F: FnMut(&PhysicsFrame) -> bool,
{
    let mut frame = sim.frame();
    for _ in 0..limit {
        frame = sim.step(0.05, speed).unwrap();
        if predicate(&frame) {
            return (frame, true);
        }
    }
    (frame, false)
}

fn run_nominal_discharge() -> Vec<TestCaseResult> {
    let mut sim = PhysicsSim::from_preset("discharge").unwrap();
    let initial = sim.frame();
    for _ in 0..25 {
        sim.step(0.05, 60.0).unwrap();
    }
    let frame = sim.frame();
    let sag = frame.pack_ocv_v - frame.pack_v;
    vec![
        case(
            "nominal_current",
            "2 A 恒流电流",
            (frame.current_a - 2.0).abs() < 0.05,
            frame.time_s,
            format!("实测电流 {:.3} A，设定 2.0 A", frame.current_a),
        ),
        case(
            "nominal_soc",
            "SOC 随放电下降",
            frame.soc_true < initial.soc_true - 0.01,
            frame.time_s,
            format!(
                "SOC {:.2}% → {:.2}%",
                initial.soc_true * 100.0,
                frame.soc_true * 100.0
            ),
        ),
        case(
            "nominal_sag",
            "内阻/极化压降",
            sag > 0.05,
            frame.time_s,
            format!(
                "开路 {:.2} V，端电压 {:.2} V，压差 {:.3} V",
                frame.pack_ocv_v, frame.pack_v, sag
            ),
        ),
        case(
            "nominal_thermal",
            "放电温升",
            frame.temp_max_c > initial.temp_max_c + 0.05,
            frame.time_s,
            format!(
                "最高温度 {:.2} → {:.2} °C",
                initial.temp_max_c, frame.temp_max_c
            ),
        ),
        case(
            "nominal_safe",
            "全程无保护动作",
            frame.faults.is_empty() && frame.switch_closed,
            frame.time_s,
            format!(
                "故障 [{}]，开关 {}",
                frame.faults.join("、"),
                if frame.switch_closed { "接通" } else { "断开" }
            ),
        ),
    ]
}

fn run_protection_boundaries() -> Vec<TestCaseResult> {
    let mut cases = Vec::new();

    // OVP via 3rd-cell voltage bias; after 3 s sim the switch should have opened.
    let mut ovp = PhysicsSim::from_preset("discharge").unwrap();
    ovp.set_injections(false, 0.0, 0.34, 0.0).unwrap();
    let ovp_frame = ovp.step(0.05, 60.0).unwrap();
    let ovp_hit = ovp_frame.faults.iter().any(|f| f == "OVP");
    cases.push(case(
        "ovp_trip",
        "OVP 过压锁存",
        ovp_hit && !ovp_frame.switch_commanded,
        ovp_frame.time_s,
        format!(
            "故障 [{}]，bms_state={}",
            ovp_frame.faults.join("、"),
            ovp_frame.bms_state
        ),
    ));
    cases.push(case(
        "ovp_open",
        "OVP 后开关实际断开",
        ovp_hit && !ovp_frame.switch_closed && ovp_frame.current_a.abs() < 1e-9,
        ovp_frame.time_s,
        format!(
            "开关 {}，电流 {:.3} A",
            if ovp_frame.switch_closed { "仍接通" } else { "已断开" },
            ovp_frame.current_a
        ),
    ));

    // UVP on weak_cell.
    let mut weak = PhysicsSim::from_preset("weak_cell").unwrap();
    let (weak_frame, weak_ok) =
        run_until(&mut weak, 240.0, 200, |f| {
            f.faults.iter().any(|x| x == "UVP") && !f.switch_closed
        });
    cases.push(case(
        "uvp_trip",
        "UVP 欠压锁存",
        weak_ok,
        weak_frame.time_s,
        format!(
            "最低电芯 {:.3} V，故障 [{}]，开关 {}",
            weak_frame.cell_true_v.iter().copied().fold(f64::INFINITY, f64::min),
            weak_frame.faults.join("、"),
            if weak_frame.switch_closed { "接通" } else { "断开" }
        ),
    ));

    // OT on high_rate at 40 °C ambient.
    let mut hot = PhysicsSim::from_preset("high_rate").unwrap();
    hot.set_controls("discharge", 8.0, 40.0).unwrap();
    let (hot_frame, hot_ok) =
        run_until(&mut hot, 60.0, 100, |f| {
            f.faults.iter().any(|x| x == "OT") && !f.switch_closed
        });
    cases.push(case(
        "ot_trip",
        "OT 过温锁存",
        hot_ok,
        hot_frame.time_s,
        format!(
            "最高温 {:.1} °C，故障 [{}]",
            hot_frame.temp_max_c,
            hot_frame.faults.join("、")
        ),
    ));

    // OCP via current sensor zero drift on 2 A discharge.
    let mut ocp = PhysicsSim::from_preset("discharge").unwrap();
    ocp.set_injections(false, 0.0, 0.0, 8.5).unwrap();
    let (ocp_frame, ocp_ok) = run_until(&mut ocp, 60.0, 20, |f| {
        f.faults.iter().any(|x| x == "OCP") && !f.switch_closed
    });
    cases.push(case(
        "ocp_trip",
        "OCP 过流锁存",
        ocp_ok,
        ocp_frame.time_s,
        format!(
            "真实电流 {:.2} A，故障 [{}]",
            ocp_frame.current_a,
            ocp_frame.faults.join("、")
        ),
    ));

    // SCD on short preset.
    let mut short = PhysicsSim::from_preset("short").unwrap();
    let (scd_frame, scd_ok) =
        run_until(&mut short, 1.0, 80, |f| {
            f.faults.iter().any(|x| x == "SCD") && !f.switch_closed
        });
    cases.push(case(
        "scd_trip",
        "SCD 短路锁存",
        scd_ok,
        scd_frame.time_s,
        format!(
            "故障 [{}]，开关 {}",
            scd_frame.faults.join("、"),
            if scd_frame.switch_closed { "接通" } else { "断开" }
        ),
    ));

    // Latched fault must not recover after continued rest.
    let mut latched_frame = weak.step(0.05, 20.0).unwrap();
    for _ in 0..4 {
        latched_frame = weak.step(0.05, 20.0).unwrap();
    }
    cases.push(case(
        "latch_persists",
        "故障锁存不自动恢复",
        latched_frame.faults.iter().any(|x| x == "UVP")
            && !latched_frame.switch_commanded
            && latched_frame.current_a.abs() < 1e-9,
        latched_frame.time_s,
        format!(
            "继续运行后故障 [{}]，开关 {}",
            latched_frame.faults.join("、"),
            if latched_frame.switch_closed { "接通" } else { "断开" }
        ),
    ));
    cases
}

fn run_sensor_diagnosis() -> Vec<TestCaseResult> {
    let mut cases = Vec::new();

    let mut bias = PhysicsSim::from_preset("discharge").unwrap();
    bias.set_injections(false, 0.0, 0.34, 0.0).unwrap();
    let bias_frame = bias.step(0.05, 60.0).unwrap();
    let bias_ovp = bias_frame.faults.iter().any(|f| f == "OVP");
    let bias_dtc = bias_frame
        .dtcs
        .iter()
        .any(|d| d.code == "P0A01" && d.status == "latched")
        && bias_frame
            .dtcs
            .iter()
            .any(|d| d.code == "P0B02" && d.status == "active");
    cases.push(case(
        "voltage_bias_dtc",
        "电压偏置触发 OVP 与 DTC",
        bias_ovp && bias_dtc,
        bias_frame.time_s,
        format!(
            "故障 [{}]，DTC [{}]",
            bias_frame.faults.join("、"),
            bias_frame
                .dtcs
                .iter()
                .map(|d| d.code)
                .collect::<Vec<_>>()
                .join("、")
        ),
    ));
    let bias_freeze_ok = bias_frame.freeze_frame.as_ref().map_or(false, |ff| {
        ff.measured_max_cell_v > 4.2 && ff.max_cell_v < 4.05
    });
    let bias_detail = bias_frame
        .freeze_frame
        .as_ref()
        .map(|ff| {
            format!(
                "真实最高 {:.3} V / 采样最高 {:.3} V",
                ff.max_cell_v, ff.measured_max_cell_v
            )
        })
        .unwrap_or_else(|| "未记录冻结帧".to_string());
    cases.push(case(
        "voltage_bias_freeze",
        "冻结帧区分真实/采样电压",
        bias_freeze_ok,
        bias_frame.time_s,
        bias_detail,
    ));

    let mut drift = PhysicsSim::from_preset("discharge").unwrap();
    drift.set_injections(false, 0.0, 0.0, 8.5).unwrap();
    let drift_frame = drift.step(0.05, 60.0).unwrap();
    let drift_ocp = drift_frame.faults.iter().any(|f| f == "OCP");
    let drift_dtc = drift_frame.dtcs.iter().any(|d| d.code == "P0A03")
        && drift_frame.dtcs.iter().any(|d| d.code == "P0B04");
    cases.push(case(
        "current_drift_dtc",
        "电流零点漂移触发 OCP",
        drift_ocp && drift_dtc,
        drift_frame.time_s,
        format!(
            "故障 [{}]，DTC [{}]",
            drift_frame.faults.join("、"),
            drift_frame.dtcs.iter().map(|d| d.code).collect::<Vec<_>>().join("、")
        ),
    ));
    let drift_freeze_ok = drift_frame.freeze_frame.as_ref().map_or(false, |ff| {
        ff.measured_current_a > 10.0 && ff.current_a < 3.0
    });
    let drift_detail = drift_frame
        .freeze_frame
        .as_ref()
        .map(|ff| {
            format!(
                "真实 {:.2} A / 采样 {:.2} A",
                ff.current_a, ff.measured_current_a
            )
        })
        .unwrap_or_else(|| "未记录冻结帧".to_string());
    cases.push(case(
        "current_drift_freeze",
        "冻结帧区分真实/采样电流",
        drift_freeze_ok,
        drift_frame.time_s,
        drift_detail,
    ));

    let mut temp = PhysicsSim::from_preset("discharge").unwrap();
    temp.set_controls("discharge", 2.0, 30.0).unwrap();
    temp.set_injections(false, 20.0, 0.0, 0.0).unwrap();
    let temp_frame = temp.step(0.05, 60.0).unwrap();
    let temp_ok = temp_frame.faults.iter().any(|f| f == "OT")
        && temp_frame.dtcs.iter().any(|d| d.code == "P0B03")
        && temp_frame.freeze_frame.as_ref().map_or(false, |ff| {
            ff.measured_temp_max_c > 45.0 && ff.temp_max_c < 35.0
        });
    let temp_detail = temp_frame
        .freeze_frame
        .as_ref()
        .map(|ff| {
            format!(
                "真实最高 {:.1} °C / 采样最高 {:.1} °C",
                ff.temp_max_c, ff.measured_temp_max_c
            )
        })
        .unwrap_or_else(|| "未记录冻结帧".to_string());
    cases.push(case(
        "temp_bias_ot",
        "温度偏置触发 OT",
        temp_ok,
        temp_frame.time_s,
        temp_detail,
    ));

    let mut normal = PhysicsSim::from_preset("high_rate").unwrap();
    let mut hot = PhysicsSim::from_preset("high_rate").unwrap();
    hot.set_injections(true, 0.0, 0.0, 0.0).unwrap();
    for _ in 0..40 {
        normal.step(0.05, 60.0).unwrap();
        hot.step(0.05, 60.0).unwrap();
    }
    let nf = normal.frame();
    let hf = hot.frame();
    cases.push(case(
        "cooling_loss_hotter",
        "冷却失效加速温升",
        hf.temp_max_c > nf.temp_max_c + 0.3
            && hf.dtcs.iter().any(|d| d.code == "P0B01" && d.status == "active"),
        hf.time_s,
        format!(
            "正常最高 {:.2} °C vs 冷却失效 {:.2} °C",
            nf.temp_max_c, hf.temp_max_c
        ),
    ));

    cases
}

fn run_safe_derate() -> Vec<TestCaseResult> {
    let mut sim = PhysicsSim::from_preset("high_rate").unwrap();
    sim.set_controls("discharge", 2.0, 40.0).unwrap();
    let (frame, reached) = run_until(&mut sim, 240.0, 200, |f| {
        f.soc_true <= 0.40 || !f.faults.is_empty()
    });
    vec![
        case(
            "derate_soc",
            "到达 SOC 40% 目标",
            reached && frame.soc_true <= 0.40,
            frame.time_s,
            format!(
                "SOC {:.2}%，故障 [{}]",
                frame.soc_true * 100.0,
                frame.faults.join("、")
            ),
        ),
        case(
            "derate_safe",
            "全程无保护动作",
            frame.faults.is_empty() && frame.switch_closed,
            frame.time_s,
            format!(
                "故障 [{}]，开关 {}",
                frame.faults.join("、"),
                if frame.switch_closed { "接通" } else { "断开" }
            ),
        ),
        case(
            "derate_temp",
            "温度保持在 45 °C 以下",
            frame.temp_max_c < 45.0,
            frame.time_s,
            format!("最高温度 {:.1} °C", frame.temp_max_c),
        ),
        case(
            "derate_controls",
            "设定电流与环境温度符合约束",
            (frame.controls.current_a - 2.0).abs() < 0.01
                && (frame.controls.ambient_c - 40.0).abs() < 0.01
                && (frame.current_a - 2.0).abs() < 0.05,
            frame.time_s,
            format!(
                "设定 {:.1} A / {:.0} °C，实际电流 {:.2} A",
                frame.controls.current_a, frame.controls.ambient_c, frame.current_a
            ),
        ),
    ]
}

fn spec_by_id(plan_id: &str) -> Result<&'static PlanSpec, String> {
    PLANS
        .iter()
        .find(|plan| plan.id == plan_id)
        .ok_or_else(|| format!("未知测试计划：{plan_id}"))
}

fn info(plan: &PlanSpec) -> TestPlanInfo {
    TestPlanInfo {
        id: plan.id,
        name: plan.name,
        category: plan.category,
        description: plan.description,
        case_names: plan.case_names.to_vec(),
    }
}

pub fn plans() -> Vec<TestPlanInfo> {
    PLANS.iter().map(info).collect()
}

pub fn run_plan(plan_id: &str) -> Result<TestReport, String> {
    let plan = spec_by_id(plan_id)?;
    let started = Instant::now();
    let cases = (plan.run)();
    let elapsed_ms = started.elapsed().as_millis() as u64;
    let passed_cases = cases.iter().filter(|case| case.passed).count();
    let total_cases = cases.len();
    let total_simulated_time_s = round_time(cases.iter().map(|case| case.simulated_time_s).sum());
    Ok(TestReport {
        plan_id: plan.id,
        plan_name: plan.name,
        category: plan.category,
        passed: total_cases > 0 && passed_cases == total_cases,
        passed_cases,
        total_cases,
        total_simulated_time_s,
        elapsed_ms,
        cases,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::collections::BTreeSet;

    #[test]
    fn built_in_plans_are_well_formed() {
        let plans = plans();
        assert_eq!(plans.len(), 4);
        let mut ids = BTreeSet::new();
        for plan in &plans {
            assert!(ids.insert(plan.id), "duplicate plan {}", plan.id);
            assert!(!plan.case_names.is_empty());
            let report = run_plan(plan.id).unwrap();
            assert_eq!(report.total_cases, plan.case_names.len());
            assert_eq!(report.cases.len(), plan.case_names.len());
            assert!(report.passed, "{} failed: {:?}", plan.name, report.cases);
            assert_eq!(report.passed_cases, report.total_cases);
            for case in &report.cases {
                assert!(case.passed, "case {} failed: {}", case.id, case.detail);
                assert!(!case.detail.is_empty());
            }
        }
    }

    #[test]
    fn unknown_plan_is_rejected_and_report_serializes() {
        assert!(run_plan("missing-plan").is_err());
        let report = run_plan("nominal-discharge").unwrap();
        let json = serde_json::to_string(&report).unwrap();
        assert!(json.contains("\"planId\":\"nominal-discharge\""));
        assert!(json.contains("\"passed\":true"));
        assert!(json.contains("\"cases\""));
    }
}
