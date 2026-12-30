//! Real-time teaching simulation of a 4S lithium-ion pack.
//!
//! Physics: per-cell Thevenin equivalent circuit (OCV + R0 + one RC branch),
//! coulomb-counting SOC, temperature-dependent resistance, lumped thermal model
//! with ohmic/polarization/reversible heat, an EKF SOC estimator, and a
//! protection layer (OVP/UVP/OCP/SCD/OT) with debounce and actuator delay.
//! Parameters are synthetic teaching values, not a product model.

use serde::Serialize;
use std::collections::BTreeSet;

const CELL_COUNT: usize = 4;
const CAPACITY_AH: f64 = 2.0;
const R0_25_OHM: f64 = 0.026;
const R1_25_OHM: f64 = 0.016;
const TAU_25_S: f64 = 38.0;
const R_TH_K_PER_W: f64 = 8.5;
const C_TH_J_PER_K: f64 = 38.0;
const ENTROPIC_V_PER_K: f64 = -0.4e-3;
const R_SHORT_OHM: f64 = 0.02;

const OVP_V: f64 = 4.20;
const UVP_V: f64 = 3.00;
const OCP_A: f64 = 10.0;
const SCD_A: f64 = 25.0;
const OT_C: f64 = 45.0;
const UT_C: f64 = 0.0;
const CV_LIMIT_V: f64 = 4.17;
const BALANCE_START_V: f64 = 4.05;
const BALANCE_DELTA_V: f64 = 0.025;
const BALANCE_CURRENT_A: f64 = 0.15;

const OVP_DEBOUNCE_S: f64 = 0.2;
const UVP_DEBOUNCE_S: f64 = 0.2;
const OCP_DEBOUNCE_S: f64 = 0.2;
const OT_DEBOUNCE_S: f64 = 0.2;
const BMS_TICK_S: f64 = 0.1;
const MAX_SUBSTEP_S: f64 = 0.02;
const ACTUATOR_DELAY_S: f64 = 0.03;
const AFE_VREF_V: f64 = 3.3;
const AFE_DEFAULT_R1_KOHM: f64 = 30.0;
const AFE_DEFAULT_R2_KOHM: f64 = 20.0;
const AFE_DEFAULT_RC_R_KOHM: f64 = 10.0;
const AFE_DEFAULT_RC_C_NF: f64 = 100.0;
const AFE_DEFAULT_ADC_BITS: u32 = 16;

#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct PhysicsControls {
    pub mode: String,
    pub current_a: f64,
    pub ambient_c: f64,
}

#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct PhysicsLimits {
    pub ovp_v: f64,
    pub uvp_v: f64,
    pub ocp_a: f64,
    pub scd_a: f64,
    pub ot_c: f64,
    pub ut_c: f64,
    pub cv_v: f64,
    pub balance_start_v: f64,
    pub balance_delta_v: f64,
}

#[derive(Clone, Debug, Default, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct PhysicsInjections {
    pub cooling_loss: bool,
    pub temp_sensor_bias_c: f64,
    pub voltage_sensor_bias_v: f64,
    pub current_zero_bias_a: f64,
}

#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct AnalogFrontEndConfig {
    pub r1_kohm: f64,
    pub r2_kohm: f64,
    pub rc_r_kohm: f64,
    pub rc_c_nf: f64,
    pub adc_bits: u32,
}

impl Default for AnalogFrontEndConfig {
    fn default() -> Self {
        Self {
            r1_kohm: AFE_DEFAULT_R1_KOHM,
            r2_kohm: AFE_DEFAULT_R2_KOHM,
            rc_r_kohm: AFE_DEFAULT_RC_R_KOHM,
            rc_c_nf: AFE_DEFAULT_RC_C_NF,
            adc_bits: AFE_DEFAULT_ADC_BITS,
        }
    }
}

impl AnalogFrontEndConfig {
    fn ratio(&self) -> f64 {
        self.r2_kohm / (self.r1_kohm + self.r2_kohm)
    }

    fn tau_s(&self) -> f64 {
        self.rc_r_kohm * self.rc_c_nf * 1.0e-6
    }

    fn fc_hz(&self) -> f64 {
        1.0 / (2.0 * std::f64::consts::PI * self.tau_s())
    }

    fn adc_levels(&self) -> f64 {
        ((1u64 << self.adc_bits) - 1) as f64
    }

    fn lsb_adc_v(&self) -> f64 {
        AFE_VREF_V / self.adc_levels()
    }

    fn lsb_cell_v(&self) -> f64 {
        self.lsb_adc_v() / self.ratio()
    }
}

#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct AnalogFrontEndInfo {
    pub config: AnalogFrontEndConfig,
    pub ratio: f64,
    pub tau_s: f64,
    pub fc_hz: f64,
    pub vref_v: f64,
    pub adc_levels: u32,
    pub lsb_adc_v: f64,
    pub lsb_cell_v: f64,
    pub adc_filtered_v: Vec<f64>,
    pub adc_code: Vec<u32>,
    pub adc_saturated: Vec<bool>,
}

#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct DiagnosticCode {
    pub code: &'static str,
    pub name: &'static str,
    pub severity: &'static str,
    pub status: &'static str,
    pub detail: String,
}

#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct FreezeFrameInfo {
    pub time_s: f64,
    pub preset_name: String,
    pub pack_v: f64,
    pub pack_meas_v: f64,
    pub current_a: f64,
    pub measured_current_a: f64,
    pub temp_max_c: f64,
    pub temp_min_c: f64,
    pub measured_temp_max_c: f64,
    pub measured_temp_min_c: f64,
    pub soc_true: f64,
    pub soc_est: f64,
    pub min_cell_v: f64,
    pub max_cell_v: f64,
    pub measured_min_cell_v: f64,
    pub measured_max_cell_v: f64,
    pub faults: Vec<String>,
    pub injections: PhysicsInjections,
}

#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct PhysicsPresetInfo {
    pub id: &'static str,
    pub name: &'static str,
    pub tag: &'static str,
    pub description: &'static str,
    pub expectation: &'static str,
    pub controls: PhysicsControls,
    pub default_speed: f64,
    pub capacity_ah: f64,
    pub cell_count: usize,
    pub primary_book: &'static str,
}

#[derive(Clone, Debug, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct PhysicsFrame {
    pub time_s: f64,
    pub preset_id: String,
    pub preset_name: String,
    pub preset_summary: String,
    pub preset_expectation: String,
    pub primary_book: String,
    pub controls: PhysicsControls,
    pub cell_true_v: Vec<f64>,
    pub cell_meas_v: Vec<f64>,
    pub cell_ocv_v: Vec<f64>,
    pub cell_soc: Vec<f64>,
    pub cell_temp_c: Vec<f64>,
    pub balancing: Vec<bool>,
    pub pack_v: f64,
    pub pack_ocv_v: f64,
    pub pack_meas_v: f64,
    pub current_a: f64,
    pub measured_current_a: f64,
    pub current_setpoint_a: f64,
    pub power_w: f64,
    pub heat_w: f64,
    pub soc_true: f64,
    pub soc_est: f64,
    pub soc_error: f64,
    pub temp_max_c: f64,
    pub temp_min_c: f64,
    pub ambient_c: f64,
    pub switch_commanded: bool,
    pub switch_closed: bool,
    pub bms_state: String,
    pub bms_state_name: String,
    pub faults: Vec<String>,
    pub short_active: bool,
    pub limits: PhysicsLimits,
    pub injections: PhysicsInjections,
    pub dtcs: Vec<DiagnosticCode>,
    pub freeze_frame: Option<FreezeFrameInfo>,
    pub analog: AnalogFrontEndInfo,
}

#[derive(Clone, Debug)]
struct PresetSpec {
    id: &'static str,
    name: &'static str,
    tag: &'static str,
    description: &'static str,
    expectation: &'static str,
    mode: &'static str,
    current_a: f64,
    ambient_c: f64,
    default_speed: f64,
    socs: [f64; CELL_COUNT],
    capacities: [f64; CELL_COUNT],
    r0_factors: [f64; CELL_COUNT],
    r1_factors: [f64; CELL_COUNT],
    short_at_s: Option<f64>,
    primary_book: &'static str,
}

const PRESETS: [PresetSpec; 6] = [
    PresetSpec {
        id: "discharge",
        name: "正常放电（2 A）",
        tag: "约 1C 放电",
        description: "4 节 2 Ah 电芯从 80% 电量开始，以 2 A 恒流放电。能看到接通瞬间电压先掉一截、松开后慢慢回弹，电池也会慢慢发热。",
        expectation: "电量慢慢下降；电压先因内阻和极化掉一截，随后随电量下降；没有故障时开关保持接通。",
        mode: "discharge",
        current_a: 2.0,
        ambient_c: 25.0,
        default_speed: 60.0,
        socs: [0.80, 0.806, 0.792, 0.801],
        capacities: [2.0, 2.0, 2.0, 2.0],
        r0_factors: [1.00, 0.96, 1.04, 1.02],
        r1_factors: [1.00, 0.94, 1.06, 1.02],
        short_at_s: None,
        primary_book: "course-03",
    },
    PresetSpec {
        id: "high_rate",
        name: "大电流放电（8 A）",
        tag: "4C 放电",
        description: "同样 4 节电芯，以 8 A 大电流放电。内阻压降更大、发热更快，温度会明显上升，并可能先触发过温或欠压保护。",
        expectation: "端电压明显更低，温度快速上升；先到限值的那一项会触发保护并断开开关。",
        mode: "discharge",
        current_a: 8.0,
        ambient_c: 25.0,
        default_speed: 60.0,
        socs: [0.82, 0.825, 0.815, 0.82],
        capacities: [2.0, 2.0, 2.0, 2.0],
        r0_factors: [1.00, 0.96, 1.04, 1.02],
        r1_factors: [1.00, 0.94, 1.06, 1.02],
        short_at_s: None,
        primary_book: "bms-30",
    },
    PresetSpec {
        id: "charge",
        name: "CC-CV 充电",
        tag: "先恒流后恒压",
        description: "从 60% 电量开始充电：先按 2 A 恒流充；电压接近 4.17 V 时自动转恒压，电流越来越小，避免过充。",
        expectation: "电量接近 100%，充电电流自动减小到接近 0；不应触发过压保护。",
        mode: "charge",
        current_a: 2.0,
        ambient_c: 25.0,
        default_speed: 60.0,
        socs: [0.60, 0.605, 0.595, 0.60],
        capacities: [2.0, 2.0, 2.0, 2.0],
        r0_factors: [1.00, 0.96, 1.04, 1.02],
        r1_factors: [1.00, 0.94, 1.06, 1.02],
        short_at_s: None,
        primary_book: "course-13",
    },
    PresetSpec {
        id: "weak_cell",
        name: "弱电芯先欠压",
        tag: "木桶效应",
        description: "3 号电芯容量更小、起始电量更低；4 节串联一起放电时，它会先碰到 3.00 V 欠压线，整包只能停下。",
        expectation: "3 号电芯先到 3.00 V，持续 0.2 秒后开关断开；另外三节还有电也用不上。",
        mode: "discharge",
        current_a: 2.0,
        ambient_c: 25.0,
        default_speed: 60.0,
        socs: [0.78, 0.80, 0.64, 0.79],
        capacities: [2.0, 2.0, 1.3, 2.0],
        r0_factors: [1.00, 0.96, 1.12, 1.02],
        r1_factors: [1.00, 0.94, 1.12, 1.02],
        short_at_s: None,
        primary_book: "course-15",
    },
    PresetSpec {
        id: "cold",
        name: "低温放电（1 °C）",
        tag: "内阻升高",
        description: "环境 1 °C，电芯内阻比常温大 70% 左右；同样 2 A 放电，电压会掉得更深，放电发热又会让电芯慢慢回温。",
        expectation: "端电压比常温更低；放电发热会让电芯温度从 1 °C 慢慢回升。",
        mode: "discharge",
        current_a: 2.0,
        ambient_c: 1.0,
        default_speed: 60.0,
        socs: [0.80, 0.806, 0.792, 0.801],
        capacities: [2.0, 2.0, 2.0, 2.0],
        r0_factors: [1.00, 0.96, 1.04, 1.02],
        r1_factors: [1.00, 0.94, 1.06, 1.02],
        short_at_s: None,
        primary_book: "bms-01",
    },
    PresetSpec {
        id: "short",
        name: "外部短路保护",
        tag: "SCD 立即切断",
        description: "先以 2 A 正常放电，约 1.5 秒（仿真时间）时外部意外短路：电流瞬间冲到上百安，短路保护必须立刻断开。",
        expectation: "约 1.5 秒电流猛冲、端电压塌陷，随后很快切断并锁存 SCD；需要点「重新开始」复位。",
        mode: "discharge",
        current_a: 2.0,
        ambient_c: 25.0,
        default_speed: 1.0,
        socs: [0.80, 0.806, 0.792, 0.801],
        capacities: [2.0, 2.0, 2.0, 2.0],
        r0_factors: [1.00, 0.96, 1.04, 1.02],
        r1_factors: [1.00, 0.94, 1.06, 1.02],
        short_at_s: Some(1.5),
        primary_book: "course-09",
    },
];

fn preset_spec(id: &str) -> Result<&'static PresetSpec, String> {
    PRESETS
        .iter()
        .find(|preset| preset.id == id)
        .ok_or_else(|| format!("未知的物理仿真预设：{id}"))
}

pub fn presets() -> Vec<PhysicsPresetInfo> {
    PRESETS
        .iter()
        .map(|preset| PhysicsPresetInfo {
            id: preset.id,
            name: preset.name,
            tag: preset.tag,
            description: preset.description,
            expectation: preset.expectation,
            controls: PhysicsControls {
                mode: preset.mode.to_string(),
                current_a: preset.current_a,
                ambient_c: preset.ambient_c,
            },
            default_speed: preset.default_speed,
            capacity_ah: CAPACITY_AH,
            cell_count: CELL_COUNT,
            primary_book: preset.primary_book,
        })
        .collect()
}

fn raw_ocv(soc: f64) -> f64 {
    let s = soc.clamp(0.0, 1.0);
    3.2 + 0.8 * s + 0.20 * ((s - 0.05) * 30.0).tanh() + 0.05 * ((s - 0.90) * 15.0).tanh()
}

fn ocv_scale() -> (f64, f64) {
    let zero = raw_ocv(0.0);
    let one = raw_ocv(1.0);
    (zero, 1.19 / (one - zero))
}

fn ocv(soc: f64) -> f64 {
    let (zero, scale) = ocv_scale();
    let s = soc.clamp(0.0, 1.0);
    3.0 + (raw_ocv(s) - zero) * scale
}

fn docv_dsoc(soc: f64) -> f64 {
    let s = soc.clamp(0.0, 1.0);
    let (_, scale) = ocv_scale();
    let t1 = ((s - 0.05) * 30.0).tanh();
    let t2 = ((s - 0.90) * 15.0).tanh();
    (0.8 + 6.0 * (1.0 - t1 * t1) + 0.75 * (1.0 - t2 * t2)) * scale
}

fn temp_resistance_factor(temp_c: f64) -> f64 {
    (-0.022 * (temp_c - 25.0)).exp().clamp(0.4, 2.8)
}

fn limits() -> PhysicsLimits {
    PhysicsLimits {
        ovp_v: OVP_V,
        uvp_v: UVP_V,
        ocp_a: OCP_A,
        scd_a: SCD_A,
        ot_c: OT_C,
        ut_c: UT_C,
        cv_v: CV_LIMIT_V,
        balance_start_v: BALANCE_START_V,
        balance_delta_v: BALANCE_DELTA_V,
    }
}

#[derive(Clone, Debug)]
struct CellState {
    capacity_ah: f64,
    soc: f64,
    u_rc: f64,
    temp_c: f64,
    r0_25: f64,
    r1_25: f64,
    tau_25: f64,
    c_th: f64,
    r_th: f64,
}

impl CellState {
    fn r0(&self) -> f64 {
        self.r0_25 * temp_resistance_factor(self.temp_c)
    }

    fn advance(
        &mut self,
        current_discharge_a: f64,
        dt_s: f64,
        ambient_c: f64,
        r_th_scale: f64,
    ) -> (f64, f64, f64) {
        let factor = temp_resistance_factor(self.temp_c);
        let r0 = self.r0_25 * factor;
        let r1 = self.r1_25 * factor;
        let tau = self.tau_25 * factor;
        let a = (-dt_s / tau).exp();
        self.u_rc = a * self.u_rc + r1 * (1.0 - a) * current_discharge_a;
        self.soc = (self.soc
            - current_discharge_a * dt_s / (3600.0 * self.capacity_ah))
            .clamp(0.0, 1.0);
        let ocv_v = ocv(self.soc);
        let voltage = ocv_v - current_discharge_a * r0 - self.u_rc;
        let p_ohm = current_discharge_a * current_discharge_a * r0
            + (self.u_rc * self.u_rc) / r1;
        // Thermal demo convention: charge current = -discharge current.
        let p_rev = (self.temp_c + 273.15) * ENTROPIC_V_PER_K * (-current_discharge_a);
        let p_heat = p_ohm + p_rev;
        let cooling = (self.temp_c - ambient_c) / (self.r_th * r_th_scale);
        self.temp_c += dt_s * (p_heat - cooling) / self.c_th;
        (voltage, ocv_v, p_heat)
    }
}

#[derive(Clone, Debug)]
struct Ekf {
    soc: f64,
    urc: f64,
    p00: f64,
    p01: f64,
    p11: f64,
    q_soc: f64,
    q_urc: f64,
    r_meas: f64,
}

impl Ekf {
    fn new(soc0: f64) -> Self {
        Self {
            soc: soc0.clamp(0.0, 1.0),
            urc: 0.0,
            p00: 1.0e-2,
            p01: 0.0,
            p11: 1.0e-4,
            q_soc: 2.0e-6,
            q_urc: 1.0e-7,
            r_meas: 2.5e-5,
        }
    }

    fn update(&mut self, pack_current_discharge_a: f64, pack_avg_meas_v: f64, dt_s: f64) {
        if !pack_avg_meas_v.is_finite() || !pack_current_discharge_a.is_finite() {
            return;
        }
        let current_charge_a = -pack_current_discharge_a;
        let a = (-dt_s / TAU_25_S).exp();
        // Predict.
        self.soc = (self.soc + current_charge_a * dt_s / (3600.0 * CAPACITY_AH)).clamp(0.0, 1.0);
        self.urc = a * self.urc + R1_25_OHM * (1.0 - a) * current_charge_a;
        let p00 = self.p00 + self.q_soc;
        let p01 = a * self.p01;
        let p11 = a * a * self.p11 + self.q_urc;

        // Observation h(x) = OCV(soc) + I_charge * R0 + U_rc.
        let c0 = docv_dsoc(self.soc);
        let c1 = 1.0;
        let predicted = ocv(self.soc) + R0_25_OHM * current_charge_a + self.urc;
        let residual = pack_avg_meas_v - predicted;
        let s = c0 * c0 * p00 + 2.0 * c0 * c1 * p01 + c1 * c1 * p11 + self.r_meas;
        if s > 1.0e-12 && residual.is_finite() {
            let k0 = (p00 * c0 + p01 * c1) / s;
            let k1 = (p01 * c0 + p11 * c1) / s;
            self.soc = (self.soc + k0 * residual).clamp(0.0, 1.0);
            self.urc = (self.urc + k1 * residual).clamp(-0.8, 0.8);
            self.p00 = (p00 - k0 * (c0 * p00 + c1 * p01)).max(1.0e-12);
            self.p01 = p01 - k0 * (c0 * p01 + c1 * p11);
            self.p11 = (p11 - k1 * (c0 * p01 + c1 * p11)).max(1.0e-12);
        } else {
            self.p00 = p00;
            self.p01 = p01;
            self.p11 = p11;
        }
    }
}

#[derive(Clone, Debug)]
struct XorShift {
    state: u32,
}

impl XorShift {
    fn new(seed: u32) -> Self {
        Self { state: if seed == 0 { 0x9e3779b9 } else { seed } }
    }

    /// Returns a value in [-1, 1].
    fn noise(&mut self) -> f64 {
        let mut x = self.state;
        x ^= x << 13;
        x ^= x >> 17;
        x ^= x << 5;
        self.state = x;
        (x as f64 / u32::MAX as f64) * 2.0 - 1.0
    }
}

pub struct PhysicsSim {
    preset_id: String,
    preset_name: String,
    preset_summary: String,
    preset_expectation: String,
    primary_book: String,
    controls: PhysicsControls,
    time_s: f64,
    cells: [CellState; CELL_COUNT],
    ekf: Ekf,
    switch_commanded: bool,
    switch_closed: bool,
    switch_timer: f64,
    faults: BTreeSet<String>,
    ovp_timer: f64,
    uvp_timer: f64,
    ocp_timer: f64,
    ot_timer: f64,
    balancing: [bool; CELL_COUNT],
    short_active: bool,
    short_at_s: Option<f64>,
    short_triggered: bool,
    bms_state: &'static str,
    tick_accumulator: f64,
    measured_cells_v: [f64; CELL_COUNT],
    measured_current_a: f64,
    true_cells_v: [f64; CELL_COUNT],
    true_ocv_v: [f64; CELL_COUNT],
    pack_current_a: f64,
    heat_w: f64,
    rng: XorShift,
    injections: PhysicsInjections,
    freeze_frame: Option<FreezeFrameInfo>,
    measured_temp_max_c: f64,
    measured_temp_min_c: f64,
    afe: AnalogFrontEndConfig,
    afe_filtered_v: [f64; CELL_COUNT],
    afe_code: [u32; CELL_COUNT],
    afe_saturated: [bool; CELL_COUNT],
}

impl PhysicsSim {
    pub fn new_default() -> Self {
        Self::from_preset("discharge").expect("default preset exists")
    }

    pub fn from_preset(preset_id: &str) -> Result<Self, String> {
        let preset = preset_spec(preset_id)?;
        let ambient = preset.ambient_c;
        let cells = std::array::from_fn(|index| CellState {
            capacity_ah: preset.capacities[index],
            soc: preset.socs[index],
            u_rc: 0.0,
            temp_c: ambient,
            r0_25: R0_25_OHM * preset.r0_factors[index],
            r1_25: R1_25_OHM * preset.r1_factors[index],
            tau_25: TAU_25_S,
            c_th: C_TH_J_PER_K,
            r_th: R_TH_K_PER_W,
        });
        let true_cells_v = std::array::from_fn(|index| ocv(cells[index].soc));
        let true_ocv_v = true_cells_v;
        let avg_soc = cells.iter().map(|cell| cell.soc).sum::<f64>() / CELL_COUNT as f64;
        let afe = AnalogFrontEndConfig::default();
        let afe_filtered_v = std::array::from_fn(|index| true_cells_v[index] * afe.ratio());
        let mut sim = Self {
            preset_id: preset.id.to_string(),
            preset_name: preset.name.to_string(),
            preset_summary: preset.description.to_string(),
            preset_expectation: preset.expectation.to_string(),
            primary_book: preset.primary_book.to_string(),
            controls: PhysicsControls {
                mode: preset.mode.to_string(),
                current_a: preset.current_a,
                ambient_c: preset.ambient_c,
            },
            time_s: 0.0,
            cells,
            ekf: Ekf::new((avg_soc + 0.02).min(1.0)),
            switch_commanded: true,
            switch_closed: true,
            switch_timer: 0.0,
            faults: BTreeSet::new(),
            ovp_timer: 0.0,
            uvp_timer: 0.0,
            ocp_timer: 0.0,
            ot_timer: 0.0,
            balancing: [false; CELL_COUNT],
            short_active: false,
            short_at_s: preset.short_at_s,
            short_triggered: false,
            bms_state: if preset.mode == "charge" {
                "CHARGE"
            } else if preset.mode == "discharge" {
                "DISCHARGE"
            } else {
                "STANDBY"
            },
            tick_accumulator: 0.0,
            measured_cells_v: true_cells_v,
            measured_current_a: 0.0,
            true_cells_v,
            true_ocv_v,
            pack_current_a: 0.0,
            heat_w: 0.0,
            rng: XorShift::new(0x1234_5678),
            injections: PhysicsInjections::default(),
            freeze_frame: None,
            measured_temp_max_c: ambient,
            measured_temp_min_c: ambient,
            afe,
            afe_filtered_v,
            afe_code: [0; CELL_COUNT],
            afe_saturated: [false; CELL_COUNT],
        };
        // Take one clean measurement snapshot at t=0.
        sim.sample_measurements();
        Ok(sim)
    }

    pub fn set_controls(&mut self, mode: &str, current_a: f64, ambient_c: f64) -> Result<(), String> {
        if !matches!(mode, "discharge" | "charge" | "rest") {
            return Err(format!("未知工作模式：{mode}"));
        }
        if !current_a.is_finite() || !(0.0..=12.0).contains(&current_a) {
            return Err("设定电流必须是 0–12 A 的有限数".into());
        }
        if !ambient_c.is_finite() || !(0.0..=45.0).contains(&ambient_c) {
            return Err("环境温度必须在 0–45 °C 之间".into());
        }
        self.controls.mode = mode.to_string();
        self.controls.current_a = current_a;
        self.controls.ambient_c = ambient_c;
        Ok(())
    }

    pub fn set_injections(
        &mut self,
        cooling_loss: bool,
        temp_sensor_bias_c: f64,
        voltage_sensor_bias_v: f64,
        current_zero_bias_a: f64,
    ) -> Result<(), String> {
        if !temp_sensor_bias_c.is_finite() || !(-20.0..=20.0).contains(&temp_sensor_bias_c) {
            return Err("温度传感器偏置必须在 -20–20 °C 之间".into());
        }
        if !voltage_sensor_bias_v.is_finite() || !(-0.6..=0.6).contains(&voltage_sensor_bias_v) {
            return Err("电压采样偏置必须在 -0.60–0.60 V 之间".into());
        }
        if !current_zero_bias_a.is_finite() || !(-15.0..=15.0).contains(&current_zero_bias_a) {
            return Err("电流零点漂移必须在 -15–15 A 之间".into());
        }
        self.injections = PhysicsInjections {
            cooling_loss,
            temp_sensor_bias_c,
            voltage_sensor_bias_v,
            current_zero_bias_a,
        };
        Ok(())
    }

    pub fn set_analog_frontend(
        &mut self,
        r1_kohm: f64,
        r2_kohm: f64,
        rc_r_kohm: f64,
        rc_c_nf: f64,
        adc_bits: u32,
    ) -> Result<(), String> {
        if !r1_kohm.is_finite() || !(1.0..=1000.0).contains(&r1_kohm) {
            return Err("分压上臂电阻 R1 必须在 1–1000 kΩ 之间".into());
        }
        if !r2_kohm.is_finite() || !(1.0..=1000.0).contains(&r2_kohm) {
            return Err("分压下臂电阻 R2 必须在 1–1000 kΩ 之间".into());
        }
        if !rc_r_kohm.is_finite() || !(0.1..=1000.0).contains(&rc_r_kohm) {
            return Err("RC 滤波电阻必须在 0.1–1000 kΩ 之间".into());
        }
        if !rc_c_nf.is_finite() || !(1.0..=10000.0).contains(&rc_c_nf) {
            return Err("RC 滤波电容必须在 1–10000 nF 之间".into());
        }
        if !(8..=16).contains(&adc_bits) {
            return Err("ADC 分辨率必须在 8–16 bit 之间".into());
        }
        self.afe = AnalogFrontEndConfig {
            r1_kohm,
            r2_kohm,
            rc_r_kohm,
            rc_c_nf,
            adc_bits,
        };
        let ratio = self.afe.ratio();
        for index in 0..CELL_COUNT {
            self.afe_filtered_v[index] = self.true_cells_v[index] * ratio;
        }
        // Make new front-end settings visible immediately even while paused.
        self.sample_measurements();
        Ok(())
    }

    pub fn trigger_short(&mut self) -> Result<(), String> {
        if !self.faults.is_empty() {
            return Err("保护已经触发，请先重新开始".into());
        }
        self.short_active = true;
        self.short_triggered = true;
        self.advance_circuit(0.0);
        Ok(())
    }

    pub fn step(&mut self, real_dt_s: f64, speed: f64) -> Result<PhysicsFrame, String> {
        self.advance(real_dt_s, speed, None)?;
        Ok(self.frame())
    }

    // Interactive playback stops at cutoff. Offline experiments consume the full interval.
    pub fn step_live(&mut self, real_dt_s: f64, speed: f64) -> Result<Vec<PhysicsFrame>, String> {
        let mut frames = Vec::new();
        self.advance(real_dt_s, speed, Some(&mut frames))?;
        if frames.last().is_none_or(|last| last.time_s != self.time_s) {
            frames.push(self.frame());
        }
        Ok(frames)
    }

    fn advance(
        &mut self,
        real_dt_s: f64,
        speed: f64,
        mut events: Option<&mut Vec<PhysicsFrame>>,
    ) -> Result<(), String> {
        if !speed.is_finite() || !(0.5..=300.0).contains(&speed) {
            return Err("仿真速度必须在 0.5×–300× 之间".into());
        }
        if !real_dt_s.is_finite() || real_dt_s <= 0.0 {
            return Ok(());
        }
        let real_dt = real_dt_s.min(0.2);
        let mut remaining = real_dt * speed;
        while remaining > 1.0e-9 {
            let mut dt = remaining.min(MAX_SUBSTEP_S).min(BMS_TICK_S - self.tick_accumulator);
            if self.switch_closed != self.switch_commanded {
                dt = dt.min(self.switch_timer);
            }
            let was_closed = self.switch_closed;
            let was_short = self.short_active;
            let fault_count = self.faults.len();
            self.advance_substep(dt);
            remaining -= dt;
            if let Some(frames) = &mut events {
                if was_short != self.short_active || fault_count != self.faults.len() {
                    frames.push(self.frame());
                }
                if was_closed && !self.switch_closed {
                    break;
                }
            }
        }
        Ok(())
    }

    fn advance_substep(&mut self, dt: f64) {
        self.advance_circuit(dt);
        self.time_s += dt;
        // Integrate the entire mechanical delay under load, then refresh terminal values.
        if self.switch_closed != self.switch_commanded {
            self.switch_timer -= dt;
            if self.switch_timer <= 1.0e-12 {
                self.switch_closed = self.switch_commanded;
                self.switch_timer = 0.0;
                self.advance_circuit(0.0);
            }
        }
        self.tick_accumulator += dt;
        if self.tick_accumulator >= BMS_TICK_S - 1.0e-12 {
            self.tick_accumulator = 0.0;
            self.bms_tick();
        }
        // The preset connects the short immediately after the 1.5 s sample.
        if !self.short_triggered && self.faults.is_empty()
            && self.short_at_s.is_some_and(|at| self.time_s + 1.0e-12 >= at)
        {
            self.short_active = true;
            self.short_triggered = true;
            self.advance_circuit(0.0);
        }
    }

    fn advance_circuit(&mut self, dt: f64) {
        let r0_sum: f64 = self.cells.iter().map(|cell| cell.r0()).sum();
        let open_pack_v: f64 = self
            .cells
            .iter()
            .map(|cell| ocv(cell.soc) - cell.u_rc)
            .sum();

        let pack_current = if self.short_active && self.switch_closed {
            open_pack_v / (r0_sum + R_SHORT_OHM)
        } else if !self.switch_closed {
            0.0
        } else {
            match self.controls.mode.as_str() {
                "discharge" => self.controls.current_a.max(0.0),
                "charge" => self.charge_current_limit(),
                _ => 0.0,
            }
        };

        let r_th_scale = if self.injections.cooling_loss { 4.0 } else { 1.0 };
        let mut total_heat = 0.0;
        for (index, cell) in self.cells.iter_mut().enumerate() {
            let bleed = if self.balancing[index] && !self.short_active {
                BALANCE_CURRENT_A
            } else {
                0.0
            };
            let cell_current = pack_current + bleed;
            let (voltage, ocv_v, heat) =
                cell.advance(cell_current, dt, self.controls.ambient_c, r_th_scale);
            self.true_cells_v[index] = voltage;
            self.true_ocv_v[index] = ocv_v;
            total_heat += heat;
        }
        // Analog RC low-pass filter before the ADC: exact first-order step per substep.
        let ratio = self.afe.ratio();
        let tau = self.afe.tau_s();
        let alpha = if tau > 0.0 { 1.0 - (-dt / tau).exp() } else { 1.0 };
        for index in 0..CELL_COUNT {
            let target = self.true_cells_v[index] * ratio;
            self.afe_filtered_v[index] += (target - self.afe_filtered_v[index]) * alpha;
        }
        // Keep pack current as the current through the pack terminals.
        self.pack_current_a = pack_current;
        self.heat_w = total_heat;
    }

    fn charge_current_limit(&self) -> f64 {
        let requested = -self.controls.current_a.abs();
        let mut bound = f64::NEG_INFINITY;
        for cell in &self.cells {
            let r0 = cell.r0();
            let i_cv = (ocv(cell.soc) - cell.u_rc - CV_LIMIT_V) / r0;
            if i_cv > bound {
                bound = i_cv;
            }
        }
        // Voltage must stay below CV: discharge-positive current I >= bound.
        let current = requested.max(bound);
        if current > 0.0 || current > -0.005 {
            0.0
        } else {
            current
        }
    }

    fn sample_measurements(&mut self) {
        let ratio = self.afe.ratio();
        let vref = AFE_VREF_V;
        let levels = self.afe.adc_levels();
        for index in 0..CELL_COUNT {
            let noise_cell = self.rng.noise() * 0.0008;
            let raw_adc = self.afe_filtered_v[index] + noise_cell * ratio;
            self.afe_saturated[index] = raw_adc >= vref || raw_adc <= 0.0;
            let clamped = raw_adc.clamp(0.0, vref);
            let code = ((clamped / vref) * levels).round().clamp(0.0, levels) as u32;
            self.afe_code[index] = code;
            let quantized_adc = (code as f64 / levels) * vref;
            let bias = if index == 2 {
                self.injections.voltage_sensor_bias_v
            } else {
                0.0
            };
            self.measured_cells_v[index] = quantized_adc / ratio + bias;
        }
        self.measured_current_a = self.pack_current_a
            + self.injections.current_zero_bias_a
            + self.rng.noise() * 0.004;
    }

    fn debounce(timer: &mut f64, condition: bool, delay: f64) -> bool {
        if condition {
            *timer += BMS_TICK_S;
            if *timer >= delay - 1.0e-9 {
                *timer = delay;
                true
            } else {
                false
            }
        } else {
            *timer = 0.0;
            false
        }
    }

    fn bms_tick(&mut self) {
        self.sample_measurements();
        let measured_vmax = self.measured_cells_v.iter().copied().fold(f64::NEG_INFINITY, f64::max);
        let measured_vmin = self.measured_cells_v.iter().copied().fold(f64::INFINITY, f64::min);
        let temp_bias = self.injections.temp_sensor_bias_c;
        let temps: Vec<f64> = self
            .cells
            .iter()
            .map(|cell| cell.temp_c + temp_bias + self.rng.noise() * 0.05)
            .collect();
        let temp_max = temps.iter().copied().fold(f64::NEG_INFINITY, f64::max);
        let temp_min = temps.iter().copied().fold(f64::INFINITY, f64::min);
        self.measured_temp_max_c = temp_max;
        self.measured_temp_min_c = temp_min;
        let measured_current = self.measured_current_a;

        // EKF uses average cell voltage and measured pack current.
        let avg_v = self.measured_cells_v.iter().sum::<f64>() / CELL_COUNT as f64;
        self.ekf.update(measured_current, avg_v, BMS_TICK_S);

        let mut new_faults = Vec::new();
        if Self::debounce(&mut self.ovp_timer, measured_vmax >= OVP_V, OVP_DEBOUNCE_S) && !self.faults.contains("OVP") {
            new_faults.push("OVP");
        }
        if Self::debounce(&mut self.uvp_timer, measured_vmin <= UVP_V, UVP_DEBOUNCE_S) && !self.faults.contains("UVP") {
            new_faults.push("UVP");
        }
        if Self::debounce(
            &mut self.ocp_timer,
            measured_current > OCP_A && measured_current > 0.0,
            OCP_DEBOUNCE_S,
        ) && !self.faults.contains("OCP")
        {
            new_faults.push("OCP");
        }
        if Self::debounce(
            &mut self.ot_timer,
            temp_max > OT_C || temp_min < UT_C,
            OT_DEBOUNCE_S,
        ) && !self.faults.contains("OT")
        {
            new_faults.push("OT");
        }
        if measured_current > SCD_A && measured_current > 0.0 && !self.faults.contains("SCD") {
            new_faults.push("SCD");
        }
        for fault in new_faults {
            self.faults.insert(fault.to_string());
        }
        if self.freeze_frame.is_none() && !self.faults.is_empty() {
            self.freeze_frame = Some(self.freeze_snapshot());
        }

        if !self.faults.is_empty() {
            self.balancing = [false; CELL_COUNT];
            if self.switch_commanded {
                self.switch_commanded = false;
                self.switch_timer = ACTUATOR_DELAY_S;
            }
            self.bms_state = "FAULT";
            return;
        }

        let charging = self.controls.mode == "charge" && measured_current < -0.02;
        let can_balance = charging
            && measured_current < -0.02
            && measured_vmax >= BALANCE_START_V
            && (measured_vmax - measured_vmin) >= BALANCE_DELTA_V;
        for index in 0..CELL_COUNT {
            self.balancing[index] = can_balance
                && (self.measured_cells_v[index] - measured_vmin) >= BALANCE_DELTA_V;
        }
        let any_balance = self.balancing.iter().any(|flag| *flag);
        self.bms_state = if charging && any_balance {
            "BALANCE"
        } else if measured_current < -0.02 {
            "CHARGE"
        } else if measured_current > 0.02 {
            "DISCHARGE"
        } else {
            "STANDBY"
        };
    }

    fn freeze_snapshot(&self) -> FreezeFrameInfo {
        let soc_true = self.cells.iter().map(|cell| cell.soc).sum::<f64>() / CELL_COUNT as f64;
        let temp_max = self
            .cells
            .iter()
            .map(|cell| cell.temp_c)
            .fold(f64::NEG_INFINITY, f64::max);
        let temp_min = self
            .cells
            .iter()
            .map(|cell| cell.temp_c)
            .fold(f64::INFINITY, f64::min);
        FreezeFrameInfo {
            time_s: self.time_s,
            preset_name: self.preset_name.clone(),
            pack_v: self.true_cells_v.iter().sum(),
            pack_meas_v: self.measured_cells_v.iter().sum(),
            current_a: self.pack_current_a,
            measured_current_a: self.measured_current_a,
            temp_max_c: temp_max,
            temp_min_c: temp_min,
            measured_temp_max_c: self.measured_temp_max_c,
            measured_temp_min_c: self.measured_temp_min_c,
            soc_true,
            soc_est: self.ekf.soc,
            min_cell_v: self
                .true_cells_v
                .iter()
                .copied()
                .fold(f64::INFINITY, f64::min),
            max_cell_v: self
                .true_cells_v
                .iter()
                .copied()
                .fold(f64::NEG_INFINITY, f64::max),
            measured_min_cell_v: self
                .measured_cells_v
                .iter()
                .copied()
                .fold(f64::INFINITY, f64::min),
            measured_max_cell_v: self
                .measured_cells_v
                .iter()
                .copied()
                .fold(f64::NEG_INFINITY, f64::max),
            faults: self.faults.iter().cloned().collect(),
            injections: self.injections.clone(),
        }
    }

    fn dtc_list(&self) -> Vec<DiagnosticCode> {
        let mut list = Vec::new();
        for fault in &self.faults {
            let (code, name, detail) = match fault.as_str() {
                "OVP" => (
                    "P0A01",
                    "电芯过压保护 OVP",
                    "电芯采样电压达到 4.20 V 并持续 0.2 s，保护锁存并撤销开关命令。",
                ),
                "UVP" => (
                    "P0A02",
                    "电芯欠压保护 UVP",
                    "电芯采样电压降到 3.00 V 及以下并持续 0.2 s，保护锁存并撤销开关命令。",
                ),
                "OCP" => (
                    "P0A03",
                    "放电过流保护 OCP",
                    "放电电流采样值超过 10 A 并持续 0.2 s，保护锁存。",
                ),
                "SCD" => (
                    "P0A04",
                    "短路保护 SCD",
                    "电流采样值超过 25 A，短路保护立即锁存。",
                ),
                "OT" => (
                    "P0A05",
                    "电池温度保护 OT",
                    "采样温度超出 0–45 °C 并持续 0.2 s，保护锁存。",
                ),
                _ => ("P0A00", "未知保护故障", "保护已锁存。"),
            };
            list.push(DiagnosticCode {
                code,
                name,
                severity: "fault",
                status: "latched",
                detail: detail.to_string(),
            });
        }
        let inj = &self.injections;
        if inj.cooling_loss {
            list.push(DiagnosticCode {
                code: "P0B01",
                name: "散热回路异常",
                severity: "warn",
                status: "active",
                detail: "冷却失效注入：等效热阻变为 4 倍，电芯升温更快、更容易触发 OT。".into(),
            });
        }
        if inj.voltage_sensor_bias_v.abs() >= 0.005 {
            list.push(DiagnosticCode {
                code: "P0B02",
                name: "3 号电芯电压采样偏置",
                severity: "warn",
                status: "active",
                detail: format!(
                    "3 号电芯采样偏置 {:+.2} V；保护与 EKF 使用的是偏置后的电压。",
                    inj.voltage_sensor_bias_v
                ),
            });
        }
        if inj.temp_sensor_bias_c.abs() >= 0.5 {
            list.push(DiagnosticCode {
                code: "P0B03",
                name: "温度传感器偏置",
                severity: "warn",
                status: "active",
                detail: format!(
                    "全部温度采样偏置 {:+.0} °C；保护使用的是偏置后的温度。",
                    inj.temp_sensor_bias_c
                ),
            });
        }
        if inj.current_zero_bias_a.abs() >= 0.05 {
            list.push(DiagnosticCode {
                code: "P0B04",
                name: "电流传感器零点漂移",
                severity: "warn",
                status: "active",
                detail: format!(
                    "电流采样零点偏置 {:+.1} A；OCP/SCD 与 SOC 积分都受影响。",
                    inj.current_zero_bias_a
                ),
            });
        }
        if self.afe_saturated.iter().any(|flag| *flag) {
            let ratio = self.afe.ratio();
            list.push(DiagnosticCode {
                code: "P0B05",
                name: "模拟前端 ADC 饱和",
                severity: "warn",
                status: "active",
                detail: format!(
                    "分压/滤波输出超过 Vref {:.2} V，ADC 码值钳位在 {}；当前分压比 {:.3}，BMS 只能读到 {:.3} V。",
                    AFE_VREF_V,
                    self.afe.adc_levels() as u32,
                    ratio,
                    AFE_VREF_V / ratio
                ),
            });
        }
        list
    }

    fn analog_info(&self) -> AnalogFrontEndInfo {
        AnalogFrontEndInfo {
            config: self.afe.clone(),
            ratio: self.afe.ratio(),
            tau_s: self.afe.tau_s(),
            fc_hz: self.afe.fc_hz(),
            vref_v: AFE_VREF_V,
            adc_levels: self.afe.adc_levels() as u32,
            lsb_adc_v: self.afe.lsb_adc_v(),
            lsb_cell_v: self.afe.lsb_cell_v(),
            adc_filtered_v: self.afe_filtered_v.to_vec(),
            adc_code: self.afe_code.to_vec(),
            adc_saturated: self.afe_saturated.to_vec(),
        }
    }

    pub fn frame(&self) -> PhysicsFrame {
        let soc_true = self.cells.iter().map(|cell| cell.soc).sum::<f64>() / CELL_COUNT as f64;
        let soc_est = self.ekf.soc;
        let temp_max = self.cells.iter().map(|cell| cell.temp_c).fold(f64::NEG_INFINITY, f64::max);
        let temp_min = self.cells.iter().map(|cell| cell.temp_c).fold(f64::INFINITY, f64::min);
        let pack_v = self.true_cells_v.iter().sum::<f64>();
        let pack_ocv_v = self.true_ocv_v.iter().sum::<f64>();
        let pack_meas_v = self.measured_cells_v.iter().sum::<f64>();
        let setpoint = match self.controls.mode.as_str() {
            "discharge" => self.controls.current_a.abs(),
            "charge" => -self.controls.current_a.abs(),
            _ => 0.0,
        };
        PhysicsFrame {
            time_s: self.time_s,
            preset_id: self.preset_id.clone(),
            preset_name: self.preset_name.clone(),
            preset_summary: self.preset_summary.clone(),
            preset_expectation: self.preset_expectation.clone(),
            primary_book: self.primary_book.clone(),
            controls: self.controls.clone(),
            cell_true_v: self.true_cells_v.to_vec(),
            cell_meas_v: self.measured_cells_v.to_vec(),
            cell_ocv_v: self.true_ocv_v.to_vec(),
            cell_soc: self.cells.iter().map(|cell| cell.soc).collect(),
            cell_temp_c: self.cells.iter().map(|cell| cell.temp_c).collect(),
            balancing: self.balancing.to_vec(),
            pack_v,
            pack_ocv_v,
            pack_meas_v,
            current_a: self.pack_current_a,
            measured_current_a: self.measured_current_a,
            current_setpoint_a: setpoint,
            power_w: pack_v * self.pack_current_a,
            heat_w: self.heat_w,
            soc_true,
            soc_est,
            soc_error: soc_est - soc_true,
            temp_max_c: temp_max,
            temp_min_c: temp_min,
            ambient_c: self.controls.ambient_c,
            switch_commanded: self.switch_commanded,
            switch_closed: self.switch_closed,
            bms_state: self.bms_state.to_string(),
            bms_state_name: match self.bms_state {
                "INIT" => "启动自检",
                "STANDBY" => "待机",
                "CHARGE" => "充电中",
                "DISCHARGE" => "放电中",
                "BALANCE" => "充电均衡",
                "FAULT" => "故障保护",
                _ => "未知",
            }
            .to_string(),
            faults: self.faults.iter().cloned().collect(),
            short_active: self.short_active,
            limits: limits(),
            injections: self.injections.clone(),
            dtcs: self.dtc_list(),
            freeze_frame: self.freeze_frame.clone(),
            analog: self.analog_info(),
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn approx(actual: f64, expected: f64, tol: f64) {
        assert!(
            (actual - expected).abs() <= tol,
            "expected {expected} +/- {tol}, got {actual}"
        );
    }

    #[test]
    fn ocv_is_monotonic_and_within_safe_window() {
        let mut previous = ocv(0.0);
        approx(previous, 3.0, 0.02);
        for step in 1..=100 {
            let value = ocv(step as f64 / 100.0);
            assert!(value > previous, "OCV must rise with SOC");
            assert!(docv_dsoc(step as f64 / 100.0) > 0.0);
            previous = value;
        }
        approx(ocv(1.0), 4.19, 0.005);
    }

    #[test]
    fn discharge_sags_then_recovers_when_rested() {
        let mut sim = PhysicsSim::from_preset("discharge").unwrap();
        let initial = sim.frame();
        approx(initial.current_a, 0.0, 1e-9);
        let frame = sim.step(0.05, 60.0).unwrap();
        assert!(frame.current_a > 1.9 && frame.current_a < 2.1);
        assert!(frame.pack_v < frame.pack_ocv_v - 0.05);
        assert!(frame.soc_true < 0.8001);
        assert!(frame.cell_temp_c.iter().all(|temp| *temp > 25.0));
        // After load goes to zero the polarization decays and voltage rebounds.
        sim.set_controls("rest", 2.0, 25.0).unwrap();
        let mut rested = frame.clone();
        for _ in 0..60 {
            rested = sim.step(0.05, 20.0).unwrap();
        }
        approx(rested.current_a, 0.0, 1e-9);
        assert!(rested.pack_v > frame.pack_v + 0.01);
    }

    #[test]
    fn cc_cv_charge_respects_voltage_limit_and_taper() {
        let mut sim = PhysicsSim::from_preset("charge").unwrap();
        let mut max_v: f64 = 0.0;
        let mut last_current = 0.0;
        for _ in 0..3000 {
            let frame = sim.step(0.05, 60.0).unwrap(); // 9000 s simulated
            max_v = max_v.max(frame.cell_true_v.iter().copied().fold(f64::NEG_INFINITY, f64::max));
            last_current = frame.current_a;
            assert!(frame.faults.is_empty(), "CC-CV should avoid OVP: {:?}", frame.faults);
            if frame.soc_true > 0.985 && frame.current_a.abs() < 0.02 {
                break;
            }
        }
        let final_frame = sim.frame();
        assert!(max_v <= CV_LIMIT_V + 0.012, "max cell voltage {max_v}");
        assert!(final_frame.soc_true > 0.95, "soc {}", final_frame.soc_true);
        assert!(last_current > -0.2, "charge current should taper, got {last_current}");
        assert!(final_frame.faults.is_empty());
    }

    #[test]
    fn weak_cell_triggers_uvp_and_latches() {
        let mut sim = PhysicsSim::from_preset("weak_cell").unwrap();
        let mut fault_frame = None;
        for _ in 0..2000 {
            let frame = sim.step(0.05, 60.0).unwrap();
            if frame.faults.iter().any(|fault| fault == "UVP") {
                fault_frame = Some(frame);
                break;
            }
        }
        let hit = fault_frame.expect("weak cell should trigger UVP");
        assert!(hit.faults.contains(&"UVP".to_string()));
        assert!(hit.cell_soc[2] < hit.cell_soc[0]);
        for _ in 0..40 {
            let frame = sim.step(0.05, 20.0).unwrap();
            assert!(frame.faults.contains(&"UVP".to_string()));
            assert!(!frame.switch_commanded);
            approx(frame.current_a, 0.0, 1e-9);
            assert!(!frame.switch_closed, "actuator should open after delay");
        }
        let reset = PhysicsSim::from_preset("weak_cell").unwrap().frame();
        assert!(reset.faults.is_empty());
        assert!(reset.switch_closed);
    }

    #[test]
    fn short_circuit_produces_large_spike_then_scd_cutoff() {
        let mut sim = PhysicsSim::from_preset("short").unwrap();
        let mut peak: f64 = 0.0;
        let mut hit_scd = false;
        for _ in 0..120 {
            let frame = sim.step(0.05, 1.0).unwrap();
            peak = peak.max(frame.current_a.abs());
            if frame.faults.iter().any(|fault| fault == "SCD") {
                hit_scd = true;
            }
        }
        assert!(hit_scd, "expected SCD fault, peak current was {peak}");
        assert!(peak > SCD_A, "peak current {peak} A should exceed SCD threshold");
        let end = sim.frame();
        assert!(end.faults.contains(&"SCD".to_string()));
        approx(end.current_a, 0.0, 1e-9);
        assert!(!end.switch_commanded);
        assert!(!end.switch_closed);
        assert!(end.pack_v > 12.0, "open-circuit voltage should recover after cutoff");
    }

    #[test]
    fn high_rate_heats_and_cold_has_more_sag() {
        let mut hot = PhysicsSim::from_preset("high_rate").unwrap();
        let mut peak_temp: f64 = 0.0;
        for _ in 0..400 {
            let frame = hot.step(0.05, 30.0).unwrap();
            peak_temp = peak_temp.max(frame.temp_max_c);
            if !frame.faults.is_empty() {
                break;
            }
        }
        assert!(peak_temp > 26.0, "temperature should rise, got {peak_temp}");
        assert!(hot.frame().heat_w > 0.0);

        let mut warm = PhysicsSim::from_preset("discharge").unwrap();
        let mut cold = PhysicsSim::from_preset("cold").unwrap();
        let warm_frame = warm.step(0.05, 10.0).unwrap();
        let cold_frame = cold.step(0.05, 10.0).unwrap();
        assert!(
            cold_frame.pack_v < warm_frame.pack_v - 0.04,
            "cold {} vs warm {}",
            cold_frame.pack_v,
            warm_frame.pack_v
        );
        assert!(cold_frame.temp_min_c < 2.0);
    }

    #[test]
    fn ekf_tracks_true_soc_after_initial_offset() {
        let mut sim = PhysicsSim::from_preset("discharge").unwrap();
        let initial = sim.frame();
        assert!((initial.soc_est - initial.soc_true).abs() > 0.015);
        let mut last = initial;
        for _ in 0..400 {
            last = sim.step(0.05, 30.0).unwrap();
            if !last.faults.is_empty() {
                break;
            }
        }
        assert!(
            (last.soc_est - last.soc_true).abs() < 0.03,
            "EKF estimate {} vs true {}",
            last.soc_est,
            last.soc_true
        );
    }

    #[test]
    fn controls_and_preset_validation_reject_bad_input() {
        assert!(PhysicsSim::from_preset("missing").is_err());
        let mut sim = PhysicsSim::new_default();
        assert!(sim.set_controls("boom", 2.0, 25.0).is_err());
        assert!(sim.set_controls("discharge", -1.0, 25.0).is_err());
        assert!(sim.set_controls("discharge", 20.0, 25.0).is_err());
        assert!(sim.set_controls("discharge", 2.0, 80.0).is_err());
        assert!(sim.step(0.05, 0.0).is_err());
        assert!(sim.step(f64::NAN, 1.0).is_ok());
        assert!(sim.set_controls("rest", 2.0, 25.0).is_ok());
        assert!(presets().len() == 6);
    }

    #[test]
    fn fault_injection_validation_and_false_ocp() {
        let mut sim = PhysicsSim::new_default();
        assert!(sim.set_injections(false, 25.0, 0.0, 0.0).is_err());
        assert!(sim.set_injections(false, 0.0, 0.7, 0.0).is_err());
        assert!(sim.set_injections(false, 0.0, 0.0, f64::NAN).is_err());
        assert!(sim.set_injections(false, 0.0, 0.0, 16.0).is_err());
        sim.set_injections(false, 0.0, 0.0, 8.5).unwrap();
        assert!(sim.frame().freeze_frame.is_none());
        let frame = sim.step(0.05, 60.0).unwrap();
        assert!(frame.faults.contains(&"OCP".to_string()), "faults {:?}", frame.faults);
        assert!(frame.dtcs.iter().any(|d| d.code == "P0A03" && d.status == "latched"));
        assert!(frame.dtcs.iter().any(|d| d.code == "P0B04" && d.status == "active"));
        let freeze = frame.freeze_frame.expect("freeze frame captured on trip");
        assert!(freeze.measured_current_a > 10.0, "measured {}", freeze.measured_current_a);
        assert!(freeze.current_a < 3.0, "true current {}", freeze.current_a);
    }

    #[test]
    fn voltage_bias_triggers_false_ovp_with_freeze_frame() {
        let mut sim = PhysicsSim::from_preset("discharge").unwrap();
        sim.set_injections(false, 0.0, 0.34, 0.0).unwrap();
        let frame = sim.step(0.05, 60.0).unwrap();
        assert!(frame.faults.contains(&"OVP".to_string()), "faults {:?}", frame.faults);
        assert!(frame.dtcs.iter().any(|d| d.code == "P0A01"));
        let freeze = frame.freeze_frame.expect("freeze frame");
        assert!(freeze.measured_max_cell_v > 4.2);
        assert!(freeze.max_cell_v < 4.05);
        assert!(freeze.injections.voltage_sensor_bias_v > 0.3);
    }

    #[test]
    fn temp_bias_and_cooling_loss_are_diagnosed() {
        let mut sim = PhysicsSim::from_preset("discharge").unwrap();
        sim.set_controls("discharge", 2.0, 30.0).unwrap();
        sim.set_injections(false, 20.0, 0.0, 0.0).unwrap();
        let frame = sim.step(0.05, 60.0).unwrap();
        assert!(frame.faults.contains(&"OT".to_string()), "faults {:?}", frame.faults);
        assert!(frame.temp_max_c < 35.0, "true temp {}", frame.temp_max_c);
        let freeze = frame.freeze_frame.expect("freeze frame");
        assert!(freeze.measured_temp_max_c > 45.0);
        assert!(frame.dtcs.iter().any(|d| d.code == "P0A05"));
        assert!(frame.dtcs.iter().any(|d| d.code == "P0B03"));

        let mut normal = PhysicsSim::from_preset("high_rate").unwrap();
        let mut hot = PhysicsSim::from_preset("high_rate").unwrap();
        hot.set_injections(true, 0.0, 0.0, 0.0).unwrap();
        for _ in 0..40 {
            normal.step(0.05, 60.0).unwrap();
            hot.step(0.05, 60.0).unwrap();
        }
        let nf = normal.frame();
        let hf = hot.frame();
        assert!(
            hf.temp_max_c > nf.temp_max_c + 0.3,
            "cooling loss should heat faster: {} vs {}",
            hf.temp_max_c,
            nf.temp_max_c
        );
        assert!(hf.dtcs.iter().any(|d| d.code == "P0B01" && d.status == "active"));
    }

    #[test]
    fn live_fast_forward_preserves_short_trip_and_cutoff() {
        let mut sim = PhysicsSim::from_preset("short").unwrap();
        let frames = sim.step_live(0.2, 240.0).unwrap();
        assert_eq!(frames.len(), 3);
        let (short, trip, open) = (&frames[0], &frames[1], &frames[2]);
        approx(short.time_s, 1.5, 1e-9);
        assert!(short.short_active && short.current_a > SCD_A && short.faults.is_empty());
        approx(trip.time_s, 1.6, 1e-9);
        assert!(!trip.switch_commanded && trip.switch_closed && trip.current_a > SCD_A);
        assert!(trip.faults.iter().any(|code| code == "SCD"));
        approx(open.time_s - trip.time_s, ACTUATOR_DELAY_S, 1e-9);
        assert!(trip.measured_current_a > SCD_A);
        assert_eq!(open.measured_current_a, trip.measured_current_a);
        assert!(!open.switch_closed && open.current_a == 0.0 && open.soc_true < trip.soc_true);
        approx(sim.step_live(0.1, 1.0).unwrap()[0].time_s, 1.73, 1e-9);
    }

    #[test]
    fn uneven_refresh_intervals_keep_protection_on_clock() {
        let mut sim = PhysicsSim::from_preset("short").unwrap();
        for _ in 0..100 {
            let frames = sim.step_live(0.017, 1.0).unwrap();
            let last = frames.last().unwrap();
            if !last.switch_closed {
                approx(last.freeze_frame.as_ref().unwrap().time_s, 1.6, 1e-9);
                approx(last.time_s, 1.63, 1e-9);
                return;
            }
        }
        panic!("short did not disconnect");
    }

    #[test]
    fn fast_and_slow_stepping_is_deterministic() {
        let mut a = PhysicsSim::from_preset("discharge").unwrap();
        let mut b = PhysicsSim::from_preset("discharge").unwrap();
        for _ in 0..60 {
            a.step(0.01, 60.0).unwrap();
        }
        for _ in 0..10 {
            b.step(0.06, 60.0).unwrap();
        }
        let fa = a.frame();
        let fb = b.frame();
        approx(fa.time_s, fb.time_s, 1e-6);
        approx(fa.soc_true, fb.soc_true, 1e-9);
        approx(fa.current_a, fb.current_a, 1e-9);
        approx(fa.pack_v, fb.pack_v, 1e-6);
    }

    #[test]
    fn analog_frontend_divider_and_adc_quantization_affect_measurements() {
        let mut sim = PhysicsSim::from_preset("discharge").unwrap();
        let f0 = sim.frame();
        let a0 = &f0.analog;
        approx(a0.config.r1_kohm, 30.0, 1e-9);
        approx(a0.config.r2_kohm, 20.0, 1e-9);
        approx(a0.config.rc_r_kohm, 10.0, 1e-9);
        approx(a0.config.rc_c_nf, 100.0, 1e-9);
        assert_eq!(a0.config.adc_bits, 16);
        approx(a0.ratio, 0.4, 1e-9);
        approx(a0.tau_s, 0.001, 1e-12);
        approx(a0.fc_hz, 159.154943, 1e-4);
        approx(a0.lsb_adc_v, 3.3 / 65535.0, 1e-12);
        assert!(a0.lsb_cell_v < 0.0002);
        for index in 0..CELL_COUNT {
            let reconstructed = a0.adc_code[index] as f64 / a0.adc_levels as f64 * 3.3 / a0.ratio;
            approx(f0.cell_meas_v[index], reconstructed, 1e-9);
        }

        // 10-bit ADC gives a coarse cell-side LSB and visible quantization error.
        sim.set_analog_frontend(30.0, 20.0, 10.0, 100.0, 10).unwrap();
        let f1 = sim.frame();
        let lsb_cell_10 = (3.3 / 1023.0) / 0.4;
        approx(f1.analog.lsb_cell_v, lsb_cell_10, 1e-9);
        assert!(f1.analog.lsb_cell_v > 0.008);
        for index in 0..CELL_COUNT {
            let error = (f1.cell_meas_v[index] - f1.cell_true_v[index]).abs();
            assert!(error <= lsb_cell_10 * 0.5 + 0.0009, "10-bit error {error}");
            let reconstructed = f1.analog.adc_code[index] as f64 / 1023.0 * 3.3 / 0.4;
            approx(f1.cell_meas_v[index], reconstructed, 1e-9);
        }

        // Changing the divider ratio changes ADC full-scale mapping and cell-side LSB.
        sim.set_analog_frontend(10.0, 20.0, 10.0, 100.0, 10).unwrap();
        let f2 = sim.frame();
        approx(f2.analog.ratio, 20.0 / 30.0, 1e-9);
        let lsb_cell_new = (3.3 / 1023.0) / (20.0 / 30.0);
        approx(f2.analog.lsb_cell_v, lsb_cell_new, 1e-9);
        for index in 0..CELL_COUNT {
            let error = (f2.cell_meas_v[index] - f2.cell_true_v[index]).abs();
            assert!(error <= lsb_cell_new * 0.5 + 0.0009, "divider error {error}");
        }

        // Too small R1 + large R2 saturates the ADC: every cell reads the clamped full-scale voltage.
        sim.set_analog_frontend(10.0, 100.0, 10.0, 100.0, 12).unwrap();
        let f3 = sim.frame();
        assert!(f3.analog.adc_saturated.iter().all(|flag| *flag));
        assert!(f3.analog.adc_code.iter().all(|code| *code == f3.analog.adc_levels));
        let clamped_cell_v = 3.3 / (100.0 / 110.0);
        for index in 0..CELL_COUNT {
            approx(f3.cell_meas_v[index], clamped_cell_v, 1e-9);
            assert!(f3.cell_meas_v[index] < f3.cell_true_v[index] - 0.1);
        }
        assert!(f3.dtcs.iter().any(|d| d.code == "P0B05" && d.status == "active"));

        assert!(sim.set_analog_frontend(0.0, 20.0, 10.0, 100.0, 12).is_err());
        assert!(sim.set_analog_frontend(30.0, f64::NAN, 10.0, 100.0, 12).is_err());
        assert!(sim.set_analog_frontend(30.0, 20.0, 0.0, 100.0, 12).is_err());
        assert!(sim.set_analog_frontend(30.0, 20.0, 10.0, 0.0, 12).is_err());
        assert!(sim.set_analog_frontend(30.0, 20.0, 10.0, 100.0, 7).is_err());
        assert!(sim.set_analog_frontend(30.0, 20.0, 10.0, 100.0, 17).is_err());
    }

    #[test]
    fn analog_rc_filter_lags_bms_measurement_during_load_step() {
        let mut fast = PhysicsSim::from_preset("discharge").unwrap();
        let fast_frame = fast.step(0.05, 2.0).unwrap(); // 0.1 s simulated, default tau = 1 ms
        assert!((fast_frame.cell_meas_v[0] - fast_frame.cell_true_v[0]).abs() < 0.003);

        let mut slow = PhysicsSim::from_preset("discharge").unwrap();
        slow.set_analog_frontend(30.0, 20.0, 100.0, 1000.0, 16).unwrap(); // tau = 100 ms
        approx(slow.frame().analog.tau_s, 0.1, 1e-9);
        let lag_frame = slow.step(0.05, 2.0).unwrap(); // load turns on, 0.1 s simulated = 1 tau
        let lag = lag_frame.cell_meas_v[0] - lag_frame.cell_true_v[0];
        assert!(lag > 0.015, "slow RC should lag the true sag, measured-true = {lag}");
        let target_adc = lag_frame.cell_true_v[0] * lag_frame.analog.ratio;
        assert!(
            lag_frame.analog.adc_filtered_v[0] > target_adc + 0.015 * lag_frame.analog.ratio,
            "filtered {} vs target {}",
            lag_frame.analog.adc_filtered_v[0],
            target_adc
        );

        // After many time constants the RC output catches up and BMS measurement tracks truth again.
        let settled = slow.step(0.05, 60.0).unwrap();
        assert!((settled.cell_meas_v[0] - settled.cell_true_v[0]).abs() < 0.003);
        let settled_target = settled.cell_true_v[0] * settled.analog.ratio;
        assert!((settled.analog.adc_filtered_v[0] - settled_target).abs() < 0.002 * settled.analog.ratio);
    }
}
