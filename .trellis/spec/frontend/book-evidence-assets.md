# Book Evidence Assets

## Whiteboard video publication

- Batch two uses `assets/whiteboard/reference-labs-02/` and adds two scenes,
  a 60-second collection and independent fixed-caption/audio downloads. Keep
  its stage-six narration and stage-seven merge receipts separate from batch one.
  Publish through the explicit allowlist to `batch-02.html` / `batch-02-scenes.html`;
  the five-scene registry must route each scene to its own accepted collection.
  Full merged subtitles have 1 ms gaps between adjacent cues to avoid simultaneous
  captions on exact Edge seeks. Preserve cue onsets and approved single-scene files.
  Source geometry/scales and separate clipping illustration belong in native captions.

- Source PNG/annotations/MP4/subtitles live in `assets/whiteboard/reference-labs/`
  and `assets/whiteboard/reference-labs-02/`.
  Published videos require the stage-six and stage-seven hash receipts. Normal
  builds must not depend on the cloned skill, its Python environment or video rendering.
- `docs/.vitepress/whiteboard-media.mjs` verifies accepted hashes and synchronizes
  the explicit delivery allowlist into `docs/public/whiteboard-media/`, plus five
  static PNGs into the volume asset directories. Do not publish review screenshots,
  editor files, source generators or intermediate videos.
- Manuscripts use a native static `figure data-whiteboard="scene-*"`, explanatory
  alt/caption and retrieval question. Only the website transformation injects
  a native details/video player with `controls`, `playsinline`, `preload="none"`
  and Chinese VTT. Never autoplay or hide the static explanation behind JavaScript.
  PDF, EPUB and standalone book HTML retain the static figure and online link.
- Check source/copy equality, stage receipt hashes, both volume transformations,
  actual subpath playback and captions, no-JS/narrow/print layouts and EPUB/PDF
  stills. Stage reviewers are not publication reviewers; report actual validation.
- Narrated derivatives use `review/voice/render.json` hashes and retain the
  accepted silent originals. Verify narration text/cue hashes before publishing;
  require an explicit six-file narrated allowlist. Keep Mandarin voice disclosure,
  Chinese VTT and a downloadable burned-caption version. Voice windows must fit
  the original cue timing without truncating speech; verify AAC presence, original
  visual packet equality for soft-caption derivatives, and playback with audio.

## Reference-driven runnable experiments

- `tools/sync_reference_evidence.py --write` derives three BMS JSON reports,
  chapter evidence blocks (tables and answers), and the identifiability SVG.
  `--check` is non-mutating and fails on stale output or missing/duplicate/reversed
  markers. Both BMS checks and unified book preflight enforce it. Runtime library
  versions do not belong in canonical artifact comparisons; numeric serialization
  removes insignificant platform math differences while computations keep precision.
- SOP uses a stated linear OCV, fixed positive RC parameters, discharge magnitude
  d >= 0 and initial polarization <= 0. It checks t=0 and the full continuous
  window, uses an upper bound on RC resistor heat, and enumerates 32 scenarios.
  A temperature upper-bound failure is not a measured violation. Zero-current
  infeasibility is distinct from a certified 0 A; constant current is not constant
  power. Do not generalize corner samples to continuous uncertainty certification.
- Identifiability freezes candidates before independent holdout scoring. Short
  pulses hide R1 differences at the declared noise scale; a local normalized
  sensitivity or profile is neither global uniqueness nor a confidence region.
  Keep the original HPPC experiment's different parameters separate.
- Precharge replay is an independent synthetic module, not production firmware.
  Threshold equality fails closing permission; deadline equality means timeout.
  Feedback must postdate its command; resetting a fault requires a post-fault
  snapshot, request off and open feedback. Malformed measurements de-energize
  commands. First fault evidence is frozen; a live bus does not identify a weld.
- The two nonideal analog labs use shared JSON configs and standalone stdlib
  behavioral models, not vendor macro models. Generate/check with
  `analog/scripts/build_nonideal_labs.py`, then rebuild the five lab packages.
  Separate probe indication error from loading, small-signal gain from slew
  limitation, and simulation from the blank hardware measurement records.

## Circuit and answer consistency

- At 2.048 V full scale, a 16-bit half LSB is 15.625 uV. For 150 nF and
  1 ms hold, the droop-only leakage ceiling is 2.34375 nA; full-scale acquisition
  needs ln(2^17) time constants, or 2.2094 ms at 1.25 kohm. Separate each
  contribution from the combined guaranteed error budget.
- Capacity mismatch alone is not a per-cycle charge loss. Unity-efficiency
  10/9.9 Ah cells discharged and recharged by the same 9.9 Ah return to their
  initial top balance. Budget measured efficiency, self-discharge and parasitic
  differences, plus initial imbalance recovery over a stated deadline.
- With balancing current 180 mA and R1=15 mohm, the equilibrated incremental
  polarization is 2.7 mV. The 18 mV ohmic path drop disappears on switch-off;
  it must not become a 45 s RC tail. Keep previous pack-current polarization,
  input filtering and switch settling separate. Update curriculum, figure source,
  animation, stills, print copy, captions, demo and answer together.
- With an ideal pack voltage source suppressed, insulation paths Rb, R+ and
  R- are parallel. C_Y is the total rail-to-chassis capacitance. For Rb=100 kohm,
  C_Y=1 uF, 5 tau is 0.416667/0.142857/0.166667 s for the published A/B/C cases;
  0.5 s is an envelope, not those exact case values. Five time constants leave
  exp(-5) of the step, which still needs an error budget.
- Precharge answers must retain all closing permissions and independent feedback;
  90/95 percent alone is insufficient. Unconfirmed isolation is not a proven weld.
  Multistate EKF gains depend on cross covariance; adding polarization need not
  reduce K_SOC. Fixed jump samples preserve HPPC R0 only when changing later
  relaxation data, not when changing the jump measurement window.
- Book audit subprocesses and their Python children use explicit UTF-8 output;
  preserve nonzero exit status and stderr. Rebuild both volumes and derived
  collections after shared content changes, then verify artifact freshness.

## Search transfer budget

- The 1200 KiB gzip budget is a real failure gate, evaluated with recall and
  coverage failures before reporting success. Test the budget-only failure path.
- VitePress 1.6.4 / MiniSearch 7.2.0 search JSON uses a lossless transfer codec:
  preserve metadata, term order, every field/posting/frequency and query ranking.
  The build roundtrips the entire index, failing on format drift. No documents
  are excluded to achieve the budget; the tokenizer remains shared and unchanged.
- The deferred locale import awaits native gzip DecompressionStream decoding.
  Verify a fresh browser's real search UI as well as Node decoding, malformed
  payloads, Unicode, an empty index and full-query-result equality. This path
  requires browsers with DecompressionStream; it does not silently fall back to
  an incomplete index. Recheck the virtual module adapter on dependency upgrades.

## Incremental-capacity sampling evidence

- Chapter 15's `ic_sampling_evidence.py` separates Gaussian voltage-denominator
  risk from additive capacity noise at exact voltage knots. The 71% linearized
  scale at 2mV/1mV is not an exact ratio standard deviation; P(delta V <= 0)
  is about 7.865% under the stated independent Gaussian model.
- `reconstruct_ic(voltage_v, charge_ah, grid_v, smoothing_points=0)` accepts one
  preselected increasing-voltage charging branch and a uniform in-domain grid.
  Reject duplicate/reversed/nonfinite voltage, shape mismatch, extrapolation and
  invalid smoothing windows. Preserve noisy capacity values, negative derivatives
  and area errors; do not sort, clip or normalize to manufacture agreement.
- Differences belong to interval midpoints. Raw segment area telescopes to the
  selected charge difference. Optional cubic SciPy Savitzky-Golay filtering uses
  `mode='interp'`; record span in volts, not just point count.
- Seed1515,2000 paired trials,5mV grid,0.0002Ah independent endpoint noise:
  windows0/11/41 have peak-position SD5.940/2.081/1.058mV and noiseless peak-height
  errors-0.260/-0.460/-16.672%. Report bias/RMSE and rejected boundary peaks too.
  These are synthetic cases, not real-cell performance or a universal window.
- cellpy98863cb is source-reading only; SciPy1.18.1 is actually called. Record
  both pins/licenses in the manifest and research note. The new figure is rendered
  from the report using `tools/gen_ic_sampling_evidence.py`. Preserve old `ic_dv`
  point/segment-mean values, synchronize generated figure numbers, and verify
  independent local-polynomial fits, endpoint charge, invalid inputs and exports.

## Authoring contracts

- In BMS chapter HTML, write image attributes as `src`, `alt`, then optional
  dimensions. `docs/.vitepress/book-sources.mjs` recognizes this order when
  converting book-relative paths for VitePress. Run the image-resolution case
  in `book-reading-split.test.mjs` after adding images.
- New static volume I diagrams belong in `analog/assets/figures/`.
  `analog/assets/svg/` is the generated animation inventory, checked against
  its generator by `test_svg_assets.py`.
- Register volume I diagrams AND photos in
  `analog/docs/superpowers/visual/visual-manifest.yml`, with an authoring/source
  record under `prompts/`. A source photograph is not an AI-generated asset.
  Record only actual review status; do not invent user approval or scores.
- Use `book-photo-pair` / `book-photo-pair__images` for paired book evidence.
  Both VitePress and offline HTML must stack the pair on narrow screens.
- A capped photo inside the pair must retain `width:100%` when print changes
  generic image width to `auto`. An inline `max-width:320px` alone overrides the
  generic `max-width:100%` and lets the image cover its neighbor in print.
- Allow long captions to wrap on phones. Check document scroll width as well
  as image width: a caption can overflow even if all image boxes fit.
- Raw HTML captions may bypass Markdown math conversion in EPUB. Write simple
  formulas as readable text, or use the existing supported math conversion;
  verify the rendered EPUB, not just the Markdown source or ZIP membership.

## Evidence and licensing

- Keep photographs, instrument screenshots and authored diagrams distinct.
  Pin upstream GitHub commits and record document/image licenses separately
  from firmware or hardware licenses. Preserve image orientation and colors.
- State test current, voltage, ambient temperature, cooling and duration next
  to measured thermal images. Distinguish surface measurements, sensor traces,
  synthetic teaching models and extrapolations.
- Cite only book sections actually obtained and read. A failed Z-Library
  request or a catalogue title match does not establish access to book text.

## Validation

Run volume I `test-static` and `visual-check`, BMS checks, relevant Python and
Node regressions, then the unified book build. Inspect the affected pages in
the site, offline HTML, A4/16K PDF and extracted EPUB. Desktop, narrow, dark,
no-JavaScript and grayscale checks complement EPUBCheck; browser EPUB rendering
does not establish compatibility with a physical e-reader.

## Communication examples and editable figures

- State character format before deriving UART/RTU timing; do not transfer the 10-bit 8N1 example to the 11-bit RTU guide. Above 19200, distinguish recommended fixed RTU timers from computed character duration.
- Give healthy budgets and timeout configuration a common origin. A fault wait is not a healthy processing bound. State polling, retries and action-time exclusions.
- A CAN stuffing example must specify incoming count and bit pattern. Constant raw bits are not the maximum-stuffing pattern; real frames do not reset at data-field boundaries. Update curriculum source, generated navigation, animation labels/desc and narration together.
- Preserve source IDs used by other chapters; add a version-specific source entry instead of silently retargeting a shared reference.
- Keep editable FigureSpec JSON with its SVG. Pin and hash-check external renderers; include accessible title/desc and record the upstream license. Do not make normal book builds depend on a globally installed skill.
- On Windows, curriculum generation can rewrite historical mixed line endings. Restore unchanged bytes after verifying normalized content; preserve unrelated user changes.
- For prose-only revisions, follow `docs/教学设计规范.md` and compare headings, fenced code, equations, tables and generated `kp-backlink` blocks against the baseline. Record any evidence-backed technical correction separately and synchronize its captions, alt text and SVG labels; wording checks are not readability tests.

## Frame evidence and compatibility

1. **Scope / trigger:** changing chapter 18/29 CRC terminology, timing examples or protocol animation assets.
2. **Signatures:** `crc8_smbus(data)` / `CRC8_SMBUS` in `code/protocol/crc.py`; legacy `crc8_atm` / `CRC8_ATM` remain compatible. `python tools/gen_frame_evidence.py [--out DIR]` writes two static SVGs; `python tools/gen_protocol_storyboard.py [--out DIR]` writes six editable panels.
3. **Contracts:** width=8, poly=07, init=00, refin/refout=false, xorout=00. No wire change. `AA 55 01 03 02 0E 74 13` contains eight bytes; with three garbage bytes completion is at input index 10. Good and bit-flipped flows are independent replays.
4. **Validation / errors:** ASCII `123456789` -> F4; body `01 03 02 0E A0` -> 31. ATM HEC / I-432-1 uses xorout=55 -> A1, so changing the name must not silently select that algorithm. Generation fails on IO or mismatched byte/label cardinality.
5. **Cases:** duplicate reports leave the last accepted-new timestamp unchanged; age 199 ms is below this example's cutoff, age 200 ms reaches it. Check timeouts without arrivals. Mod-16 14->1 misses two frames; R24-11 P1 skips 15 and misses one.
6. **Tests:** CRC fixed vectors plus legacy entry points; `tools/tests/test_protocol_storyboard.py` verifies every displayed byte, single-bit corruption, completion and rejection. Regenerate SVGs into a temporary directory and compare bytes. Refresh storyboard WebP, animated export, stills and book print copy together, then inspect publication output.
7. **Wrong / correct:** omitting address/length while retaining a full-frame CRC produces an impossible diagram. Keep the full wire array and derive counters from the parser. Distinguish interval jitter from phase jitter, and protocol-specific recovery from the teaching parser's prefix scan.

## FigureSpec authoring command

1. **Scope / trigger:** generating an original book diagram from checked-in JSON, outside normal publication builds.
2. **Signature:** `python tools/render_book_figurespec.py SPEC OUTPUT --renderer PINNED_HELPER`.
3. **Contract:** local UTF-8 FigureSpec JSON, required `title` and `description`; helper SHA-256 must match `RENDERER_SHA256`. No network or global configuration. Output is SVG with role/title/desc and stable content.
4. **Validation / errors:** mismatched helper hash or upstream validation issue -> exit 2 before writing output; missing/malformed JSON -> fail. File IO errors propagate.
5. **Cases:** checked-in route spec + reviewed helper -> SVG; same inputs -> identical bytes; changed helper -> rejected.
6. **Verification:** render twice and compare bytes; inspect XML title/desc; modified helper must be rejected before import/output. Inspect the actual diagram and published pages.
7. **Wrong / correct:** editing generated SVG loses reproducibility; edit JSON and regenerate through the hash-checked helper instead.

## EKF teaching evidence

1. **Scope / trigger:** chapter 27 covariance, innovation allocation or operating-point explanations.
2. **Signatures:** `prediction_example()`, `innovation_allocations()`, `controlled_trace(current, residual, *, fixed_c, count=120)` in `bms-book/code/ekf_covariance_evidence.py`; `random_walk_noise_budget(noise_intensity, dt_s, steps)` in `bms-book/code/estimator_evidence.py`; `python tools/gen_ekf_evidence.py [--out DIR]` writes FigureSpec sources.
3. **Contracts:** preserve `ekf_soc.run()`, `first_ticks()` and positional `Tick` compatibility. `Tick.kh` is C0*K0, the SOC voltage contribution, not total C*K. Fixed-C comparisons use a matching linear OCV model; nonlinear comparisons use the original curve and Jacobian. The random-walk helper treats `noise_intensity` as state²/s and returns `(Q_step, total_added_variance)=(q*dt, q*dt*steps)`; it does not model correlated noise.
4. **Validation / errors:** comparison SOC must stay strictly inside (0,1), without clipping. Nonfinite inputs and out-of-domain states fail. Report SOC variance and polarization variance separately in SOC² and V². The random-walk helper rejects negative/nonfinite intensity, nonpositive/nonfinite dt, and nonpositive or noninteger steps.
5. **Cases:** with the published parameters, polarization sigma falls 10→9.725049 mV during prediction; the second tick has C0*K0=0.882564449 and K1=-0.270402908, summing to C*K=0.612161541. Verify C*K=1-R/S using unrounded values. For q=2e-6 SOC²/s, 3600 steps at 1 s and 7200 steps at 0.5 s both add 0.0072 SOC²; reusing the 1 s Q at 0.5 s adds 0.0144 SOC².
6. **Verification:** compare every controlled tick to the repository NumPy estimator; fixed-C trajectories match across input changes, state-dependent C changes P. Test Q scaling, equal-duration variance conservation, the 2× reused-Q counterexample and invalid inputs. Regenerate JSON/SVG and compare bytes, then inspect site, offline, EPUB and print pages.
7. **Wrong / correct:** Q positive semidefinite does not imply P-minus-P is positive semidefinite. A covariance recurrence without explicit I/z can still depend on them through the EKF Jacobian. Two small NIS samples do not isolate R; deterministic sinusoidal noise is not an independent Gaussian sequence. FilterPy adds the caller-supplied Q once per predict; changing dt requires rediscretizing Q, not copying the old per-step value.

## CC-CV parameter evidence

The explicit simulation window is closed at its endpoint. Integrate a fractional
last step only for the remaining time, then evaluate CC/CV events at that point;
`i_cut` describes the returned endpoint even on timeout. A zero-second window is
valid and `main(0.0)` reports incomplete evidence without dividing by zero.
Reject negative/nonfinite `t_max_s` and nonpositive/nonfinite `DT` with `ValueError`.
Regression cases include fractional CC/CV windows, the default 2880s transition,
cutoff exactly at the window end, endpoint-current/charge consistency and invalid
time inputs. These sampled events do not interpolate a continuous crossing time.

1. **Scope / trigger:** chapter 11 CC-CV demos, edited charge current, resistance or cutoff, and simulation-window reporting.
2. **Signatures:** `simulate_cccv(t_max_s: float = 7200.0) -> dict` and `main(t_max_s: float | None = None) -> int` in `bms-book/code/cccv_charge.py`.
3. **Contracts:** preserve the existing result keys and positional/default call. Add boolean `switched` and `completed`; `t_sw_s` is a CV transition only when `switched` is true. `main()` derives displayed CC/cutoff rates from `I_CC/Q_AH` and `I_CUT/Q_AH`, and extends the horizon for positive `I_CC` by default; an explicit `t_max_s` preserves that limit for failure-path reproduction. E3 may anchor displayed SOC only when `completed` is true; physical SOC remains the simulation truth and is never reset to 1.
4. **Validation / errors:** an incomplete run returns status 1. If `switched` is false, report that the voltage limit was not reached and omit E2/E3. If `switched` is true but `completed` is false, label E2 as not cut off and state in E3 that final physical SOC is only a simulation endpoint, not a calibration value, so displayed SOC cannot be anchored. Checks validate event completion, time/Ah and SOC/Ah identities, the current cutoff and charging-map boundaries; non-default cases are not required to equal the published default numbers.
5. **Cases:** defaults remain 48 min CC, 29 min CV and switch SOC 0.80. `R0=0.100 Ω` gives about 39/51 min and SOC 0.66; `I_CUT=0.20 A` gives about 22 min CV; `I_CC=0.40 A` gives about 278/13 min and switch SOC 0.93. `I_CC=0` leaves the default 7200 s horizon incomplete without a fake transition. `main(t_max_s=3000)` switches at 2880 s but does not cut off, so it must not claim a true cutoff SOC.
6. **Tests:** `bms-book/tests/test_cccv_charge.py` pins default output, all three chapter edits, short-horizon status flags, the no-current failure path and the switched-but-not-completed report. Default completion must distinguish physical SOC 0.95 from protocol-normalized displayed SOC 100%; timeout must not anchor displayed SOC. Keep the Chinese-console subprocess test and `check.py` demo gate.
7. **Wrong / correct:** reusing 48 min/29 min/0.80 assertions after editing inputs rejects a correct model; reporting `t_max_s` as `t_sw_s` fabricates a CV transition; printing a cutoff SOC after CV timeout fabricates full charge; equating displayed 100% with physical SOC 1 contradicts the chapter's normalization contract. Derive labels and invariants from current inputs, and represent timeout as incomplete evidence.


## Narrow-screen formula accessibility

MathJax's clipped `mjx-assistive-mml` can still widen a page after its visible SVG
has been resized. Keep the MathML accessible, constrain the invisible box to 1px,
and verify document scroll width at 375px with JavaScript both enabled and disabled.
Do not fix this by removing MathML or hiding it with `display:none`.

## NIS window evidence

- Use SciPy's public distribution APIs for chapter 17 reference quantiles;
  record the reviewed upstream version/commit and license. Keep the older
  standard-library ordering experiment independent of SciPy.
- State scalar iid standard normal innovations, predetermined equal-weight
  windows, and covariance specified without fitting that window. For N=512,
  the inclusive binomial count region is [16,36] (96.763925% coverage) and
  the mean-square region is [0.881243,1.126155]. These are separate reference
  regions, not a joint 95% rule or a confidence interval for a parameter.
- Same-window centering and RMS normalization fixes average square at 1;
  sorting preserves counts but changes temporal structure. The legacy seed
  5720 experiment has 24 exceedances, while the raw known-scale draws have 21.
- Finite-window effective sample count requires the full weighted covariance
  sum. For a stationary Gaussian AR(1), use rho^h for the mean and rho^(2h)
  for squared innovations; neither licenses exact chi-square thresholds for
  correlated data. Do not infer that model from a sorted series.
- Real-data diagnostics are time weighted. Do not compare their reported mean
  directly with an equal-weight iid-window band. Smaller windows widen the
  single-lag screening band, making a fixed correlation harder to detect.
- Validate probability coverage against independent binomial/gamma formulas,
  and effective counts against a full covariance matrix. Refresh animation,
  print snapshot, alt/caption/visual registry and technical fingerprint together.


## HPPC independent prediction evidence

1. **Scope / trigger:** D11 or chapter 13/28 HPPC fitting, finite-pulse correction, or validation figures.
2. **Signatures:** `r1_from_amplitude(a_v, i_pulse_a, *, tau_s, pulse_s)`; `joint_fit(observations, *, grid=TAU_GRID)`; `predict_tail(fit, pulse, calibration)`; `score_prediction(prediction, observation)`; `d11_joint_hppc.py [--out DIR] [--scipy]`; `make_d11d12_figures.py --unit d11 [--out DIR] [--book-out DIR]`.
3. **Contracts:** schema 2 separates `local_k_counterexample`, `noiseless`, `noisy`, `mismatch`, optional `scipy`. Fit A/B shares R1/tau with one free K per pulse. Predictor has no truth or observed-voltage input; calibration explicitly supplies OCV/Q and protocol supplies initial SOC. Discharge is positive. `leave_one_out_rmse_mv` was removed because the original score reused training voltage. Keep its old SVG filename as a stable publication entry only.
4. **Validation / errors:** empty or duplicate training IDs, nonfinite samples, non-increasing time, zero excitation, invalid tau/pulse duration or nonpositive inferred resistance raise ValueError. Prediction rejects training IDs; scoring rejects ID/time-grid mismatch. Grid endpoints and R1 bounds are reported; one-point tau evaluation is not a search. Missing SciPy fails only the explicitly requested optional path with an installation hint.
5. **Cases:** noiseless same-model fit recovers 45s/15mOhm. Fixed noisy grid fit is 44.5s/14.823814mOhm; training/independent prediction RMSE is 0.101542/0.104042mV. Changing only validation truth tau to70s gives0.552790mV with unchanged fit. The160mV local-K counterexample is separate, noiseless and same-protocol. These are synthetic evidence, not real-cell accuracy.
6. **Tests:** changing validation voltage changes scores only; non45s truth and a wrong grid test fitted-tau correction; post-pulse SOC determines K; dense-grid/SciPy comparisons use the same objective. Rebuild SVGs and compare, preserve D12 bytes, inspect label/curve bounds and publication output. Run D11 tests and registry checks in tests.yml site-build, not only local pytest. Site buildEnd already publishes engineering HTML/EPUB; local engineering PDF needs `tools/build_engineering.py --pdf`.

Engineering HTML must wrap long prose tokens (field lists, paths and source URLs) without widening the viewport. Preserve local scrolling for code, tables and equations; never hide document overflow to pass the gate. `book/check_compatibility.py` checks the complete engineering book at 320/375px, with JavaScript disabled, and with enlarged type.
7. **Wrong / correct:** fitting K or adjusting initial SOC from validation voltage before scoring the same tail is not independent prediction. Provide independent calibration before voltage is opened, or explicitly reserve an initialization window and evaluate only a later window. Use fitted tau in finite-pulse correction, never generator truth. Keep PyBOP source-reading status distinct from reproduced upstream notebooks; disclose its validation-SOC adjustment.

Engineering figure markup must start a separate Markdown block. The assembly test inspects every XHTML document for orphan captions and figures nested inside paragraphs; tests and Pages also run EPUBCheck on the engineering EPUB after site assembly.

## HPPC grid error evidence

1. **Scope:** chapter 28 table spacing, SOC coordinates, interpolation and calibration claims.
2. **API:** `interpolate_table(soc_nodes, temp_c_nodes, values_v, queries)` returns `(N,)` via SciPy RGI linear with bounds_error=True; `bilinear_bound(h_soc,h_temp_c,m_soc2,m_temp2)` returns V; `build_report()` schema 1; `hppc_grid_evidence.py [--out DIR]`; `gen_hppc_grid_evidence.py [--out DIR]`.
3. **Contract:** increasing finite axes with >=2 points, SOC in [0,1], values shape (n_soc,n_temperature), nonempty finite queries (N,2). Reject descending/repeated/singleton axes, wrong shapes and out-of-domain queries. Never silently reorder, transpose, clamp or extrapolate.
4. **Evidence:** grid spacing does not imply coordinate error. Local slope times displacement is an approximation unless slope is constant; a uniform derivative bound must cover the whole interval. C² interpolation uses supplied global pure second-derivative bounds; midpoint maximizes the geometric factor, not necessarily the actual error. Three-point differences and dense probes do not prove a global bound. Node error is a separate convex-weight term.
5. **Cases:** steep line interpolates exactly; nonlinear OCV finite change .05→.10 is221.029650732mV versus local340mV. Monotone hidden curve has collinear nodes but20mV independent midpoint errors. Analytic two-axis budgets3/2.625/1.125/.75mV; common+2mV gives5mV on original grid and persists after refinement. Synthetic claims only.
6. **Verification:** independent corner weights, non-square/nonuniform grids, exact affine and zT reproduction, boundary and nonfinite errors; compare figure geometry and budget bars to report, rebuild byte-identically. Inspect site/offline/EPUB/A4/16K,375px,dark,no-JS,grayscale. Keep original40/120s and D11 baselines.
7. **Sources:** FNC proves stability/convergence with a looser bound; derive1/8 separately. SciPy1.18.1 public API reused under BSD3. PyBaMM5307 was not merged and not a reproduced fix; source reading is not a full DFN run. Validation points used to choose new nodes need replacement final holdout data.
