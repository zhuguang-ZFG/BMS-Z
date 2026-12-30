#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod learning;
mod library;
mod physics;
mod sim;
mod testing;

use library::{ChapterDetail, LibraryIndex, SearchHit};
use learning::{LearningCheckResult, LearningOverview, LearningState, QuizResult};
use physics::{PhysicsFrame, PhysicsPresetInfo};
use sim::{RunResponse, ScenarioInfo};
use testing::{TestPlanInfo, TestReport};
use std::sync::Mutex;

struct PhysicsState {
    sim: Mutex<physics::PhysicsSim>,
}

impl Default for PhysicsState {
    fn default() -> Self {
        Self {
            sim: Mutex::new(physics::PhysicsSim::new_default()),
        }
    }
}

#[tauri::command(rename_all = "snake_case")]
fn list_scenarios() -> Vec<ScenarioInfo> {
    sim::scenarios()
}

#[tauri::command(rename_all = "snake_case")]
fn run_scenario(scenario: String) -> Result<RunResponse, String> {
    sim::run_builtin(&scenario)
}

#[tauri::command(rename_all = "snake_case")]
fn replay_input(raw_json: String, file_name: Option<String>) -> Result<RunResponse, String> {
    sim::run_custom(&raw_json, file_name.as_deref())
}

#[tauri::command(rename_all = "snake_case")]
fn library_index() -> LibraryIndex {
    library::library_index()
}

#[tauri::command(rename_all = "snake_case")]
fn library_chapter(chapter_id: String) -> Result<ChapterDetail, String> {
    library::library_chapter(&chapter_id)
}

#[tauri::command(rename_all = "snake_case")]
fn search_library(query: String) -> Vec<SearchHit> {
    library::search_library(&query)
}

#[tauri::command(rename_all = "snake_case")]
fn physics_presets() -> Vec<PhysicsPresetInfo> {
    physics::presets()
}

#[tauri::command(rename_all = "snake_case")]
fn physics_reset(preset: String, state: tauri::State<'_, PhysicsState>) -> Result<PhysicsFrame, String> {
    let mut guard = state.sim.lock().map_err(|_| "物理仿真状态锁失败".to_string())?;
    *guard = physics::PhysicsSim::from_preset(&preset)?;
    Ok(guard.frame())
}

#[tauri::command(rename_all = "snake_case")]
fn physics_set_controls(
    mode: String,
    current_a: f64,
    ambient_c: f64,
    state: tauri::State<'_, PhysicsState>,
) -> Result<(), String> {
    let mut guard = state.sim.lock().map_err(|_| "物理仿真状态锁失败".to_string())?;
    guard.set_controls(&mode, current_a, ambient_c)
}

#[tauri::command(rename_all = "snake_case")]
fn physics_step(
    real_dt_s: f64,
    speed: f64,
    state: tauri::State<'_, PhysicsState>,
) -> Result<Vec<PhysicsFrame>, String> {
    let mut guard = state.sim.lock().map_err(|_| "物理仿真状态锁失败".to_string())?;
    guard.step_live(real_dt_s, speed)
}

#[tauri::command(rename_all = "snake_case")]
fn physics_trigger_short(state: tauri::State<'_, PhysicsState>) -> Result<PhysicsFrame, String> {
    let mut guard = state.sim.lock().map_err(|_| "物理仿真状态锁失败".to_string())?;
    guard.trigger_short()?;
    Ok(guard.frame())
}

#[tauri::command(rename_all = "snake_case")]
fn physics_set_analog(
    r1_kohm: f64,
    r2_kohm: f64,
    rc_r_kohm: f64,
    rc_c_nf: f64,
    adc_bits: u32,
    state: tauri::State<'_, PhysicsState>,
) -> Result<PhysicsFrame, String> {
    let mut guard = state.sim.lock().map_err(|_| "物理仿真状态锁失败".to_string())?;
    guard.set_analog_frontend(r1_kohm, r2_kohm, rc_r_kohm, rc_c_nf, adc_bits)?;
    Ok(guard.frame())
}

#[tauri::command(rename_all = "snake_case")]
fn physics_set_injections(
    cooling_loss: bool,
    temp_sensor_bias_c: f64,
    voltage_sensor_bias_v: f64,
    current_zero_bias_a: f64,
    state: tauri::State<'_, PhysicsState>,
) -> Result<PhysicsFrame, String> {
    let mut guard = state.sim.lock().map_err(|_| "物理仿真状态锁失败".to_string())?;
    guard.set_injections(
        cooling_loss,
        temp_sensor_bias_c,
        voltage_sensor_bias_v,
        current_zero_bias_a,
    )?;
    Ok(guard.frame())
}

#[tauri::command(rename_all = "snake_case")]
fn learning_overview(
    app: tauri::AppHandle,
    learning: tauri::State<'_, LearningState>,
) -> Result<LearningOverview, String> {
    learning.overview(&app)
}

#[tauri::command(rename_all = "snake_case")]
fn learning_check(
    lesson_id: String,
    step_id: String,
    physics: tauri::State<'_, PhysicsState>,
    learning: tauri::State<'_, LearningState>,
    app: tauri::AppHandle,
) -> Result<LearningCheckResult, String> {
    let frame = {
        let guard = physics
            .sim
            .lock()
            .map_err(|_| "物理仿真状态锁失败".to_string())?;
        guard.frame()
    };
    learning.check_step(&app, &frame, &lesson_id, &step_id)
}

#[tauri::command(rename_all = "snake_case")]
fn learning_answer(
    lesson_id: String,
    step_id: String,
    option_index: usize,
    learning: tauri::State<'_, LearningState>,
    app: tauri::AppHandle,
) -> Result<QuizResult, String> {
    learning.answer_quiz(&app, &lesson_id, &step_id, option_index)
}

#[tauri::command(rename_all = "snake_case")]
fn learning_restart(
    lesson_id: String,
    learning: tauri::State<'_, LearningState>,
    app: tauri::AppHandle,
) -> Result<Vec<String>, String> {
    learning.restart_lesson(&app, &lesson_id)
}

#[tauri::command(rename_all = "snake_case")]
fn testing_plans() -> Vec<TestPlanInfo> {
    testing::plans()
}

#[tauri::command(rename_all = "snake_case")]
fn testing_run(plan_id: String) -> Result<TestReport, String> {
    testing::run_plan(&plan_id)
}

#[tauri::command(rename_all = "snake_case")]
fn app_info() -> serde_json::Value {
    serde_json::json!({
        "name": "BMS-Sim",
        "version": env!("CARGO_PKG_VERSION"),
        "engine": "Rust",
        "model": sim::MODEL,
        "input_schema": sim::INPUT_SCHEMA
    })
}

#[tauri::command(rename_all = "snake_case")]
fn save_export(
    default_name: String,
    contents: String,
    kind: String,
) -> Result<Option<String>, String> {
    let mut dialog = rfd::FileDialog::new().set_file_name(&default_name);
    dialog = match kind.as_str() {
        "csv" => dialog.add_filter("CSV 表格", &["csv"]),
        "json" => dialog.add_filter("JSON 文件", &["json"]),
        _ => dialog,
    };
    let Some(path) = dialog.save_file() else {
        return Ok(None);
    };
    std::fs::write(&path, contents.as_bytes()).map_err(|error| format!("写入失败：{error}"))?;
    Ok(Some(path.to_string_lossy().into_owned()))
}

fn main() {
    tauri::Builder::default()
        .manage(PhysicsState::default())
        .manage(LearningState::default())
        .invoke_handler(tauri::generate_handler![
            list_scenarios,
            run_scenario,
            replay_input,
            app_info,
            save_export,
            library_index,
            library_chapter,
            search_library,
            physics_presets,
            physics_reset,
            physics_set_controls,
            physics_step,
            physics_trigger_short,
            physics_set_injections,
            physics_set_analog,
            learning_overview,
            learning_check,
            learning_answer,
            learning_restart,
            testing_plans,
            testing_run
        ])
        .run(tauri::generate_context!())
        .expect("failed to run BMS-Z virtual 4S simulator");
}
