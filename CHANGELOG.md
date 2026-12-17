# Changelog

All notable changes to this project are documented in this file.

## [1.0] - 2026-12-17

- Release v1.0 as the formal release of the completed M1–M7 line, with the post-M7 fixes (#41, #42, #43, #46, #63, #64) included; ship the updated Windows build and report.

- Remove the unused `qt_api` pytest option and move pytest's cache to an ASCII temporary directory when the repository path is not ASCII, with a documented `-p no:cacheprovider` fallback for Windows (#64).
- Add a standing static audit for the message catalog: `tests/test_error_codes.py` scans `src/` with `ast`, requires every `ValidationError` and literal `format_message` code to exist in `MESSAGES`, rejects unapproved dynamic codes, and checks that every catalog entry is referenced; the two gear codes built dynamically by `StrengthReport.remedies()` are listed explicitly (#63).
- Write the option labels of the CSV parameter table and the governing gear of the contact table with the same Chinese wording as the form and results page; the load-condition, support and gear label maps are shared from `src/app/messages.py` instead of emitting `uniform`, `non_symmetric` and `wheel` (#46).
- Replace the window's regex-based error translation with stable `ValidationError` codes and an English/Chinese message catalog: data, core and drawing errors carry a code and parameters, the form keeps that code when it re-wraps an error, strength remedies are formatted by the same catalog, and the kernel still defaults to English while the GUI renders Chinese (#43).
- Validate every `StrengthOptions` field at the start of `strength_check()`: precision grade, load condition, support, speed-increasing flag, the two safety factors and the elastic coefficient (positive finite numbers), plus the optional fatigue-limit overrides; the parameter form reuses the same check. A negative elastic coefficient can no longer report a passing contact check (#42).
- Define `GearMaterial.contact_fatigue_limit_mpa` / `bending_fatigue_limit_mpa` as a descriptive appendix A.7 snapshot: `strength_check()` keeps reading A.7 (or an explicit `StrengthOptions` override), the default materials now record the A.7 MQ/ML values, and a regression test locks the field changes out of the check (#41).
- Add a pitch-point detail view in the upper-right of the drawing: both tooth outlines, the pitch point `P`, all five reference-circle families and a compact circle legend; the main view stays clean and animation refreshes both views (#56).
- Show only the tooth profiles, pitch point, centre distance and z/x parameter labels in the main drawing; hide all reference circles and the “小齿轮/大齿轮” gear-name labels (#54, #55).
- Keep the circle and legend switches for a future detail view, and make the default legend match the clean main view (#55).
- Bundle the conda PySide6/Shiboken runtime DLLs in the PyInstaller spec, so a local build starts outside the development shell; `build/` and `dist/` remain ignored.

## [0.5.0] - 2026-12-10

- Remove PyQt6 from the `mdmp` environment and close #35; record the closure in the final report and the README status.
- Deliver the final LaTeX report v0.5: add the M7 build record (tests, coverage gate, manual and defense notes), record 423 tests and 98.6 % line coverage, and mark the post-milestone enhancements separately (#23).
- Update the READMEs, user manual and defense notes to the v0.5 final report and the completed M1–M7 status (#23).
- Add the user manual (`docs/manual/用户手册.md`): installation, every parameter, the worked assignment, export, re-run examples and limitations (#12).
- Add the defense outline (`docs/defense/答辩提纲.md`): the principle behind each result, the presentation script, expected questions and a formula sheet (#12).
- Add tests for the worker-thread failure path, the CLI export failure path, the tip-inside-base-circle guard and a stalled inverse-involute iteration (#11).
- Report line coverage in CI and fail the build below 90 %; cancel superseded runs and cap the job at 15 minutes (#11).
- Correct the design-result tables in both READMEs (x = +0.502/+0.503, bending 103.64/104.71 MPa, contact 489.03 ≤ 496.01 MPa) and update the status section (#11, #12).
- Export the result tables to CSV (one value per row, UTF-8 with a byte-order mark, 10 significant digits) and the meshing drawing to a 200 dpi PNG, from the File menu (Ctrl+E, Ctrl+Shift+E) or without a window via `python -m src.main --export DIR` (#10).
- Add the PyInstaller spec `packaging/gear-design.spec` that builds the stand-alone `GearDesign.exe` (#10).
- Show the two face widths as separate rows of the meshing parameter table, so that the wheel face width is displayed and exported (#10).
- Update the LaTeX report to v0.4 with the build record of M6 (#23).
- Add the application main window: a parameter form with live model validation, result tables for the geometry, forces and fatigue checks, a verdict banner with remedies, and File/Design/View menus that connect the parameters, the drawing and the simulation (#9).
- Calculate a design as one run (geometry, forces, strength check, drawing) in a worker thread, so that the window stays responsive and superseded runs are dropped (#9).
- Accept the support arrangement by its aliases and reject unknown ones with the list of valid keys (#9).
- Project scaffold, documentation and CI workflow.
- Add validated gear, material and operating-condition data model (#1).
- Add angular-modified gear pair geometry with the backlash-free working pressure angle solver (#2).
- Add closed 2D involute gear profiles with root fillets, tip arcs and sampled involute flanks (#3).
- Add nominal tooth forces (T1, Ft, Fr, Fn) resolved on both the reference circle (textbook/strength values) and the working pitch circle (actual components for shafts and drawing), with explicit direction vectors (#4).
- Add tooth-root bending and tooth-flank contact fatigue checks with load factors, contact-ratio factors, the profile-shifted zone factor, allowables from the life curves and pass/fail conclusions with suggested remedies (#6).
- Add built-in strength lookup tables, life factors and allowable stresses (#5).
- Derive KHbeta from the complete table 10-4 lookup instead of an empirical formula (#15).
- Add the calculation data appendix with complete table 10-1 and table 10-3 transcriptions (#16).
- Correct Kalpha from table 10-3 (merged grade cells) and apply the table to cast-iron gears per footnote ③ (#16).
- Complete table 10-5 transcription and implement branch-A (tip-loaded) analytic profile-shift correction for YFa/YSa (#16).
- Replace figure 10-8 read-off curves with the original AGMA/handbook analytic Kv formula, including the C coefficient and v_max limit (#16).
- Add analytic figure 10-13 KFbeta conversion with b/h = 3 clamp, figure 10-18/10-19 life-curve anchors, and the full figure 10-20/10-21 material database (#16).
