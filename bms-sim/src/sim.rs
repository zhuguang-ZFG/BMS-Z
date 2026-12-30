//! Pure Rust port of the teaching virtual-4S replay model in `code/course/project.py`.
//!
//! All thresholds are teaching values. This module never touches hardware.

use serde::de::{self, Deserializer, MapAccess, SeqAccess, Visitor};
use serde::{Deserialize, Serialize};
use serde_json::{Map, Value};
use sha2::{Digest, Sha256};
use std::collections::BTreeSet;
use std::fmt;

pub const INPUT_SCHEMA: &str = "bms-course-input-v1";
pub const MODEL: &str = "virtual-4S-v1";

const SAMPLE_MAX_AGE_S: f64 = 0.5;
const UV_LOW_V: f64 = 3.0;
const OV_HIGH_V: f64 = 4.2;
const TEMP_LOW_C: f64 = 0.0;
const TEMP_HIGH_C: f64 = 45.0;
const UV_DELAY_S: f64 = 0.2;
const REMOTE_MAX_AGE_S: f64 = 0.3;
const FEEDBACK_DELAY_S: f64 = 0.2;
const EPS: f64 = 1e-9;

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Config {
    pub capacity_ah: f64,
    pub period_s: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct Sample {
    pub now_s: f64,
    pub sampled_s: f64,
    pub cells_v: Vec<f64>,
    pub current_a: f64,
    pub temp_c: f64,
    pub feedback_closed: bool,
    pub remote_requested: bool,
    pub remote_received_s: f64,
}

#[derive(Clone, Debug, PartialEq, Serialize)]
pub struct OutputRow {
    pub now_s: f64,
    pub sampled_s: f64,
    pub min_v: Option<f64>,
    pub pack_v: Option<f64>,
    pub sample_valid: bool,
    pub soc: f64,
    pub soc_valid: bool,
    pub command_on: bool,
    pub remote_fresh: bool,
    pub feedback_closed: bool,
    pub faults: String,
}

#[derive(Clone, Debug, Serialize)]
pub struct Step {
    pub index: usize,
    pub input: Sample,
    pub output: OutputRow,
}

#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ScenarioInfo {
    pub id: &'static str,
    pub name: &'static str,
    pub tag: &'static str,
    pub tone: &'static str,
    pub description: &'static str,
    pub expectation: &'static str,
    pub config: Config,
    pub tick_count: usize,
    pub duration_s: f64,
}

#[derive(Clone, Debug, Serialize)]
pub struct InputSource {
    pub kind: &'static str,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub scenario: Option<String>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub name: Option<String>,
}

impl InputSource {
    fn builtin(scenario: &str) -> Self {
        Self {
            kind: "builtin",
            scenario: Some(scenario.to_string()),
            name: None,
        }
    }

    fn file(name: &str) -> Self {
        Self {
            kind: "file",
            scenario: None,
            name: Some(name.to_string()),
        }
    }
}

#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct RunSummary {
    pub tick_count: usize,
    pub duration_s: f64,
    pub first_off_s: Option<f64>,
    /// 1-based display tick, matching the UI numbering.
    pub first_off_tick: Option<usize>,
    pub first_fault_s: Option<f64>,
    /// 1-based display tick, matching the UI numbering.
    pub first_fault_tick: Option<usize>,
    pub first_faults: Vec<String>,
    pub fault_kinds: Vec<String>,
    pub fault_ticks: usize,
    pub min_cell_v: Option<f64>,
    pub max_cell_v: Option<f64>,
    pub min_pack_v: Option<f64>,
    pub max_pack_v: Option<f64>,
    pub final_soc: f64,
    pub final_soc_valid: bool,
    pub hardware_verified: bool,
}

#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Exports {
    pub input_json: String,
    pub trace_csv: String,
    pub report_json: String,
}

#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct RunResponse {
    pub scenario: String,
    pub scenario_name: String,
    pub scenario_tag: String,
    pub scenario_summary: String,
    pub scenario_expectation: String,
    pub tone: String,
    pub model: &'static str,
    pub config: Config,
    pub input_source: InputSource,
    pub steps: Vec<Step>,
    pub first_off_s: Option<f64>,
    pub last: OutputRow,
    pub summary: RunSummary,
    pub exports: Exports,
    pub input_sha256: String,
}

#[derive(Serialize)]
struct InputDocument<'a> {
    schema: &'a str,
    config: &'a Config,
    samples: &'a [Sample],
}

pub fn scenarios() -> Vec<ScenarioInfo> {
    let specs: [(&str, &str, &str, &str, &str, &str); 7] = [
        (
            "nominal",
            "正常放电",
            "一切正常",
            "ok",
            "4 节电芯电压都正常，读数一直更新，开关保持接通，电量慢慢下降。",
            "全程接通，没有保护动作。",
        ),
        (
            "spike",
            "电压闪降一下",
            "只低一拍",
            "warn",
            "第 4 拍，3 号电芯瞬间掉到 2.95 V，下一拍马上回到 3.68 V；看看保护会不会误动作。",
            "只低了一拍，不满 0.2 秒，开关不会断开。",
        ),
        (
            "undervoltage",
            "电芯持续欠压",
            "保护动作",
            "danger",
            "3 号电芯从 0.30 秒起一直只有 2.95 V，低于 3.00 V 安全线；连续 0.2 秒后触发欠压保护。",
            "0.50 秒开关断开，0.60 秒确认反馈也断开。",
        ),
        (
            "stale",
            "读数不更新",
            "读数失效",
            "warn",
            "从第 7 拍开始，读数时间戳一直停在 0.00 秒。重复的旧读数不算新数据。",
            "0.60 秒判读数无效并断开开关，电量停止变化。",
        ),
        (
            "feedback",
            "开关粘住了",
            "执行器故障",
            "danger",
            "欠压保护已经下令断开，但开关反馈一直显示还接通；拖满 0.2 秒就判定开关粘连。",
            "0.50 秒下令断开，0.70 秒确认开关粘连。",
        ),
        (
            "timeout",
            "远程指令掉线",
            "通信超时",
            "warn",
            "远程指令停在 0.40 秒；超过 0.30 秒没有新指令，控制器就不再接受远程操作。",
            "0.80 秒判通信超时并断开开关。",
        ),
        (
            "transfer",
            "换档：更短周期、更小电池",
            "0.05 秒 / 1.6 Ah",
            "warn",
            "采样周期从 0.1 秒改成 0.05 秒，容量从 2.0 Ah 改成 1.6 Ah；3 号电芯还是持续欠压。",
            "0.50 秒开关断开，0.55 秒确认反馈断开。",
        ),
    ];
    specs
        .into_iter()
        .map(|(id, name, tag, tone, description, expectation)| {
            let config = scenario_config(id).expect("built-in scenario config");
            let duration_s = 20.0 * config.period_s;
            ScenarioInfo {
                id,
                name,
                tag,
                tone,
                description,
                expectation,
                config,
                tick_count: 21,
                duration_s,
            }
        })
        .collect()
}

pub fn scenario_config(scenario: &str) -> Result<Config, String> {
    match scenario {
        "transfer" => Ok(Config {
            capacity_ah: 1.6,
            period_s: 0.05,
        }),
        "nominal" | "spike" | "undervoltage" | "stale" | "feedback" | "timeout" => Ok(Config {
            capacity_ah: 2.0,
            period_s: 0.1,
        }),
        other => Err(format!("unknown scenario: {other}")),
    }
}

pub fn samples_for(scenario: &str) -> Result<Vec<Sample>, String> {
    let config = scenario_config(scenario)?;
    let period = config.period_s;
    let mut samples = Vec::with_capacity(21);
    for n in 0..21 {
        let now = round_six(n as f64 * period);
        let mut cells = vec![3.70, 3.72, 3.68, 3.71];
        if matches!(scenario, "undervoltage" | "feedback") && n >= 3 {
            cells[2] = 2.95;
        }
        if scenario == "spike" && n == 3 {
            cells[2] = 2.95;
        }
        if scenario == "transfer" && n >= 6 {
            cells[0] = 2.98;
        }
        let sampled_s = if scenario == "stale" && n >= 6 {
            0.0
        } else {
            now
        };
        let opens_at = if scenario == "transfer" { 0.55 } else { 0.6 };
        let mut closed =
            scenario == "feedback" || now < opens_at || matches!(scenario, "nominal" | "spike");
        if scenario == "stale" {
            closed = now < 0.7;
        }
        if scenario == "timeout" {
            closed = now < 0.9;
        }
        let remote_received_s = if scenario == "timeout" && n >= 5 {
            0.4
        } else {
            now
        };
        samples.push(Sample {
            now_s: now,
            sampled_s,
            cells_v: cells,
            current_a: if closed { 1.0 } else { 0.0 },
            temp_c: 25.0,
            feedback_closed: closed,
            remote_requested: true,
            remote_received_s,
        });
    }
    Ok(samples)
}

fn round_six(value: f64) -> f64 {
    (value * 1_000_000.0).round() / 1_000_000.0
}

#[derive(Debug, Clone)]
pub struct Controller {
    capacity_ah: f64,
    period_s: f64,
    soc: f64,
    last_sample: Option<f64>,
    last_now: Option<f64>,
    last_current: Option<f64>,
    uv_since: Option<f64>,
    off_since: Option<f64>,
    faults: BTreeSet<String>,
    soc_valid: bool,
}

impl Controller {
    pub fn new(capacity_ah: f64, period_s: f64) -> Result<Self, String> {
        if ![capacity_ah, period_s]
            .iter()
            .all(|x| x.is_finite() && *x > 0.0)
        {
            return Err("capacity and sampling period must be finite and positive".into());
        }
        Ok(Self {
            capacity_ah,
            period_s,
            soc: 1.0,
            last_sample: None,
            last_now: None,
            last_current: None,
            uv_since: None,
            off_since: None,
            faults: BTreeSet::new(),
            soc_valid: true,
        })
    }

    pub fn step(&mut self, row: &Sample) -> Result<OutputRow, String> {
        let now = row.now_s;
        // Validate the local clock before touching any controller state.
        if !now.is_finite() || self.last_now.is_some_and(|last| now <= last) {
            return Err("controller clock must be finite and strictly increasing".into());
        }

        let cells = &row.cells_v;
        let fresh = sample_ok(cells, row.sampled_s, now, SAMPLE_MAX_AGE_S)
            && row.current_a.is_finite()
            && row.temp_c.is_finite()
            && self.last_sample.is_none_or(|last| row.sampled_s > last);

        if !fresh {
            self.faults.insert("SAMPLE_INVALID".into());
            self.soc_valid = false;
        } else {
            if let Some(last_sample) = self.last_sample {
                let dt = row.sampled_s - last_sample;
                if dt <= self.period_s * 1.5 {
                    // Left endpoint current held over the fixture interval.
                    let last_current = self.last_current.unwrap_or(0.0);
                    self.soc = soc_step(self.soc, last_current, dt, self.capacity_ah)?;
                } else {
                    self.soc_valid = false;
                    self.faults.insert("SAMPLE_GAP".into());
                }
            }
            self.last_sample = Some(row.sampled_s);
            self.last_current = Some(row.current_a);

            let max_cell = cells.iter().copied().fold(f64::NEG_INFINITY, f64::max);
            if max_cell >= OV_HIGH_V {
                self.faults.insert("OV".into());
            }
            if !(TEMP_LOW_C..=TEMP_HIGH_C).contains(&row.temp_c) {
                self.faults.insert("TEMP".into());
            }
            let min_cell = cells.iter().copied().fold(f64::INFINITY, f64::min);
            if min_cell <= UV_LOW_V {
                let since = *self.uv_since.get_or_insert(now);
                if now - since >= UV_DELAY_S - EPS {
                    self.faults.insert("UV".into());
                }
            } else {
                self.uv_since = None;
            }
        }

        let age = now - row.remote_received_s;
        let remote_fresh = row.remote_received_s.is_finite()
            && age >= 0.0
            && age <= REMOTE_MAX_AGE_S + EPS;
        if !remote_fresh {
            self.faults.insert("COMM_TIMEOUT".into());
        }

        let command_on = remote_enable(self.faults.is_empty(), fresh && remote_fresh, row.remote_requested);
        if !command_on {
            let since = *self.off_since.get_or_insert(now);
            if row.feedback_closed && now - since >= FEEDBACK_DELAY_S - EPS {
                self.faults.insert("ACTUATOR_STUCK".into());
            }
        } else {
            self.off_since = None;
        }

        self.last_now = Some(now);

        let display_valid = cells.len() == 4
            && cells
                .iter()
                .all(|v| v.is_finite() && *v >= 0.0 && *v <= 5.0);
        let min_v = if display_valid {
            Some(cells.iter().copied().fold(f64::INFINITY, f64::min))
        } else {
            None
        };
        let pack_v = if display_valid {
            Some(pack_voltage(cells))
        } else {
            None
        };
        let faults = self.faults.iter().cloned().collect::<Vec<_>>().join("|");

        Ok(OutputRow {
            now_s: now,
            sampled_s: row.sampled_s,
            min_v,
            pack_v,
            sample_valid: fresh,
            soc: self.soc,
            soc_valid: self.soc_valid,
            command_on,
            remote_fresh,
            feedback_closed: row.feedback_closed,
            faults,
        })
    }
}

pub fn pack_voltage(cells: &[f64]) -> f64 {
    // CPython 3.12+ sum() uses Neumaier compensated summation for floats.
    let mut sum = 0.0;
    let mut compensation = 0.0;
    for &value in cells {
        let next = sum + value;
        if sum.abs() >= value.abs() {
            compensation += (sum - next) + value;
        } else {
            compensation += (value - next) + sum;
        }
        sum = next;
    }
    sum + compensation
}

pub fn sample_ok(cells: &[f64], sampled_s: f64, now_s: f64, max_age_s: f64) -> bool {
    cells.len() == 4
        && cells
            .iter()
            .all(|v| v.is_finite() && *v >= 0.0 && *v <= 5.0)
        && sampled_s.is_finite()
        && now_s.is_finite()
        && max_age_s.is_finite()
        && max_age_s >= 0.0
        && now_s - sampled_s >= 0.0
        && now_s - sampled_s <= max_age_s + EPS
}

pub fn soc_step(soc: f64, current_a: f64, dt_s: f64, capacity_ah: f64) -> Result<f64, String> {
    if capacity_ah <= 0.0
        || dt_s < 0.0
        || ![soc, current_a, dt_s, capacity_ah]
            .iter()
            .all(|x| x.is_finite())
    {
        return Err("finite inputs, positive capacity and nonnegative dt required".into());
    }
    let next = soc - current_a * dt_s / (3600.0 * capacity_ah);
    Ok(next.clamp(0.0, 1.0))
}

pub fn remote_enable(local_safe: bool, fresh: bool, requested: bool) -> bool {
    local_safe && fresh && requested
}

fn replay_samples(config: &Config, inputs: &[Sample]) -> Result<Vec<OutputRow>, String> {
    let mut controller = Controller::new(config.capacity_ah, config.period_s)?;
    let mut rows = Vec::with_capacity(inputs.len());
    for input in inputs {
        rows.push(controller.step(input)?);
    }
    Ok(rows)
}

pub fn run_builtin(scenario: &str) -> Result<RunResponse, String> {
    let info = scenarios()
        .into_iter()
        .find(|item| item.id == scenario)
        .ok_or_else(|| format!("unknown scenario: {scenario}"))?;
    let config = info.config.clone();
    let inputs = samples_for(scenario)?;
    let document = InputDocument {
        schema: INPUT_SCHEMA,
        config: &config,
        samples: &inputs,
    };
    let input_json = format!(
        "{}\n",
        serde_json::to_string_pretty(&document)
            .map_err(|error| format!("failed to serialize input: {error}"))?
    );
    let input_sha256 = sha256_hex(input_json.as_bytes());
    build_response(
        scenario.to_string(),
        info.name.to_string(),
        info.tag.to_string(),
        info.description.to_string(),
        info.expectation.to_string(),
        info.tone.to_string(),
        config,
        inputs,
        InputSource::builtin(scenario),
        input_json,
        input_sha256,
    )
}

pub fn run_custom(raw_json: &str, file_name: Option<&str>) -> Result<RunResponse, String> {
    let (config, inputs) = parse_input_document(raw_json)?;
    let name = file_name
        .filter(|value| !value.is_empty())
        .unwrap_or("input.json")
        .to_string();
    let input_sha256 = sha256_hex(raw_json.as_bytes());
    let summary = format!("从 bms-course-input-v1 文件回放：{name}。");
    build_response(
        "custom".to_string(),
        "自定义输入".to_string(),
        "input.json".to_string(),
        summary,
        "按文件中的配置与逐拍样本执行；格式错误或本地时钟倒退会在开始前拒绝。"
            .to_string(),
        "info".to_string(),
        config,
        inputs,
        InputSource::file(&name),
        raw_json.to_string(),
        input_sha256,
    )
}

#[allow(clippy::too_many_arguments)]
fn build_response(
    scenario: String,
    scenario_name: String,
    scenario_tag: String,
    scenario_summary: String,
    scenario_expectation: String,
    tone: String,
    config: Config,
    inputs: Vec<Sample>,
    input_source: InputSource,
    input_json: String,
    input_sha256: String,
) -> Result<RunResponse, String> {
    let rows = replay_samples(&config, &inputs)?;
    let last = rows
        .last()
        .cloned()
        .ok_or_else(|| "samples must be a nonempty JSON array".to_string())?;

    let first_off_index = rows.iter().position(|row| !row.command_on);
    let first_off_s = first_off_index.map(|index| rows[index].now_s);
    let first_fault_index = rows.iter().position(|row| !row.faults.is_empty());
    let first_fault_s = first_fault_index.map(|index| rows[index].now_s);
    let first_faults = first_fault_index
        .map(|index| {
            split_faults(&rows[index].faults)
                .into_iter()
                .map(str::to_string)
                .collect()
        })
        .unwrap_or_default();

    let mut fault_kinds = BTreeSet::new();
    let mut fault_ticks = 0usize;
    for row in &rows {
        if !row.faults.is_empty() {
            fault_ticks += 1;
            for fault in split_faults(&row.faults) {
                fault_kinds.insert(fault.to_string());
            }
        }
    }

    let min_cell_v = rows
        .iter()
        .filter_map(|row| row.min_v)
        .reduce(f64::min);
    let max_cell_v = rows
        .iter()
        .filter_map(|row| row.min_v)
        .reduce(f64::max);
    let min_pack_v = rows
        .iter()
        .filter_map(|row| row.pack_v)
        .reduce(f64::min);
    let max_pack_v = rows
        .iter()
        .filter_map(|row| row.pack_v)
        .reduce(f64::max);
    let duration_s = rows
        .last()
        .zip(rows.first())
        .map(|(last, first)| last.now_s - first.now_s)
        .unwrap_or(0.0);

    let summary = RunSummary {
        tick_count: rows.len(),
        duration_s,
        first_off_s,
        first_off_tick: first_off_index.map(|index| index + 1),
        first_fault_s,
        first_fault_tick: first_fault_index.map(|index| index + 1),
        first_faults,
        fault_kinds: fault_kinds.into_iter().collect(),
        fault_ticks,
        min_cell_v,
        max_cell_v,
        min_pack_v,
        max_pack_v,
        final_soc: last.soc,
        final_soc_valid: last.soc_valid,
        hardware_verified: false,
    };

    let report = serde_json::json!({
        "scenario": &scenario,
        "model": MODEL,
        "input_source": &input_source,
        "config": &config,
        "implementation": "rust",
        "input_sha256": &input_sha256,
        "first_off_s": first_off_s,
        "last": &last,
        "hardware_verified": false,
        "note": "教学模型 virtual-4S-v1；不连接真实电池，不构成硬件在环或安全认证依据。"
    });
    let report_json = format!(
        "{}\n",
        serde_json::to_string_pretty(&report)
            .map_err(|error| format!("failed to serialize report: {error}"))?
    );
    let trace_csv = build_trace_csv(&rows);
    let exports = Exports {
        input_json,
        trace_csv,
        report_json,
    };

    let steps = inputs
        .into_iter()
        .zip(rows.iter().cloned())
        .enumerate()
        .map(|(index, (input, output))| Step {
            index,
            input,
            output,
        })
        .collect();

    Ok(RunResponse {
        scenario,
        scenario_name,
        scenario_tag,
        scenario_summary,
        scenario_expectation,
        tone,
        model: MODEL,
        config,
        input_source,
        steps,
        first_off_s,
        last,
        summary,
        exports,
        input_sha256,
    })
}

fn split_faults(faults: &str) -> Vec<&str> {
    if faults.is_empty() {
        Vec::new()
    } else {
        faults.split('|').collect()
    }
}

fn build_trace_csv(rows: &[OutputRow]) -> String {
    let mut out = String::from(
        "now_s,sampled_s,min_v,pack_v,sample_valid,soc,soc_valid,command_on,remote_fresh,feedback_closed,faults\r\n",
    );
    for row in rows {
        let min_v = row.min_v.map(py_float).unwrap_or_default();
        let pack_v = row.pack_v.map(py_float).unwrap_or_default();
        out.push_str(&format!(
            "{},{},{},{},{},{},{},{},{},{},{}\r\n",
            py_float(row.now_s),
            py_float(row.sampled_s),
            min_v,
            pack_v,
            py_bool(row.sample_valid),
            py_float(row.soc),
            py_bool(row.soc_valid),
            py_bool(row.command_on),
            py_bool(row.remote_fresh),
            py_bool(row.feedback_closed),
            row.faults
        ));
    }
    out
}

fn py_float(value: f64) -> String {
    if value.is_finite() && value.fract() == 0.0 {
        format!("{value:.1}")
    } else {
        value.to_string()
    }
}

fn py_bool(value: bool) -> &'static str {
    if value {
        "True"
    } else {
        "False"
    }
}

fn sha256_hex(bytes: &[u8]) -> String {
    let mut hasher = Sha256::new();
    hasher.update(bytes);
    hasher
        .finalize()
        .iter()
        .map(|byte| format!("{byte:02x}"))
        .collect()
}

/// Strict JSON value wrapper that rejects duplicate object keys, matching the
/// course input loader contract.
struct StrictValue(Value);

impl<'de> Deserialize<'de> for StrictValue {
    fn deserialize<D>(deserializer: D) -> Result<Self, D::Error>
    where
        D: Deserializer<'de>,
    {
        struct StrictVisitor;

        impl<'de> Visitor<'de> for StrictVisitor {
            type Value = StrictValue;

            fn expecting(&self, formatter: &mut fmt::Formatter) -> fmt::Result {
                formatter.write_str("a valid JSON value without duplicate object keys")
            }

            fn visit_bool<E>(self, value: bool) -> Result<Self::Value, E> {
                Ok(StrictValue(Value::Bool(value)))
            }

            fn visit_i64<E>(self, value: i64) -> Result<Self::Value, E> {
                Ok(StrictValue(Value::Number(value.into())))
            }

            fn visit_u64<E>(self, value: u64) -> Result<Self::Value, E> {
                Ok(StrictValue(Value::Number(value.into())))
            }

            fn visit_f64<E>(self, value: f64) -> Result<Self::Value, E>
            where
                E: de::Error,
            {
                Ok(StrictValue(Value::Number(
                    serde_json::Number::from_f64(value)
                        .ok_or_else(|| de::Error::custom("non-finite JSON number is not allowed"))?,
                )))
            }

            fn visit_str<E>(self, value: &str) -> Result<Self::Value, E> {
                Ok(StrictValue(Value::String(value.to_string())))
            }

            fn visit_string<E>(self, value: String) -> Result<Self::Value, E> {
                Ok(StrictValue(Value::String(value)))
            }

            fn visit_unit<E>(self) -> Result<Self::Value, E> {
                Ok(StrictValue(Value::Null))
            }

            fn visit_none<E>(self) -> Result<Self::Value, E> {
                Ok(StrictValue(Value::Null))
            }

            fn visit_seq<A>(self, mut sequence: A) -> Result<Self::Value, A::Error>
            where
                A: SeqAccess<'de>,
            {
                let mut values = Vec::new();
                while let Some(value) = sequence.next_element::<StrictValue>()? {
                    values.push(value.0);
                }
                Ok(StrictValue(Value::Array(values)))
            }

            fn visit_map<A>(self, mut map: A) -> Result<Self::Value, A::Error>
            where
                A: MapAccess<'de>,
            {
                let mut object = Map::new();
                while let Some(key) = map.next_key::<String>()? {
                    if object.contains_key(&key) {
                        return Err(de::Error::custom(format!("duplicate JSON key: '{key}'")));
                    }
                    let value: StrictValue = map.next_value()?;
                    object.insert(key, value.0);
                }
                Ok(StrictValue(Value::Object(object)))
            }
        }

        deserializer.deserialize_any(StrictVisitor)
    }
}

pub fn parse_input_document(raw_json: &str) -> Result<(Config, Vec<Sample>), String> {
    let mut deserializer = serde_json::Deserializer::from_str(raw_json);
    let strict = StrictValue::deserialize(&mut deserializer)
        .map_err(|error| format!("invalid JSON: {error}"))?;
    deserializer
        .end()
        .map_err(|error| format!("invalid JSON: {error}"))?;
    let document = strict.0;

    if document.is_array() {
        return Err(
            "legacy list input is unsupported; export the scenario again to get \
             schema/config/samples with its capacity and sampling period"
                .into(),
        );
    }
    let root = document
        .as_object()
        .ok_or_else(|| "input must be a JSON object".to_string())?;
    exact_fields(root, &["schema", "config", "samples"], "input")?;
    if root.get("schema").and_then(Value::as_str) != Some(INPUT_SCHEMA) {
        return Err(format!("input.schema must be '{INPUT_SCHEMA}'"));
    }

    let config_value = root.get("config").expect("exact_fields verified config");
    let config_object = config_value
        .as_object()
        .ok_or_else(|| "config must be a JSON object".to_string())?;
    exact_fields(
        config_object,
        &["capacity_ah", "period_s"],
        "config",
    )?;
    let capacity_ah = finite_number(
        config_object
            .get("capacity_ah")
            .expect("exact_fields verified capacity_ah"),
        "config.capacity_ah",
    )?;
    let period_s = finite_number(
        config_object
            .get("period_s")
            .expect("exact_fields verified period_s"),
        "config.period_s",
    )?;
    if capacity_ah <= 0.0 {
        return Err("config.capacity_ah must be positive".into());
    }
    if period_s <= 0.0 {
        return Err("config.period_s must be positive".into());
    }

    let samples_value = root.get("samples").expect("exact_fields verified samples");
    let sample_array = samples_value
        .as_array()
        .ok_or_else(|| "samples must be a nonempty JSON array".to_string())?;
    if sample_array.is_empty() {
        return Err("samples must be a nonempty JSON array".into());
    }

    const SAMPLE_FIELDS: [&str; 8] = [
        "now_s",
        "sampled_s",
        "cells_v",
        "current_a",
        "temp_c",
        "feedback_closed",
        "remote_requested",
        "remote_received_s",
    ];
    let mut samples = Vec::with_capacity(sample_array.len());
    let mut last_now: Option<f64> = None;
    for (index, sample_value) in sample_array.iter().enumerate() {
        let location = format!("samples[{index}]");
        let sample_object = sample_value
            .as_object()
            .ok_or_else(|| format!("{location} must be a JSON object"))?;
        exact_fields(sample_object, &SAMPLE_FIELDS, &location)?;

        let now_s = finite_number(
            sample_object.get("now_s").expect("exact_fields verified now_s"),
            &format!("{location}.now_s"),
        )?;
        let sampled_s = finite_number(
            sample_object
                .get("sampled_s")
                .expect("exact_fields verified sampled_s"),
            &format!("{location}.sampled_s"),
        )?;
        let current_a = finite_number(
            sample_object
                .get("current_a")
                .expect("exact_fields verified current_a"),
            &format!("{location}.current_a"),
        )?;
        let temp_c = finite_number(
            sample_object
                .get("temp_c")
                .expect("exact_fields verified temp_c"),
            &format!("{location}.temp_c"),
        )?;
        let remote_received_s = finite_number(
            sample_object
                .get("remote_received_s")
                .expect("exact_fields verified remote_received_s"),
            &format!("{location}.remote_received_s"),
        )?;

        let feedback_closed = sample_object
            .get("feedback_closed")
            .and_then(Value::as_bool)
            .ok_or_else(|| {
                format!("{location}.feedback_closed must be a JSON boolean (true or false)")
            })?;
        let remote_requested = sample_object
            .get("remote_requested")
            .and_then(Value::as_bool)
            .ok_or_else(|| {
                format!("{location}.remote_requested must be a JSON boolean (true or false)")
            })?;

        let cells_value = sample_object
            .get("cells_v")
            .expect("exact_fields verified cells_v");
        let cells_array = cells_value
            .as_array()
            .ok_or_else(|| format!("{location}.cells_v must be a JSON array"))?;
        let mut cells_v = Vec::with_capacity(cells_array.len());
        for (cell_index, cell_value) in cells_array.iter().enumerate() {
            cells_v.push(finite_number(
                cell_value,
                &format!("{location}.cells_v[{cell_index}]"),
            )?);
        }

        if let Some(last) = last_now {
            if now_s <= last {
                return Err(format!("{location}.now_s must be strictly increasing"));
            }
        }
        last_now = Some(now_s);

        samples.push(Sample {
            now_s,
            sampled_s,
            cells_v,
            current_a,
            temp_c,
            feedback_closed,
            remote_requested,
            remote_received_s,
        });
    }

    Ok((
        Config {
            capacity_ah,
            period_s,
        },
        samples,
    ))
}

fn exact_fields(
    object: &Map<String, Value>,
    fields: &[&str],
    location: &str,
) -> Result<(), String> {
    let mut missing: Vec<&str> = fields
        .iter()
        .copied()
        .filter(|field| !object.contains_key(*field))
        .collect();
    let mut extra: Vec<&str> = object
        .keys()
        .map(String::as_str)
        .filter(|key| !fields.contains(key))
        .collect();
    if !missing.is_empty() || !extra.is_empty() {
        missing.sort_unstable();
        extra.sort_unstable();
        return Err(format!(
            "{location} fields differ: missing={missing:?}, extra={extra:?}"
        ));
    }
    Ok(())
}

fn finite_number(value: &Value, location: &str) -> Result<f64, String> {
    match value.as_f64() {
        Some(number) if number.is_finite() => Ok(number),
        Some(_) => Err(format!("{location} must be a finite number")),
        None => Err(format!(
            "{location} must be a finite number, not a boolean or string"
        )),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn approx(actual: f64, expected: f64) {
        assert!(
            (actual - expected).abs() < 1e-12,
            "expected {expected}, got {actual}"
        );
    }

    fn row(now: f64) -> Sample {
        Sample {
            now_s: now,
            sampled_s: now,
            cells_v: vec![3.7; 4],
            current_a: 1.0,
            temp_c: 25.0,
            feedback_closed: true,
            remote_requested: true,
            remote_received_s: now,
        }
    }

    fn find_fault_time(rows: &[OutputRow], predicate: impl Fn(&OutputRow) -> bool) -> Option<f64> {
        rows.iter().find(|r| predicate(r)).map(|r| r.now_s)
    }

    #[test]
    fn scenarios_match_course_metadata() {
        let list = scenarios();
        assert_eq!(list.len(), 7);
        assert_eq!(list[0].id, "nominal");
        let transfer = list.iter().find(|s| s.id == "transfer").unwrap();
        assert_eq!(transfer.config.capacity_ah, 1.6);
        assert_eq!(transfer.config.period_s, 0.05);
        assert_eq!(transfer.tick_count, 21);
        approx(transfer.duration_s, 1.0);
    }

    #[test]
    fn nominal_keeps_output_on_and_soc_rises() {
        let run = run_builtin("nominal").unwrap();
        assert_eq!(run.steps.len(), 21);
        assert!(run.steps.iter().all(|s| s.output.command_on && s.output.soc_valid));
        assert!(run.steps.iter().all(|s| s.output.faults.is_empty()));
        assert_eq!(run.first_off_s, None);
        approx(run.last.soc, 1.0 - 2.0 / (3600.0 * 2.0));
        assert_eq!(run.last.pack_v, Some(14.81));
        assert_eq!(run.summary.first_off_tick, None);
        assert!(!run.summary.hardware_verified);
    }

    #[test]
    fn spike_does_not_accumulate_into_undervoltage() {
        let run = run_builtin("spike").unwrap();
        assert_eq!(run.first_off_s, None);
        assert!(run.steps.iter().all(|s| !s.output.faults.contains("UV")));
        assert_eq!(run.steps[3].input.cells_v[2], 2.95);
        assert!(run.steps[3].output.command_on);
        assert_eq!(run.steps[4].input.cells_v[2], 3.68);
    }

    #[test]
    fn undervoltage_action_and_feedback_have_separate_times() {
        let run = run_builtin("undervoltage").unwrap();
        let rows: Vec<OutputRow> = run.steps.iter().map(|s| s.output.clone()).collect();
        assert_eq!(find_fault_time(&rows, |r| !r.command_on), Some(0.5));
        assert_eq!(
            find_fault_time(&rows, |r| !r.feedback_closed),
            Some(0.6)
        );
        assert!(!rows.iter().any(|r| r.faults.contains("ACTUATOR_STUCK")));
        approx(run.last.soc, 1.0 - 0.6 / (3600.0 * 2.0));
        assert_eq!(run.last.faults, "UV");
    }

    #[test]
    fn stale_sample_latches_invalid_and_freezes_soc() {
        let run = run_builtin("stale").unwrap();
        assert_eq!(run.first_off_s, Some(0.6));
        let tick6 = &run.steps[6];
        assert_eq!(tick6.input.sampled_s, 0.0);
        assert!(!tick6.output.sample_valid);
        assert!(!tick6.output.soc_valid);
        assert!(!tick6.output.command_on);
        assert_eq!(tick6.output.faults, "SAMPLE_INVALID");
        approx(run.last.soc, 0.9999305555555557);
        assert_eq!(run.last.faults, "SAMPLE_INVALID");
    }

    #[test]
    fn feedback_stuck_latches_at_elapsed_boundary() {
        let run = run_builtin("feedback").unwrap();
        let rows: Vec<OutputRow> = run.steps.iter().map(|s| s.output.clone()).collect();
        assert_eq!(find_fault_time(&rows, |r| !r.command_on), Some(0.5));
        assert_eq!(
            find_fault_time(&rows, |r| r.faults.contains("ACTUATOR_STUCK")),
            Some(0.7)
        );
        assert_eq!(run.last.faults, "ACTUATOR_STUCK|UV");
    }

    #[test]
    fn remote_timeout_is_separate_from_sample_quality_and_latches() {
        let run = run_builtin("timeout").unwrap();
        let rows: Vec<OutputRow> = run.steps.iter().map(|s| s.output.clone()).collect();
        assert_eq!(find_fault_time(&rows, |r| !r.command_on), Some(0.8));
        assert!(rows[8].sample_valid);
        assert!(!rows[8].remote_fresh);
        assert_eq!(rows[8].faults, "COMM_TIMEOUT");
        assert_eq!(run.last.faults, "COMM_TIMEOUT");
        assert_eq!(run.steps[7].input.remote_received_s, 0.4);
        assert_eq!(run.steps[8].input.sampled_s, 0.8);
    }

    #[test]
    fn transfer_changes_period_capacity_and_row_values() {
        let run = run_builtin("transfer").unwrap();
        assert_eq!(run.config.capacity_ah, 1.6);
        assert_eq!(run.config.period_s, 0.05);
        approx(run.steps[1].input.now_s - run.steps[0].input.now_s, 0.05);
        assert_eq!(run.steps[6].input.cells_v[0], 2.98);
        assert_eq!(run.first_off_s, Some(0.5));
        let rows: Vec<OutputRow> = run.steps.iter().map(|s| s.output.clone()).collect();
        assert_eq!(
            find_fault_time(&rows, |r| !r.feedback_closed),
            Some(0.55)
        );
        approx(run.steps[10].output.soc, 1.0 - 0.5 / (3600.0 * 1.6));
        assert_eq!(run.last.faults, "UV");
    }

    #[test]
    fn invalid_local_clock_cannot_contaminate_state_or_feedback_timer() {
        let mut control = Controller::new(2.0, 0.1).unwrap();
        control.step(&row(0.0)).unwrap();
        let mut off = row(0.1);
        off.remote_requested = false;
        control.step(&off).unwrap();
        let before = format!("{control:?}");
        for now in [f64::NAN, f64::INFINITY, 0.1, 0.05] {
            let mut invalid = row(now);
            invalid.remote_requested = false;
            assert!(control.step(&invalid).is_err());
            assert_eq!(format!("{control:?}"), before);
        }
        for (now, expected_stuck) in [(0.2, false), (0.3, true)] {
            let mut request_off = row(now);
            request_off.remote_requested = false;
            let result = control.step(&request_off).unwrap();
            assert_eq!(result.faults.contains("ACTUATOR_STUCK"), expected_stuck);
        }
    }

    #[test]
    fn pretrip_recovery_clears_continuous_time_inside_reset_hysteresis() {
        let mut control = Controller::new(2.0, 0.1).unwrap();
        let mut first = row(0.0);
        first.cells_v = vec![2.95, 3.7, 3.7, 3.7];
        control.step(&first).unwrap();
        let mut good = row(0.1);
        good.cells_v = vec![3.10, 3.7, 3.7, 3.7];
        control.step(&good).unwrap();
        let mut second = row(0.2);
        second.cells_v = vec![2.95, 3.7, 3.7, 3.7];
        let result = control.step(&second).unwrap();
        assert!(result.command_on);
        assert!(!result.faults.contains("UV"));
    }

    #[test]
    fn repeated_timestamp_and_missing_interval_are_handled_by_quality_layer() {
        let mut control = Controller::new(2.0, 0.1).unwrap();
        control.step(&row(0.0)).unwrap();
        let mut repeated = row(0.1);
        repeated.sampled_s = 0.0;
        let result = control.step(&repeated).unwrap();
        assert!(!result.sample_valid);
        assert!(!result.command_on);
        assert!(!result.soc_valid);
        assert_eq!(result.faults, "SAMPLE_INVALID");

        let mut gap = Controller::new(2.0, 0.1).unwrap();
        gap.step(&row(0.0)).unwrap();
        let result = gap.step(&row(0.3)).unwrap();
        assert!(!result.soc_valid);
        assert!(!result.command_on);
        assert!(result.faults.contains("SAMPLE_GAP"));
        assert_eq!(result.soc, 1.0);
    }

    #[test]
    fn invalid_cell_sets_produce_safe_logs_instead_of_crashing() {
        for cells in [vec![], vec![3.7; 3], vec![3.7, f64::NAN, 3.7, 3.7]] {
            let mut control = Controller::new(2.0, 0.1).unwrap();
            let mut sample = row(0.0);
            sample.cells_v = cells;
            let result = control.step(&sample).unwrap();
            assert!(!result.sample_valid);
            assert!(!result.command_on);
            assert!(!result.soc_valid);
            assert!(result.faults.contains("SAMPLE_INVALID"));
            assert_eq!(result.min_v, None);
            assert_eq!(result.pack_v, None);
        }
    }

    #[test]
    fn quality_boundaries_and_arithmetic_match_course() {
        assert!(sample_ok(&[3.7; 4], 1.0, 1.5, 0.5));
        assert!(sample_ok(&[3.7; 4], 0.6, 1.1, 0.5));
        assert!(!sample_ok(&[3.7; 4], 1.0, 1.50001, 0.5));
        assert!(!sample_ok(&[3.7; 3], 1.0, 1.0, 0.5));
        assert!(!sample_ok(&[3.7, f64::NAN, 3.7, 3.7], 1.0, 1.0, 0.5));
        assert!(!sample_ok(&[3.7; 4], 2.0, 1.0, 0.5));
        assert!(!sample_ok(&[3.7; 4], 1.0, f64::INFINITY, 0.5));

        approx(soc_step(0.6, 0.8, 900.0, 2.0).unwrap(), 0.5);
        approx(soc_step(0.5, -0.5, 720.0, 2.0).unwrap(), 0.55);
        approx(soc_step(1.0, 1.0, 576.0, 1.6).unwrap(), 0.9);
        for (soc, current, dt, capacity) in [
            (1.0, 1.0, 1.0, 0.0),
            (1.0, 1.0, -1.0, 2.0),
            (1.0, f64::NAN, 1.0, 2.0),
        ] {
            assert!(soc_step(soc, current, dt, capacity).is_err());
        }
    }

    fn sample_json(now: f64) -> Value {
        serde_json::json!({
            "now_s": now,
            "sampled_s": now,
            "cells_v": [3.7, 3.72, 3.68, 3.71],
            "current_a": 1.0,
            "temp_c": 25.0,
            "feedback_closed": true,
            "remote_requested": true,
            "remote_received_s": now
        })
    }

    fn document_json() -> Value {
        serde_json::json!({
            "schema": INPUT_SCHEMA,
            "config": {"capacity_ah": 2.0, "period_s": 0.1},
            "samples": [sample_json(0.0), sample_json(0.1), sample_json(0.2)]
        })
    }

    #[test]
    fn custom_input_preserves_raw_bytes_and_replays_changed_values() {
        let document = document_json();
        let raw = format!(" \n{}\n\t", serde_json::to_string(&document).unwrap());
        let baseline = run_custom(&raw, Some("custom.json")).unwrap();
        assert_eq!(baseline.scenario, "custom");
        assert_eq!(baseline.exports.input_json, raw);
        assert_eq!(baseline.input_source.kind, "file");
        assert_eq!(baseline.input_source.name.as_deref(), Some("custom.json"));
        assert_eq!(baseline.input_sha256, sha256_hex(raw.as_bytes()));
        assert!(baseline.exports.report_json.contains("\"implementation\": \"rust\""));
        assert!(baseline.exports.trace_csv.starts_with("now_s,sampled_s,min_v,pack_v,"));
        assert!(baseline.exports.trace_csv.contains(",True,"));

        let mut changed = document.clone();
        for sample in changed["samples"].as_array_mut().unwrap() {
            sample["current_a"] = serde_json::json!(2.0);
        }
        let changed = run_custom(&serde_json::to_string(&changed).unwrap(), None).unwrap();
        assert!(changed.last.soc < baseline.last.soc);
        assert_ne!(
            changed.exports.trace_csv,
            baseline.exports.trace_csv
        );

        let mut request_off = document.clone();
        request_off["samples"][1]["remote_requested"] = serde_json::json!(false);
        let result = run_custom(
            &serde_json::to_string(&request_off).unwrap(),
            None,
        )
        .unwrap();
        assert_eq!(result.first_off_s, Some(0.1));
    }

    #[test]
    fn custom_input_capacity_and_period_affect_soc_and_gap_detection() {
        let mut document = document_json();
        document["config"]["capacity_ah"] = serde_json::json!(1.0);
        let report = run_custom(&serde_json::to_string(&document).unwrap(), None).unwrap();
        approx(report.last.soc, 1.0 - 0.2 / 3600.0);

        let mut document = document_json();
        document["config"]["period_s"] = serde_json::json!(0.05);
        let report = run_custom(&serde_json::to_string(&document).unwrap(), None).unwrap();
        assert!(report.last.faults.contains("SAMPLE_GAP"));
        assert!(!report.last.soc_valid);
    }

    #[test]
    fn custom_input_cell_count_and_range_faults_reach_quality_layer() {
        for cells in [
            serde_json::json!([]),
            serde_json::json!([3.7, 3.7, 3.7]),
            serde_json::json!([3.7, 3.7, 3.7, 3.7, 3.7]),
            serde_json::json!([-0.1, 3.7, 3.7, 3.7]),
            serde_json::json!([3.7, 5.01, 3.7, 3.7]),
        ] {
            let mut document = document_json();
            document["samples"] = serde_json::json!([sample_json(0.0)]);
            document["samples"][0]["cells_v"] = cells.clone();
            let report = run_custom(&serde_json::to_string(&document).unwrap(), None).unwrap();
            assert!(report.last.faults.contains("SAMPLE_INVALID"), "{cells}");
            assert!(!report.last.command_on);
            assert!(!report.last.sample_valid);
            assert_eq!(report.last.pack_v, None);
        }
    }

    #[test]
    fn strict_validation_rejects_structural_and_type_errors() {
        assert!(parse_input_document("[]")
            .unwrap_err()
            .contains("legacy list input is unsupported"));
        assert!(parse_input_document("{").is_err());
        assert!(parse_input_document("").is_err());

        let valid = serde_json::to_string(&document_json()).unwrap();
        let duplicate = valid.replace(
            "\"schema\":",
            "\"schema\":\"bms-course-input-v1\",\"schema\":",
        );
        assert!(parse_input_document(&duplicate)
            .unwrap_err()
            .contains("duplicate JSON key"));

        for token in ["NaN", "Infinity", "-Infinity", "1e999"] {
            let raw = valid.replace(
                "\"current_a\":1.0",
                &format!("\"current_a\":{token}"),
            );
            assert!(parse_input_document(&raw).is_err(), "{token}");
        }

        let mut document = document_json();
        document["config"]["capacity_ah"] = serde_json::json!(0);
        assert!(run_custom(&serde_json::to_string(&document).unwrap(), None).is_err());

        let mut document = document_json();
        document["config"]["period_s"] = serde_json::json!(true);
        assert!(run_custom(&serde_json::to_string(&document).unwrap(), None).is_err());

        let mut document = document_json();
        document["samples"][0].as_object_mut().unwrap().remove("temp_c");
        assert!(run_custom(&serde_json::to_string(&document).unwrap(), None).is_err());

        let mut document = document_json();
        document["samples"][1]["now_s"] = serde_json::json!(0.0);
        let error = run_custom(&serde_json::to_string(&document).unwrap(), None).unwrap_err();
        assert!(error.contains("strictly increasing"), "{error}");

        let mut document = document_json();
        document["unexpected"] = serde_json::json!(1);
        assert!(run_custom(&serde_json::to_string(&document).unwrap(), None).is_err());

        let mut document = document_json();
        document["samples"] = serde_json::json!([]);
        assert!(run_custom(&serde_json::to_string(&document).unwrap(), None).is_err());

        let mut document = document_json();
        document["samples"][0]["feedback_closed"] = serde_json::json!(1);
        assert!(run_custom(&serde_json::to_string(&document).unwrap(), None).is_err());
    }

    #[test]
    fn builtin_trace_csv_matches_course_golden_hashes() {
        // Generated by code/course/project.py with Python 3.13 (csv.DictWriter output).
        let expected = [
            (
                "nominal",
                "95a7aa2359cd51650bf53f98f9270a825c3511f9bcbfd90974ebde1cc8c4e737",
            ),
            (
                "spike",
                "b35c6e047715b07427ea6e16ac158db8f64fbd0f9dda03ee9cd1dce862f86ebb",
            ),
            (
                "undervoltage",
                "d70ed4d02b729e0bb9793790cb09b5a53d437d3127005a02bc2978bbd14e6b22",
            ),
            // Python emits sampled_s as int `0` in this fixture; Rust serializes the
            // same numeric value as `0.0`, so this is the canonicalized trace hash.
            (
                "stale",
                "f0fb3cb5599b684d341e4f8af8bc0526bcbcf9326e6d49f11a657ddd3d302df2",
            ),
            (
                "feedback",
                "6cd5b9ae00951942fcdeea2ee19737dfe3cb8b78eb6613ebbacc4a26e3219727",
            ),
            (
                "timeout",
                "757d32e3aeaaa2ddfa463fd0fd861307c20f60d17512a1c0e711f5cc576ac8d1",
            ),
            (
                "transfer",
                "315aa9029df2623d9e84806ef4400025f4a936cf79cd2dcb1579a664457f681c",
            ),
        ];
        for (scenario, expected_hash) in expected {
            let run = run_builtin(scenario).unwrap();
            let actual = sha256_hex(run.exports.trace_csv.as_bytes());
            assert_eq!(actual, expected_hash, "trace parity mismatch for {scenario}");
        }
    }

    #[test]
    fn summary_reports_first_fault_and_off_ticks() {
        let run = run_builtin("feedback").unwrap();
        assert_eq!(run.summary.first_off_s, Some(0.5));
        assert_eq!(run.summary.first_off_tick, Some(6));
        assert_eq!(run.summary.first_fault_s, Some(0.5));
        assert_eq!(run.summary.first_fault_tick, Some(6));
        assert_eq!(run.summary.first_faults, vec!["UV"]);
        assert_eq!(
            run.summary.fault_kinds,
            vec!["ACTUATOR_STUCK", "UV"]
        );
        assert_eq!(run.summary.fault_ticks, 16);
        assert_eq!(run.summary.min_cell_v, Some(2.95));
        assert_eq!(run.summary.max_cell_v, Some(3.68));
    }
}
