//! Guided learning engine for the real-time 4S physics lab.
//!
//! Lessons, experiment checkpoints, quiz grading and progress persistence all
//! live in Rust. The frontend only renders the current step and sends the live
//! `PhysicsFrame` through `check_step`/`answer_quiz`.

use crate::physics::PhysicsFrame;
use serde::Serialize;
use std::collections::{BTreeMap, BTreeSet};
use std::fs;
use std::path::PathBuf;
use std::sync::Mutex;
use tauri::{AppHandle, Manager};

type ProgressMap = BTreeMap<String, BTreeSet<String>>;

#[derive(Default)]
struct LearningInner {
    completed: ProgressMap,
    loaded: bool,
}

pub struct LearningState {
    inner: Mutex<LearningInner>,
}

impl Default for LearningState {
    fn default() -> Self {
        Self {
            inner: Mutex::new(LearningInner::default()),
        }
    }
}

#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct QuizInfo {
    pub question: &'static str,
    pub options: Vec<&'static str>,
}

#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct LessonStepInfo {
    pub id: &'static str,
    pub title: &'static str,
    pub kind: &'static str,
    pub instruction: &'static str,
    pub hint: &'static str,
    pub quiz: Option<QuizInfo>,
}

#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct LessonInfo {
    pub id: &'static str,
    pub level: &'static str,
    pub title: &'static str,
    pub tagline: &'static str,
    pub goal: &'static str,
    pub preset_id: &'static str,
    pub suggested_speed: f64,
    pub book_chapter: &'static str,
    pub minutes: u8,
    pub steps: Vec<LessonStepInfo>,
}

#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct LessonProgressInfo {
    pub lesson_id: String,
    pub completed_step_ids: Vec<String>,
    pub completed: bool,
}

#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct LearningOverview {
    pub lessons: Vec<LessonInfo>,
    pub progress: Vec<LessonProgressInfo>,
    pub completed_lessons: usize,
    pub total_lessons: usize,
}

#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct LearningCheckResult {
    pub passed: bool,
    pub message: String,
    pub lesson_complete: bool,
    pub completed_step_ids: Vec<String>,
}

#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct QuizResult {
    pub correct: bool,
    pub explanation: &'static str,
    pub lesson_complete: bool,
    pub completed_step_ids: Vec<String>,
}

#[derive(Clone, Copy, Debug)]
enum SimCheck {
    LoadSag {
        min_time_s: f64,
        min_current_a: f64,
        min_gap_v: f64,
    },
    RestRecover {
        max_gap_v: f64,
    },
    HeatRise {
        min_temp_c: f64,
        min_current_a: f64,
    },
    Fault(&'static str),
    ChargeCv {
        max_charge_current_a: f64,
        min_cell_v: f64,
    },
    ColdEkf {
        min_time_s: f64,
        min_abs_soc_error: f64,
    },
    FaultWithAmbient {
        code: &'static str,
        min_ambient_c: f64,
    },
    LatchedRecovered {
        code: &'static str,
        min_cell_v: f64,
    },
    SafeDerate {
        max_current_a: f64,
        min_ambient_c: f64,
        max_soc: f64,
    },
    FalseOvpFromBias {
        min_voltage_bias_v: f64,
    },
}

#[derive(Clone, Copy, Debug)]
enum StepCheck {
    Sim(SimCheck),
    Quiz {
        answer: usize,
        explanation: &'static str,
    },
}

#[derive(Clone, Debug)]
struct StepSpec {
    info: LessonStepInfo,
    check: StepCheck,
}

#[derive(Clone, Debug)]
struct LessonSpec {
    id: &'static str,
    level: &'static str,
    title: &'static str,
    tagline: &'static str,
    goal: &'static str,
    preset_id: &'static str,
    suggested_speed: f64,
    book_chapter: &'static str,
    minutes: u8,
    steps: Vec<StepSpec>,
}

fn sim_step(
    id: &'static str,
    title: &'static str,
    instruction: &'static str,
    hint: &'static str,
    check: SimCheck,
) -> StepSpec {
    StepSpec {
        info: LessonStepInfo {
            id,
            title,
            kind: "sim",
            instruction,
            hint,
            quiz: None,
        },
        check: StepCheck::Sim(check),
    }
}

fn quiz_step(
    id: &'static str,
    title: &'static str,
    question: &'static str,
    options: &[&'static str],
    answer: usize,
    explanation: &'static str,
) -> StepSpec {
    StepSpec {
        info: LessonStepInfo {
            id,
            title,
            kind: "quiz",
            instruction: "完成小测验，检验刚才观察到的规律。",
            hint: "选出最符合物理规律的答案。",
            quiz: Some(QuizInfo {
                question,
                options: options.to_vec(),
            }),
        },
        check: StepCheck::Quiz { answer, explanation },
    }
}

fn lesson_specs() -> Vec<LessonSpec> {
    vec![
        LessonSpec {
            id: "inner-resistance",
            level: "basics",
            title: "内阻与极化：电压为什么先掉再回弹",
            tagline: "放电压降 + 静置回弹",
            goal: "观察负载接通瞬间的电压跌落，并验证静置后电压会因极化消散而回弹。",
            preset_id: "discharge",
            suggested_speed: 60.0,
            book_chapter: "course-03",
            minutes: 3,
            steps: vec![
                sim_step(
                    "discharge_load",
                    "观察下一步压降",
                    "保持 2 A 放电，观察端电压比开路电压低了一截。",
                    "端电压 = 开路电压 − I·R0 − 极化电压；负载接通后内阻压降立刻出现。",
                    SimCheck::LoadSag {
                        min_time_s: 15.0,
                        min_current_a: 1.5,
                        min_gap_v: 0.05,
                    },
                ),
                sim_step(
                    "discharge_rest",
                    "静置看回弹",
                    "在左侧「实时调节」把模式切到「静置」，等端电压向开路电压回弹。",
                    "电流归零后 R0 压降立即消失，RC 极化按 τ≈38 s 慢慢衰减。",
                    SimCheck::RestRecover { max_gap_v: 0.02 },
                ),
                quiz_step(
                    "inner-resistance-quiz",
                    "小测验：瞬时压降从哪来",
                    "刚接通负载的一瞬间，端电压为什么立刻掉一截？",
                    &[
                        "电量 SOC 在那一瞬间减少了",
                        "电流在电芯内阻 R0 上产生压降",
                        "电芯温度瞬间升高导致 OCV 下降",
                        "BMS 把电压读数改小了",
                    ],
                    1,
                    "端电压 = OCV − I·R0 − U_rc；接通瞬间 U_rc 还没建立，主要是 I·R0 让端电压立刻下降，而 SOC 几乎不变。",
                ),
            ],
        },
        LessonSpec {
            id: "high-rate-heat",
            level: "basics",
            title: "大电流与发热：温度为什么升高",
            tagline: "8 A 放电 + 温升观察",
            goal: "观察大电流下的电压骤降和焦耳发热，理解温度与电流的关系。",
            preset_id: "high_rate",
            suggested_speed: 60.0,
            book_chapter: "bms-30",
            minutes: 3,
            steps: vec![
                sim_step(
                    "high_rate_heat",
                    "观察大电流发热",
                    "让 8 A 大电流继续放电，等最高电芯温度升到 27.5 °C 以上。",
                    "发热功率 ≈ I²R0 + U_rc²/R1 + 可逆热；电流翻倍，焦耳热会变成 4 倍。",
                    SimCheck::HeatRise {
                        min_temp_c: 27.5,
                        min_current_a: 7.0,
                    },
                ),
                quiz_step(
                    "high-rate-heat-quiz",
                    "小测验：热量从哪里来",
                    "8 A 放电时，电芯温度升高的主要来源是什么？",
                    &[
                        "电量减少本身会放热",
                        "电流在 R0 和极化电阻上的焦耳热（以及少量可逆热）",
                        "BMS 运行 EKF 产生的热量",
                        "环境温度自动升高",
                    ],
                    1,
                    "发热 ≈ I²R0 + U_rc²/R1 + 可逆熵热；电流越大，焦耳热按 I² 增长，所以大电流升温很快。",
                ),
            ],
        },
        LessonSpec {
            id: "weak-cell",
            level: "basics",
            title: "木桶效应：最弱电芯先欠压",
            tagline: "串联电芯 + UVP 锁存",
            goal: "观察容量最小的电芯先触及 3.00 V，并理解为什么整包都会停止放电。",
            preset_id: "weak_cell",
            suggested_speed: 240.0,
            book_chapter: "course-15",
            minutes: 4,
            steps: vec![
                sim_step(
                    "weak_cell_uvp",
                    "看谁先到 3.00 V",
                    "保持放电，直到 3 号电芯触发欠压保护（UVP）并锁存。",
                    "3 号电芯容量只有 1.3 Ah、起始电量更低；串联电路里最弱的一节先到线，保护会断开整包。",
                    SimCheck::Fault("UVP"),
                ),
                quiz_step(
                    "weak-cell-quiz",
                    "小测验：木桶效应",
                    "为什么 1、2、4 号电芯还有电，整包却不能继续放电？",
                    &[
                        "BMS 把其他电芯的电量清零了",
                        "3 号电芯先到 3.00 V 欠压线，UVP 锁存并断开整包开关",
                        "其他三节电芯其实已经没电了",
                        "开关被大电流烧坏了",
                    ],
                    1,
                    "串联电流相同，最弱/最低的一节先碰到 3.00 V；UVP 锁存后断开串联回路，其他电芯有电也用不上——这就是木桶效应。",
                ),
            ],
        },
        LessonSpec {
            id: "short-protection",
            level: "basics",
            title: "短路保护：SCD 为什么不等待",
            tagline: "外部短路 + 瞬时切断",
            goal: "观察短路瞬间的电流冲击，理解 OCP 去抖与 SCD 立即锁存的区别。",
            preset_id: "short",
            suggested_speed: 1.0,
            book_chapter: "course-09",
            minutes: 2,
            steps: vec![
                sim_step(
                    "short_scd",
                    "看短路保护动作",
                    "运行外部短路保护预置，等 SCD 锁存并自动暂停。",
                    "预置会在约 1.5 秒仿真时间自动短路；SCD 只要检测到电流超过 25 A 就立即动作，不做 0.2 s 去抖。",
                    SimCheck::Fault("SCD"),
                ),
                quiz_step(
                    "short-protection-quiz",
                    "小测验：SCD 与 OCP",
                    "短路保护 SCD 为什么不像 OCP 那样等待 0.2 秒去抖？",
                    &[
                        "因为短路电流极大，必须立即切断",
                        "因为去抖只用于温度保护",
                        "因为短路不会发热",
                        "因为 SCD 只在充电时工作",
                    ],
                    0,
                    "SCD 门限是 25 A，短路电流可达上百安，等待 0.2 秒就可能造成危险；所以 SCD 检测到超过 25 A 立即锁存并断开。OCP 是 10 A / 0.2 秒的过流保护。",
                ),
            ],
        },
        LessonSpec {
            id: "cc-cv",
            level: "basics",
            title: "CC-CV 充电：为什么后期电流变小",
            tagline: "恒流转恒压 + 防过充",
            goal: "观察充电中电压接近 4.17 V 后电流自动收小，理解恒压阶段的防过充作用。",
            preset_id: "charge",
            suggested_speed: 240.0,
            book_chapter: "course-13",
            minutes: 4,
            steps: vec![
                sim_step(
                    "charge_cv",
                    "观察恒压阶段",
                    "保持 CC-CV 充电，等电压接近 4.17 V 后电流自动降到 1 A 以下。",
                    "先恒流 2 A 充电；电压接近 4.17 V 时自动转恒压，电流越来越小，避免硬冲到 4.20 V 过压线。",
                    SimCheck::ChargeCv {
                        max_charge_current_a: 1.0,
                        min_cell_v: 4.10,
                    },
                ),
                quiz_step(
                    "cc-cv-quiz",
                    "小测验：恒压阶段的意义",
                    "CC-CV 充电进入恒压阶段后，电流为什么会越来越小？",
                    &[
                        "为了把电量降下来",
                        "电芯内阻突然变大",
                        "电压接近 4.17 V 上限，继续大电流会超过 4.20 V，所以要收小电流防过充",
                        "BMS 停止了所有保护",
                    ],
                    2,
                    "恒压阶段把最高电芯电压限制在约 4.17 V；随着 SOC 上升，OCV 接近限值，能充进去的电流自然越来越小，最后接近 0，避免触发 4.20 V OVP。",
                ),
            ],
        },
        LessonSpec {
            id: "cold-ekf",
            level: "advanced",
            title: "低温与 EKF：为什么 BMS 会低估电量",
            tagline: "1 °C 放电 + 模型失配",
            goal: "在 1 °C 环境放电，观察端电压下降和 BMS 估算 SOC 的偏差，理解 EKF 为什么会被低温“骗到”。",
            preset_id: "cold",
            suggested_speed: 240.0,
            book_chapter: "bms-01",
            minutes: 4,
            steps: vec![
                sim_step(
                    "cold_ekf",
                    "观察低温估算偏差",
                    "保持 1 °C 环境放电，等放电超过 3 分钟后观察 BMS 估算与真实 SOC 的差。",
                    "电芯在低温下内阻更大、端电压掉得更深；EKF 仍按 25 °C 的模型解释压降，就会把电压偏低误判成 SOC 更低。",
                    SimCheck::ColdEkf {
                        min_time_s: 180.0,
                        min_abs_soc_error: 0.03,
                    },
                ),
                quiz_step(
                    "cold-ekf-quiz",
                    "小测验：EKF 为什么估低",
                    "为什么低温下 BMS 估算的 SOC 会偏低？",
                    &[
                        "电池在低温下真的多流出了很多电",
                        "低温内阻更大，电压掉得更深，EKF 把它当成 SOC 更低",
                        "电流传感器在低温下断开了",
                        "EKF 不读取电流，只读取温度",
                    ],
                    1,
                    "EKF 用“电压 → OCV → SOC”做校正；低温下实际 R0 比模型大，额外压降被 EKF 误认为 OCV 更低，于是估算出的 SOC 比真实值偏低。",
                ),
            ],
        },
        LessonSpec {
            id: "thermal-ot",
            level: "advanced",
            title: "高温大电流：把温度推到保护线",
            tagline: "40 °C 环境 + OT 锁存",
            goal: "把环境温度升到 40 °C 并保持 8 A 放电，观察过温保护（OT）如何锁存并断开开关。",
            preset_id: "high_rate",
            suggested_speed: 10.0,
            book_chapter: "bms-30",
            minutes: 3,
            steps: vec![
                sim_step(
                    "thermal_ot",
                    "制造过温保护",
                    "在左侧把环境温度滑到 40 °C，保持 8 A 放电（可再把速度调到 240×），直到触发过温保护（OT）并自动暂停。",
                    "环境温度越高，电芯向环境散热越慢；焦耳热让结温更快越过 45 °C，OT 去抖 0.2 s 后锁存。",
                    SimCheck::FaultWithAmbient {
                        code: "OT",
                        min_ambient_c: 39.0,
                    },
                ),
                quiz_step(
                    "thermal-ot-quiz",
                    "小测验：高温为什么更危险",
                    "为什么把环境温度升到 40 °C 后，8 A 放电更容易触发过温保护？",
                    &[
                        "环境温度不参与电芯热平衡",
                        "电芯向环境散热变慢，焦耳热让温度更快越过 45 °C",
                        "电流会自动变小到 2 A",
                        "温度保护只在充电时生效",
                    ],
                    1,
                    "散热功率 ≈ (T − 环境温度)/R_th；环境温度越高，温差越小、散热越慢，而发热仍按 I²R 产生，所以温度更快越过 45 °C 并锁存 OT。",
                ),
            ],
        },
        LessonSpec {
            id: "latched-recovery",
            level: "advanced",
            title: "锁存与回弹：电压回升了为什么还不恢复",
            tagline: "UVP 锁存 + 端电压回升",
            goal: "先让弱电芯触发 UVP，再观察开关断开后电压回升，理解“锁存”与“去抖”的区别。",
            preset_id: "weak_cell",
            suggested_speed: 240.0,
            book_chapter: "course-15",
            minutes: 4,
            steps: vec![
                sim_step(
                    "latched_recovery",
                    "看锁存后的电压回升",
                    "保持放电直到 UVP 锁存，然后继续观察：开关断开后最低电芯电压会回升到 3.00 V 以上。",
                    "UVP 动作后开关实际断开需要约 30 ms；电流归零后 R0 压降消失，端电压会回升，但故障位已经锁存，必须重新开始。",
                    SimCheck::LatchedRecovered {
                        code: "UVP",
                        min_cell_v: 3.0,
                    },
                ),
                quiz_step(
                    "latched-recovery-quiz",
                    "小测验：锁存是什么意思",
                    "UVP 锁存后开关断开，端电压回升到 3.00 V 以上，为什么不能继续放电？",
                    &[
                        "保护故障已经锁存，必须复位；电压回升只是极化消散",
                        "BMS 会等待 10 分钟后自动恢复",
                        "回升后开关会自动接通",
                        "电压回升说明读数无效",
                    ],
                    0,
                    "去抖计时在保护动作前决定“是否动作”；一旦故障锁存，开关命令保持断开，即使端电压因电流归零而回升，也不会自动复位。",
                ),
            ],
        },
        LessonSpec {
            id: "diagnose-ovp",
            level: "advanced",
            title: "诊断实战：采样偏置造成的误报",
            tagline: "故障注入 + DTC + 冻结帧",
            goal: "注入 3 号电芯电压采样偏置，复现一次 OVP 误报，并用冻结帧分辨真实值与采样值。",
            preset_id: "discharge",
            suggested_speed: 60.0,
            book_chapter: "course-08",
            minutes: 4,
            steps: vec![
                sim_step(
                    "diagnose_ovp_bias",
                    "复现一次 OVP 误报",
                    "保持 2 A 放电，在下方「故障注入与诊断台」把 3 号电芯电压采样偏置滑到 +0.30 V 以上，直到 OVP 锁存。",
                    "真实电芯电压约 3.9 V；给 3 号电芯叠加 +0.34 V 采样偏置后，BMS 会看到超过 4.20 V，并在去抖 0.2 s 后锁存 OVP。",
                    SimCheck::FalseOvpFromBias {
                        min_voltage_bias_v: 0.30,
                    },
                ),
                quiz_step(
                    "diagnose-ovp-quiz",
                    "小测验：真实还是采样",
                    "DTC 报 OVP，但冻结帧里真实电芯最高只有约 3.9 V，说明了什么？",
                    &[
                        "真实电芯确实过压了",
                        "3 号电芯电压采样偏置让 BMS 看到虚高电压，真实电芯仍在安全范围",
                        "开关粘连导致误报",
                        "EKF 算错了 SOC 才报 OVP",
                    ],
                    1,
                    "保护逻辑只相信采样值：3 号电芯叠加正偏置后 measured_cells_v 超过 4.20 V，BMS 正确执行 OVP；冻结帧里的真实/采样两组电压帮助诊断出这是采样链路故障。",
                ),
            ],
        },
        LessonSpec {
            id: "safe-derate",
            level: "challenge",
            title: "综合挑战：40 °C 下的安全高倍率",
            tagline: "降流 + 热约束 + 保护边界",
            goal: "在 40 °C 环境下把电流降到安全范围，让高倍率预置安全放电到 SOC 40% 以下且全程不触发保护。",
            preset_id: "high_rate",
            suggested_speed: 10.0,
            book_chapter: "bms-30",
            minutes: 5,
            steps: vec![
                sim_step(
                    "safe_derate",
                    "在约束内完成放电",
                    "先暂停或趁早把环境温度调到 40 °C、把设定电流降到 2.2 A 以下，再把速度调到 240× 继续放电到真实 SOC 低于 40%，全程不触发保护。",
                    "发热大约按 I² 增长：8 A 在 40 °C 下很快越过 45 °C；2 A 时发热和散热能平衡在过温线以下，可以安全走到目标 SOC。",
                    SimCheck::SafeDerate {
                        max_current_a: 2.2,
                        min_ambient_c: 39.0,
                        max_soc: 0.40,
                    },
                ),
                quiz_step(
                    "safe-derate-quiz",
                    "小测验：降流的安全权衡",
                    "在 40 °C 环境要把 8 A 放电改小到约 2 A，主要原因是什么？",
                    &[
                        "发热按 I² 增长，降低电流能显著减少发热，避免越过 45 °C 过温线",
                        "降低电流能提高 SOC",
                        "环境温度不会影响散热",
                        "电流越小越容易触发 SCD",
                    ],
                    0,
                    "焦耳热 I²R 对电流非常敏感；在高温环境下先降流，让发热不超过散热能力，才能在不触发 OT 的前提下完成放电目标。",
                ),
            ],
        },
    ]
}

fn public_lesson(lesson: &LessonSpec) -> LessonInfo {
    LessonInfo {
        id: lesson.id,
        level: lesson.level,
        title: lesson.title,
        tagline: lesson.tagline,
        goal: lesson.goal,
        preset_id: lesson.preset_id,
        suggested_speed: lesson.suggested_speed,
        book_chapter: lesson.book_chapter,
        minutes: lesson.minutes,
        steps: lesson.steps.iter().map(|step| step.info.clone()).collect(),
    }
}

fn evaluate_sim_check(check: SimCheck, frame: &PhysicsFrame) -> (bool, String) {
    let cell_min = frame
        .cell_true_v
        .iter()
        .copied()
        .fold(f64::INFINITY, f64::min);
    let cell_max = frame
        .cell_true_v
        .iter()
        .copied()
        .fold(f64::NEG_INFINITY, f64::max);
    let measured_cell_max = frame
        .cell_meas_v
        .iter()
        .copied()
        .fold(f64::NEG_INFINITY, f64::max);
    match check {
        SimCheck::LoadSag {
            min_time_s,
            min_current_a,
            min_gap_v,
        } => {
            let gap = frame.pack_ocv_v - frame.pack_v;
            if frame.time_s < min_time_s {
                (
                    false,
                    format!(
                        "让 2 A 放电再跑一会儿：当前 t = {:.1} s，至少观察到 {:.0} s。",
                        frame.time_s, min_time_s
                    ),
                )
            } else if !frame.switch_closed {
                (
                    false,
                    "开关断开了：点「重新开始」恢复放电后再观察。".into(),
                )
            } else if frame.current_a < min_current_a {
                (
                    false,
                    format!(
                        "当前电流 {:.2} A；保持 2 A 放电才能看清内阻压降。",
                        frame.current_a
                    ),
                )
            } else if gap < min_gap_v {
                (
                    false,
                    format!(
                        "当前端电压比开路低 {:.3} V，还不到 {:.2} V，再运行几秒。",
                        gap, min_gap_v
                    ),
                )
            } else {
                (
                    true,
                    format!(
                        "端电压比开路低 {:.3} V，已经能看到内阻和极化压降。",
                        gap
                    ),
                )
            }
        }
        SimCheck::RestRecover { max_gap_v } => {
            let gap = frame.pack_ocv_v - frame.pack_v;
            if frame.controls.mode != "rest" {
                (
                    false,
                    "在左侧「实时调节」把模式切到「静置」，让极化电压慢慢衰减。".into(),
                )
            } else if !frame.switch_closed {
                (
                    false,
                    "开关已断开，无法观察回弹：点「重新开始」后重做本课。".into(),
                )
            } else if frame.current_a.abs() > 0.01 {
                (
                    false,
                    format!("静置后电流还剩 {:.2} A，等电流稳定到 0。", frame.current_a),
                )
            } else if gap > max_gap_v {
                (
                    false,
                    format!(
                        "继续等一会儿：端电压还比开路低 {:.3} V，需要小于 {:.2} V（约 1–2 秒）。",
                        gap, max_gap_v
                    ),
                )
            } else {
                (
                    true,
                    format!("静置后极化消散，端电压回到离开路仅 {:.3} V。", gap),
                )
            }
        }
        SimCheck::HeatRise {
            min_temp_c,
            min_current_a,
        } => {
            if !frame.switch_closed {
                (
                    false,
                    "开关断开了：点「重新开始」后重做本课。".into(),
                )
            } else if frame.current_a < min_current_a {
                (
                    false,
                    format!(
                        "当前电流 {:.2} A；需要 7 A 以上的大电流放电。",
                        frame.current_a
                    ),
                )
            } else if frame.temp_max_c >= min_temp_c {
                (
                    true,
                    format!(
                        "最高温度已升到 {:.1} °C，大电流发热很明显。",
                        frame.temp_max_c
                    ),
                )
            } else {
                (
                    false,
                    format!(
                        "继续大电流放电：当前最高温度 {:.1} °C，需要达到 {:.1} °C。",
                        frame.temp_max_c, min_temp_c
                    ),
                )
            }
        }
        SimCheck::Fault(code) => {
            let hit = frame.faults.iter().any(|fault| fault == code);
            if hit {
                (
                    true,
                    format!("已检测到 {} 保护锁存：{}。", code, frame.bms_state_name),
                )
            } else if !frame.switch_closed {
                (
                    false,
                    "开关已断开但没有检测到目标保护：点「重新开始」重试。".into(),
                )
            } else if code == "UVP" {
                (
                    false,
                    format!(
                        "继续放电：当前最低电芯 {:.3} V，等它连续 0.2 s 低于 3.00 V。",
                        cell_min
                    ),
                )
            } else if code == "SCD" {
                (
                    false,
                    format!(
                        "等待短路发生：当前电流 {:.2} A，短路后电流会超过 25 A。",
                        frame.current_a
                    ),
                )
            } else {
                (false, format!("继续运行，等待 {} 保护动作。", code))
            }
        }
        SimCheck::ChargeCv {
            max_charge_current_a,
            min_cell_v,
        } => {
            let charging =
                frame.controls.mode == "charge" && frame.switch_closed && frame.faults.is_empty();
            let abs_i = frame.current_a.abs();
            if !charging {
                (
                    false,
                    "请保持「充电」模式且开关接通，再继续观察恒压阶段。".into(),
                )
            } else if cell_max < min_cell_v {
                (
                    false,
                    format!(
                        "继续恒流充电：当前最高电芯 {:.3} V，还不到 {:.2} V。",
                        cell_max, min_cell_v
                    ),
                )
            } else if abs_i >= max_charge_current_a {
                (
                    false,
                    format!(
                        "电压已接近 4.17 V，继续等电流从 {:.2} A 收小到 1 A 以下。",
                        abs_i
                    ),
                )
            } else {
                (
                    true,
                    format!(
                        "已进入恒压阶段：最高电芯 {:.3} V，充电电流已收小到 {:.2} A。",
                        cell_max, abs_i
                    ),
                )
            }
        }
        SimCheck::ColdEkf {
            min_time_s,
            min_abs_soc_error,
        } => {
            let error = frame.soc_est - frame.soc_true;
            let discharging =
                frame.controls.mode == "discharge" && frame.switch_closed && frame.faults.is_empty();
            if !discharging {
                (
                    false,
                    "保持「放电」模式且开关接通，再观察低温下的估算误差。".into(),
                )
            } else if frame.time_s < min_time_s {
                (
                    false,
                    format!(
                        "继续在低温下放电：当前 t = {:.1} s，至少观察到 {:.0} s。",
                        frame.time_s, min_time_s
                    ),
                )
            } else if error.abs() < min_abs_soc_error {
                (
                    false,
                    format!(
                        "当前 EKF 误差 {:+.2}%（真实 {:.2}%、估算 {:.2}%），继续放电等误差超过 {:.1}%。",
                        error * 100.0,
                        frame.soc_true * 100.0,
                        frame.soc_est * 100.0,
                        min_abs_soc_error * 100.0
                    ),
                )
            } else {
                (
                    true,
                    format!(
                        "低温下 EKF 误差达到 {:+.2}%：真实 {:.2}%、估算 {:.2}%；模型把额外压降误判为 SOC 更低。",
                        error * 100.0,
                        frame.soc_true * 100.0,
                        frame.soc_est * 100.0
                    ),
                )
            }
        }
        SimCheck::FaultWithAmbient {
            code,
            min_ambient_c,
        } => {
            let hit = frame.faults.iter().any(|fault| fault == code);
            let ambient = frame.controls.ambient_c;
            if hit && ambient >= min_ambient_c - 0.01 {
                (
                    true,
                    format!(
                        "环境 {:.0} °C 下已检测到 {} 保护锁存：{}。",
                        ambient, code, frame.bms_state_name
                    ),
                )
            } else if hit {
                (
                    false,
                    format!(
                        "已经触发 {}，但当前环境温度 {:.0} °C 还不够高；把环境温度调到 {:.0} °C 以上后重做本课。",
                        code, ambient, min_ambient_c
                    ),
                )
            } else if ambient < min_ambient_c - 0.01 {
                (
                    false,
                    format!(
                        "先把左侧环境温度滑到 {:.0} °C 以上（当前 {:.1} °C），再保持 8 A 放电。",
                        min_ambient_c, ambient
                    ),
                )
            } else if !frame.switch_closed {
                (
                    false,
                    "开关断开了：点「重新开始」或「重做本课」后重试。".into(),
                )
            } else {
                (
                    false,
                    format!(
                        "环境 {:.1} °C 已就绪：保持 8 A 放电，当前最高温度 {:.1} °C，等待温度超过 45 °C 触发 OT。",
                        ambient, frame.temp_max_c
                    ),
                )
            }
        }
        SimCheck::LatchedRecovered {
            code,
            min_cell_v,
        } => {
            let hit = frame.faults.iter().any(|fault| fault == code);
            if !hit {
                (
                    false,
                    format!(
                        "先运行到 {} 保护锁存（当前最低电芯 {:.3} V）。",
                        code, cell_min
                    ),
                )
            } else if frame.switch_closed {
                (
                    false,
                    "保护已触发，开关还在 30 ms 动作延迟内；继续运行等开关实际断开。".into(),
                )
            } else if cell_min < min_cell_v {
                (
                    false,
                    format!(
                        "开关已断开；等端电压回升到 {:.2} V 以上（当前最低 {:.3} V）。",
                        min_cell_v, cell_min
                    ),
                )
            } else {
                (
                    true,
                    format!(
                        "{} 仍锁存，但开关断开后最低电芯电压已回升到 {:.3} V：锁存不会自动恢复。",
                        code, cell_min
                    ),
                )
            }
        }
        SimCheck::SafeDerate {
            max_current_a,
            min_ambient_c,
            max_soc,
        } => {
            let current = frame.controls.current_a;
            let ambient = frame.controls.ambient_c;
            if frame.controls.mode != "discharge" {
                (
                    false,
                    "请保持「放电」模式，在约束内放电到目标 SOC。".into(),
                )
            } else if ambient < min_ambient_c - 0.01 {
                (
                    false,
                    format!(
                        "先把环境温度滑到 {:.0} °C 以上（当前 {:.1} °C）。",
                        min_ambient_c, ambient
                    ),
                )
            } else if current > max_current_a + 0.001 {
                (
                    false,
                    format!(
                        "当前设定电流 {:.1} A 太高；把电流降到 {:.1} A 以下，避免高温下触发 OT（当前最高温度 {:.1} °C）。",
                        current, max_current_a, frame.temp_max_c
                    ),
                )
            } else if !frame.faults.is_empty() {
                (
                    false,
                    format!(
                        "已经触发保护（{}）：点「重新开始」或「重做本课」后按低电流重试。",
                        frame.faults.join("、")
                    ),
                )
            } else if !frame.switch_closed {
                (
                    false,
                    "开关断开了：点「重新开始」后重试本课。".into(),
                )
            } else if frame.soc_true > max_soc {
                (
                    false,
                    format!(
                        "条件合格：保持 {:.1} A 在 {:.0} °C 下放电，等 SOC 从 {:.1}% 降到 {:.0}% 以下（当前最高温度 {:.1} °C）。",
                        current,
                        ambient,
                        frame.soc_true * 100.0,
                        max_soc * 100.0,
                        frame.temp_max_c
                    ),
                )
            } else {
                (
                    true,
                    format!(
                        "挑战完成：{:.1} A、{:.0} °C 环境下安全放电到 SOC {:.1}%，没有触发任何保护。",
                        current,
                        ambient,
                        frame.soc_true * 100.0
                    ),
                )
            }
        }
        SimCheck::FalseOvpFromBias {
            min_voltage_bias_v,
        } => {
            let ovp = frame.faults.iter().any(|fault| fault == "OVP");
            let bias = frame.injections.voltage_sensor_bias_v;
            if ovp && bias >= min_voltage_bias_v && cell_max < 4.15 {
                (
                    true,
                    format!(
                        "已复现采样偏置误报：3 号电芯偏置 {:+.2} V 触发 OVP，但真实最高电芯只有 {:.3} V。",
                        bias, cell_max
                    ),
                )
            } else if ovp {
                (
                    false,
                    format!(
                        "已经触发 OVP，但条件不符：当前3号电芯偏置 {:+.2} V、真实最高电芯 {:.3} V；需要偏置 ≥ {:.2} V 且真实电芯仍在安全范围，请重做本课。",
                        bias, cell_max, min_voltage_bias_v
                    ),
                )
            } else if bias < min_voltage_bias_v {
                (
                    false,
                    format!(
                        "在下方「故障注入与诊断台」把 3 号电芯电压采样偏置滑到 +{:.2} V 以上（当前 {:+.2} V）。",
                        min_voltage_bias_v, bias
                    ),
                )
            } else if !frame.switch_closed {
                (
                    false,
                    "开关断开了：点「重新开始」或「重做本课」后重试。".into(),
                )
            } else {
                (
                    false,
                    format!(
                        "偏置已加，等待 OVP 去抖 0.2 s：真实最高 {:.3} V，采样最高 {:.3} V。",
                        cell_max, measured_cell_max
                    ),
                )
            }
        }
    }
}

fn progress_path(app: &AppHandle) -> Option<PathBuf> {
    app.path()
        .app_data_dir()
        .ok()
        .map(|dir| dir.join("learning-progress.json"))
}

fn encode_progress(progress: &ProgressMap) -> Option<String> {
    serde_json::to_string_pretty(progress).ok()
}

fn decode_progress(raw: &str) -> ProgressMap {
    serde_json::from_str(raw).unwrap_or_default()
}

fn load_progress(app: &AppHandle) -> ProgressMap {
    progress_path(app)
        .and_then(|path| fs::read_to_string(path).ok())
        .map(|raw| decode_progress(&raw))
        .unwrap_or_default()
}

fn save_progress(app: &AppHandle, progress: &ProgressMap) {
    let Some(path) = progress_path(app) else {
        return;
    };
    if let Some(parent) = path.parent() {
        let _ = fs::create_dir_all(parent);
    }
    if let Some(payload) = encode_progress(progress) {
        let _ = fs::write(path, payload);
    }
}

impl LearningState {
    fn lock(&self) -> Result<std::sync::MutexGuard<'_, LearningInner>, String> {
        self.inner
            .lock()
            .map_err(|_| "学习进度状态锁失败".to_string())
    }

    fn ensure_loaded(&self, app: &AppHandle) -> Result<ProgressMap, String> {
        let mut guard = self.lock()?;
        if !guard.loaded {
            guard.completed = load_progress(app);
            guard.loaded = true;
        }
        Ok(guard.completed.clone())
    }

    fn with_progress<T>(
        &self,
        app: &AppHandle,
        f: impl FnOnce(&mut ProgressMap) -> Result<T, String>,
    ) -> Result<T, String> {
        let mut guard = self.lock()?;
        if !guard.loaded {
            guard.completed = load_progress(app);
            guard.loaded = true;
        }
        let output = f(&mut guard.completed)?;
        save_progress(app, &guard.completed);
        Ok(output)
    }

    pub fn overview(&self, app: &AppHandle) -> Result<LearningOverview, String> {
        let specs = lesson_specs();
        let completed = self.ensure_loaded(app)?;
        let mut progress = Vec::new();
        let mut completed_lessons = 0usize;
        for lesson in &specs {
            let set = completed.get(lesson.id).cloned().unwrap_or_default();
            let completed_step_ids: Vec<String> = lesson
                .steps
                .iter()
                .filter(|step| set.contains(step.info.id))
                .map(|step| step.info.id.to_string())
                .collect();
            let done = lesson.steps.iter().all(|step| set.contains(step.info.id));
            if done {
                completed_lessons += 1;
            }
            progress.push(LessonProgressInfo {
                lesson_id: lesson.id.to_string(),
                completed_step_ids,
                completed: done,
            });
        }
        Ok(LearningOverview {
            lessons: specs.iter().map(public_lesson).collect(),
            progress,
            completed_lessons,
            total_lessons: specs.len(),
        })
    }

    pub fn check_step(
        &self,
        app: &AppHandle,
        frame: &PhysicsFrame,
        lesson_id: &str,
        step_id: &str,
    ) -> Result<LearningCheckResult, String> {
        let specs = lesson_specs();
        let lesson = specs
            .iter()
            .find(|lesson| lesson.id == lesson_id)
            .ok_or_else(|| format!("未知课程：{lesson_id}"))?;
        let step = lesson
            .steps
            .iter()
            .find(|step| step.info.id == step_id)
            .ok_or_else(|| format!("未知步骤：{step_id}"))?;
        let check = match step.check {
            StepCheck::Sim(check) => check,
            StepCheck::Quiz { .. } => return Err("该步骤是小测验，请提交答案。".into()),
        };
        let (passed, message) = evaluate_sim_check(check, frame);
        self.with_progress(app, |progress| {
            if passed {
                progress
                    .entry(lesson.id.to_string())
                    .or_default()
                    .insert(step.info.id.to_string());
            }
            let done = progress.get(lesson.id);
            let completed_step_ids: Vec<String> = lesson
                .steps
                .iter()
                .filter(|item| done.map(|set| set.contains(item.info.id)).unwrap_or(false))
                .map(|item| item.info.id.to_string())
                .collect();
            let lesson_complete = lesson
                .steps
                .iter()
                .all(|item| done.map(|set| set.contains(item.info.id)).unwrap_or(false));
            Ok(LearningCheckResult {
                passed,
                message,
                lesson_complete,
                completed_step_ids,
            })
        })
    }

    pub fn answer_quiz(
        &self,
        app: &AppHandle,
        lesson_id: &str,
        step_id: &str,
        option_index: usize,
    ) -> Result<QuizResult, String> {
        let specs = lesson_specs();
        let lesson = specs
            .iter()
            .find(|lesson| lesson.id == lesson_id)
            .ok_or_else(|| format!("未知课程：{lesson_id}"))?;
        let step = lesson
            .steps
            .iter()
            .find(|step| step.info.id == step_id)
            .ok_or_else(|| format!("未知步骤：{step_id}"))?;
        let (answer, explanation) = match step.check {
            StepCheck::Quiz { answer, explanation } => (answer, explanation),
            StepCheck::Sim(_) => return Err("该步骤是实验观察，不需要提交答案。".into()),
        };
        let option_count = step
            .info
            .quiz
            .as_ref()
            .map(|quiz| quiz.options.len())
            .unwrap_or(0);
        if option_index >= option_count {
            return Err("选项编号无效。".into());
        }
        let correct = option_index == answer;
        self.with_progress(app, |progress| {
            if correct {
                progress
                    .entry(lesson.id.to_string())
                    .or_default()
                    .insert(step.info.id.to_string());
            }
            let done = progress.get(lesson.id);
            let completed_step_ids: Vec<String> = lesson
                .steps
                .iter()
                .filter(|item| done.map(|set| set.contains(item.info.id)).unwrap_or(false))
                .map(|item| item.info.id.to_string())
                .collect();
            let lesson_complete = lesson
                .steps
                .iter()
                .all(|item| done.map(|set| set.contains(item.info.id)).unwrap_or(false));
            Ok(QuizResult {
                correct,
                explanation,
                lesson_complete,
                completed_step_ids,
            })
        })
    }

    pub fn restart_lesson(&self, app: &AppHandle, lesson_id: &str) -> Result<Vec<String>, String> {
        if !lesson_specs().iter().any(|lesson| lesson.id == lesson_id) {
            return Err(format!("未知课程：{lesson_id}"));
        }
        self.with_progress(app, |progress| {
            progress.remove(lesson_id);
            Ok(Vec::new())
        })
    }
}

#[cfg(test)]
mod tests {
  use super::*;
  use crate::physics::PhysicsSim;

    fn run_until(
        sim: &mut PhysicsSim,
        speed: f64,
        check: SimCheck,
        limit: usize,
    ) -> (bool, PhysicsFrame, String) {
        let mut frame = sim.frame();
        let mut message = String::new();
        for _ in 0..limit {
            frame = sim.step(0.05, speed).unwrap();
            let (passed, text) = evaluate_sim_check(check, &frame);
            message = text;
            if passed {
                return (true, frame, message);
            }
        }
        (false, frame, message)
    }

    #[test]
    fn lessons_are_well_formed_and_hide_answers() {
        let specs = lesson_specs();
        assert_eq!(specs.len(), 10);
        let mut lesson_ids = BTreeSet::new();
        let mut levels: BTreeMap<&str, usize> = BTreeMap::new();
        for lesson in &specs {
            assert!(lesson_ids.insert(lesson.id), "duplicate lesson {}", lesson.id);
            assert!(
                matches!(lesson.level, "basics" | "advanced" | "challenge"),
                "unknown level {} on {}",
                lesson.level,
                lesson.id
            );
            *levels.entry(lesson.level).or_insert(0) += 1;
            assert!(PhysicsSim::from_preset(lesson.preset_id).is_ok(), "preset {}", lesson.preset_id);
            assert!(crate::library::library_chapter(lesson.book_chapter).is_ok(), "book {}", lesson.book_chapter);
            assert!(lesson.steps.iter().any(|step| matches!(step.check, StepCheck::Sim(_))));
            assert!(lesson.steps.iter().any(|step| matches!(step.check, StepCheck::Quiz { .. })));
            let mut step_ids = BTreeSet::new();
            for step in &lesson.steps {
                assert!(step_ids.insert(step.info.id), "duplicate step {}", step.info.id);
                match step.check {
                    StepCheck::Sim(_) => assert!(step.info.quiz.is_none()),
                    StepCheck::Quiz { answer, .. } => {
                        let quiz = step.info.quiz.as_ref().expect("quiz payload");
                        assert!(quiz.options.len() >= 2);
                        assert!(answer < quiz.options.len());
                    }
                }
            }
            let json = serde_json::to_string(&public_lesson(lesson)).unwrap();
            assert!(!json.contains("\"answer\""), "answer leaked in {}", lesson.id);
            assert!(!json.contains("\"explanation\""), "explanation leaked in {}", lesson.id);
        }
        assert_eq!(levels.get("basics"), Some(&5));
        assert_eq!(levels.get("advanced"), Some(&4));
        assert_eq!(levels.get("challenge"), Some(&1));
    }

    #[test]
    fn inner_resistance_checks_pass_on_real_simulation() {
        let mut sim = PhysicsSim::from_preset("discharge").unwrap();
        let load = SimCheck::LoadSag {
            min_time_s: 15.0,
            min_current_a: 1.5,
            min_gap_v: 0.05,
        };
        let initial = sim.frame();
        assert!(!evaluate_sim_check(load, &initial).0);
        let (passed, _, _) = run_until(&mut sim, 60.0, load, 20);
        assert!(passed, "load sag check should pass");

        sim.set_controls("rest", 2.0, 25.0).unwrap();
        let rest = SimCheck::RestRecover { max_gap_v: 0.02 };
        let first = sim.step(0.05, 60.0).unwrap();
        assert!(!evaluate_sim_check(rest, &first).0, "rest should start with remaining pole gap");
        let (passed, _, _) = run_until(&mut sim, 60.0, rest, 200);
        assert!(passed, "rest recovery check should pass");
    }

    #[test]
    fn heat_uvp_scd_and_charge_checks_pass_on_real_simulation() {
        let mut hot = PhysicsSim::from_preset("high_rate").unwrap();
        let heat = SimCheck::HeatRise {
            min_temp_c: 27.5,
            min_current_a: 7.0,
        };
        assert!(run_until(&mut hot, 60.0, heat, 100).0, "heat check");

        let mut weak = PhysicsSim::from_preset("weak_cell").unwrap();
        let uvp = SimCheck::Fault("UVP");
        assert!(run_until(&mut weak, 240.0, uvp, 200).0, "UVP check");

        let mut short = PhysicsSim::from_preset("short").unwrap();
        let scd = SimCheck::Fault("SCD");
        assert!(run_until(&mut short, 1.0, scd, 120).0, "SCD check");

        let mut charge = PhysicsSim::from_preset("charge").unwrap();
        let cv = SimCheck::ChargeCv {
            max_charge_current_a: 1.0,
            min_cell_v: 4.10,
        };
        assert!(run_until(&mut charge, 240.0, cv, 300).0, "CC-CV check");
    }

    #[test]
    fn advanced_checks_pass_on_real_simulation() {
        let mut cold = PhysicsSim::from_preset("cold").unwrap();
        let cold_check = SimCheck::ColdEkf {
            min_time_s: 180.0,
            min_abs_soc_error: 0.03,
        };
        assert!(run_until(&mut cold, 240.0, cold_check, 100).0, "cold EKF check");

        let mut hot = PhysicsSim::from_preset("high_rate").unwrap();
        let hot_check = SimCheck::FaultWithAmbient {
            code: "OT",
            min_ambient_c: 39.0,
        };
        assert!(!evaluate_sim_check(hot_check, &hot.frame()).0);
        hot.set_controls("discharge", 8.0, 40.0).unwrap();
        let (passed, frame, _) = run_until(&mut hot, 60.0, hot_check, 200);
        assert!(passed, "ambient-qualified OT check");
        assert!(frame.faults.iter().any(|fault| fault == "OT"));

        let mut weak = PhysicsSim::from_preset("weak_cell").unwrap();
        let latched = SimCheck::LatchedRecovered {
            code: "UVP",
            min_cell_v: 3.0,
        };
        let (passed, frame, _) = run_until(&mut weak, 240.0, latched, 260);
        assert!(passed, "latched recovery check");
        assert!(frame.faults.iter().any(|fault| fault == "UVP"));
        assert!(!frame.switch_closed);

        let mut safe = PhysicsSim::from_preset("high_rate").unwrap();
        let challenge = SimCheck::SafeDerate {
            max_current_a: 2.2,
            min_ambient_c: 39.0,
            max_soc: 0.40,
        };
        assert!(!evaluate_sim_check(challenge, &safe.frame()).0);
        safe.set_controls("discharge", 2.0, 40.0).unwrap();
        let (passed, frame, message) = run_until(&mut safe, 240.0, challenge, 300);
        assert!(passed, "safe derate check: {message}");
        assert!(frame.faults.is_empty(), "safe path tripped: {:?}", frame.faults);
        assert!(frame.soc_true <= 0.40);

        let mut diag = PhysicsSim::from_preset("discharge").unwrap();
        let false_ovp = SimCheck::FalseOvpFromBias {
            min_voltage_bias_v: 0.30,
        };
        assert!(!evaluate_sim_check(false_ovp, &diag.frame()).0);
        diag.set_injections(false, 0.0, 0.34, 0.0).unwrap();
        let (passed, frame, message) = run_until(&mut diag, 60.0, false_ovp, 20);
        assert!(passed, "false OVP bias check: {message}");
        assert!(frame.faults.iter().any(|fault| fault == "OVP"));
        assert!(frame.cell_true_v.iter().all(|v| *v < 4.05), "true cells safe");
        assert!(frame.dtcs.iter().any(|d| d.code == "P0A01" && d.status == "latched"));
        assert!(frame.dtcs.iter().any(|d| d.code == "P0B02" && d.status == "active"));
        let freeze = frame.freeze_frame.expect("freeze frame captured");
        assert!(freeze.measured_max_cell_v > 4.2);
        assert!(freeze.max_cell_v < 4.05);
    }

    #[test]
    fn quiz_grading_and_progress_roundtrip() {
        let specs = lesson_specs();
        let lesson = specs.iter().find(|l| l.id == "inner-resistance").unwrap();
        let quiz = lesson
            .steps
            .iter()
            .find_map(|step| match step.check {
                StepCheck::Quiz { answer, explanation } => Some((answer, explanation)),
                _ => None,
            })
            .unwrap();
        assert_eq!(quiz.0, 1);
        assert!(quiz.1.contains("I·R0"));

        let mut progress = ProgressMap::new();
        progress
            .entry("inner-resistance".to_string())
            .or_default()
            .insert("discharge_load".to_string());
        progress
            .entry("inner-resistance".to_string())
            .or_default()
            .insert("inner-resistance-quiz".to_string());
        let encoded = encode_progress(&progress).unwrap();
        let decoded = decode_progress(&encoded);
        assert_eq!(decoded, progress);
        assert!(decoded["inner-resistance"].contains("discharge_load"));
        assert!(!decoded["inner-resistance"].contains("discharge_rest"));
    }
}
