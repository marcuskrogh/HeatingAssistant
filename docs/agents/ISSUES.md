# Issues

Historical Jira mirror for project SWD. Kept as history from 14 Dec 2026, when the tracker moved to Linear (workspace https://linear.app/krogh-projects, team PRO, project HeatingAssistant, P-PRO-2). Do not add or update rows. New work is a PRO issue. Status lives in Linear, not in this file.

| Key | Type | Title | Status | Parent | Artifact | Next |
|-----|------|-------|--------|--------|----------|------|
| SWD-675 | Bug | Fitted heat-pump scale stays 1.0 when the live heater name differs | In Review | — | docs/agents/PLAN-heater-scale-mapping.md | `/ship SWD-675` — review only; do not merge, tag, release, or install. https://github.com/marcuskrogh/HeatingAssistant/pull/730 |
| SWD-605 | Bug | HeatingAssistant 2026.11.8: price day latch stays inert because the bridge drops tariffs | In Review | — | docs/agents/ITERATE.md | In Review — version 2026.11.9, review only, do not merge. Relates to SWD-604 and SWD-595 |
| SWD-604 | Bug | HeatingAssistant 2026.11.6: planner price series wrong after a price refresh; startup writes two tick rows | In Progress | SWD-595 | docs/agents/ITERATE.md | Released as 2026.11.8 (`db82aad`). Follow-up is SWD-605 |
| SWD-603 | Task | HeatingAssistant: hold the climate offset between samples | In Review | SWD-595 | — | In Review — https://github.com/marcuskrogh/HeatingAssistant/pull/715 version 2026.11.7, rebased onto 2026.11.6, do not merge |
| SWD-602 | Bug | HeatingAssistant 2026.11.5: live tick still gets a flat outdoor and price series, and planned power stays unscaled | Done | SWD-595 | docs/agents/ITERATE.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/714 (`9281ac6`, 2026.11.6) |
| SWD-601 | Bug | HeatingAssistant 2026.11.4: constant outdoor forecast in planner, missing tick log rows, unscaled planned-power display | Done | SWD-595 | — | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/713 (`4844e11`, 2026.11.5) |
| SWD-599 | Task | HeatingAssistant: restored parameters reach the planner | Done | SWD-595 | docs/agents/PLAN-swd-599-parameter-restore.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/711 version 2026.11.3 |
| SWD-598 | Task | HeatingAssistant T4: one control step per 15-minute sample | Done | SWD-595 | docs/agents/PLAN-swd-598-control-cadence.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/710 version 2026.11.2 |
| SWD-597 | Task | HeatingAssistant T3: display series | Done | SWD-595 | — | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/709 (`195175d5`) |
| SWD-596 | Task | HeatingAssistant T1: control log and export | Done | SWD-595 | — | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/708 (`67ddbb4f`) |
| SWD-595 | Story | HeatingAssistant: reliable data export, then comfort-band control fixes | In Progress | — | — | SWD-604 shipped as 2026.11.8 (`db82aad`). SWD-605 is In Review (2026.11.9, do not merge). SWD-603 is In Review (https://github.com/marcuskrogh/HeatingAssistant/pull/715, 2026.11.7, do not merge) |
| SWD-585 | Bug | [Bug] Parameter estimation Heating Input exceeds configured heat-pump power | Done | — | docs/agents/PLAN-pe-heating-power-bounds.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/703 |
| SWD-571 | Task | [Tweak] Show MPC Load above 100% when the planner overruns its budget | Done | — | docs/agents/PLAN-mpc-load-uncap.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/692 (`39708164`) |
| SWD-584 | Bug | [Bug] Parameter estimation popup snaps back to the top | Done | — | — | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/700 (`31f34fdd`) |
| SWD-583 | Bug | [Bug] Finished parameter estimation is missing from Identification Results | Done | — | — | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/699 (`03ddda49`) |
| SWD-582 | Bug | [Bug] Mobile nav pills overflow the bar | Done | — | — | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/698 (`741246f0`) |
| SWD-581 | Bug | [Bug] Parameter estimation progress window does not scroll | Done | — | — | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/697 (`711ae313`) |
| SWD-580 | Task | [Iterate] Keep App calendar version in September | Done | Relates SWD-576 | docs/agents/ITERATE-calver-september.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/696 |
| SWD-576 | Task | [Feature] Archive finished PE results below stored datasets | Done | Relates SWD-573 | docs/agents/PLAN-pe-fit-results.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/695 |
| SWD-577 | Sub-task | Persist finished PE results with exit, RMSE, and R² | Done | SWD-576 | docs/agents/PLAN-pe-fit-results.md | — |
| SWD-578 | Sub-task | UI: identification results list, load, and delete | Done | SWD-576 | docs/agents/PLAN-pe-fit-results.md | — |
| SWD-579 | Sub-task | Tests, CalVer, changelog, App sync for PE result archive | Done | SWD-576 | docs/agents/PLAN-pe-fit-results.md | — |
| SWD-573 | Task | [Feature] Background PE progress: dismiss overlay, reopen from Overview/Tuning/nav | Done | Relates SWD-504 | docs/agents/PLAN-pe-background-progress.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/694 (`843739e4`) |
| SWD-574 | Sub-task | Panel PE session, dismiss overlay, banners, nav, start-guard | Done | SWD-573 | docs/agents/PLAN-pe-background-progress.md | — |
| SWD-575 | Sub-task | Tests, CalVer, changelog, App sync for background PE UI | Done | SWD-573 | docs/agents/PLAN-pe-background-progress.md | — |
| SWD-572 | Task | [Iterate] Finish 1R1C surfaces: PE page, plots, wall IC | Done | Relates SWD-570 | docs/agents/ITERATE-1r1c-surfaces.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/693 (`d875c8f9`) |
| SWD-570 | Task | [Rework] 1R1C live plant for PE, EKF, NMPC | Done | Relates SWD-564 | docs/agents/PLAN-1r1c-control.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/691 (`cc1977f9`) |
| SWD-564 | Task | [Bug] Wall temperature estimates leave the physical air–outdoor envelope | Done | Relates SWD-554 | docs/agents/PLAN-wall-temp-reconstruction.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/690 (`c62a182b`) |
| SWD-561 | Task | [Iterate] Revert PE fake slow origin grid | Done | Relates SWD-558, SWD-557 | docs/agents/PLAN-revert-pe-slow-origin-grid.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/688 (`6e0798ce`) |
| SWD-562 | Sub-task | Wire PE origins to the single NMPC grid | Done | SWD-561 | docs/agents/PLAN-revert-pe-slow-origin-grid.md | — |
| SWD-563 | Sub-task | Tests, CalVer, changelog, App sync for origin-grid revert | Done | SWD-561 | docs/agents/PLAN-revert-pe-slow-origin-grid.md | — |
| SWD-557 | Story | [Explore] Parameter estimation optimiser stall | Done | — | docs/pe-optimizer-stall.md (store) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/687 (`4e5d51c5`) |
| SWD-558 | Task | [Bug] PE optimiser floors; extra time does not deepen the fit | Done | Relates SWD-557 | docs/agents/PLAN-pe-optimizer-stall.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/687 (`4e5d51c5`) |
| SWD-559 | Sub-task | PE origin stride, plateau stop, best-RMS overlay | Done | SWD-558 | docs/agents/PLAN-pe-optimizer-stall.md | — |
| SWD-560 | Sub-task | Tests, CalVer, changelog, App sync for PE stall | Done | SWD-558 | docs/agents/PLAN-pe-optimizer-stall.md | — |
| SWD-554 | Task | [Tweak] Show wall temperature on room view plots | Done | — | docs/agents/PLAN-room-wall-plot.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/686 (`4fffaae4`) |
| SWD-555 | Sub-task | Persist wall estimate and forecast wall path | Done | SWD-554 | docs/agents/PLAN-room-wall-plot.md | — |
| SWD-556 | Sub-task | Room chart wall series, tests, CalVer | Done | SWD-554 | docs/agents/PLAN-room-wall-plot.md | — |
| SWD-551 | Task | [Bug] Align room view plot vertical grids and NOW line | Done | — | docs/agents/PLAN-room-view-plot-grid-alignment.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/685 (`5a0f9048`) |
| SWD-552 | Sub-task | Share plot-box time axis across room view charts | Done | SWD-551 | docs/agents/PLAN-room-view-plot-grid-alignment.md | — |
| SWD-553 | Sub-task | Tests, CalVer, changelog, App sync, browser verify | Done | SWD-551 | docs/agents/PLAN-room-view-plot-grid-alignment.md | — |
| SWD-545 | Task | [Bug] NMPC horizon must use scheduled comfort/off bounds for preheat | Done | — | docs/agents/PLAN-nmpc-schedule-horizon.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/683 (`75cd35f4`) |
| SWD-546 | Sub-task | Pass schedule comfort/off bounds into NMPC horizon | Done | SWD-545 | docs/agents/PLAN-nmpc-schedule-horizon.md | — |
| SWD-547 | Sub-task | Tests, CalVer, changelog, App sync for NMPC schedule horizon | Done | SWD-545 | docs/agents/PLAN-nmpc-schedule-horizon.md | — |
| SWD-542 | Task | [Tweak] Configurable NMPC max compute time on Controller Tuning | Done | — | docs/agents/PLAN-nmpc-max-compute.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/682 (`c24ad19d`) |
| SWD-543 | Sub-task | Wire configurable NMPC max compute time through engine and Tuning | Done | SWD-542 | docs/agents/PLAN-nmpc-max-compute.md | — |
| SWD-544 | Sub-task | Tests, CalVer, changelog, App sync for NMPC compute cap | Done | SWD-542 | docs/agents/PLAN-nmpc-max-compute.md | — |
| SWD-539 | Task | [Tweak] Even stroke on planner selection cards | Done | — | docs/agents/PLAN-planner-card-stroke.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/680 (`7c7ef1e9`) |
| SWD-540 | Sub-task | Even planner-card stroke and selection polish | Done | SWD-539 | docs/agents/PLAN-planner-card-stroke.md | — |
| SWD-541 | Sub-task | Tests, CalVer, changelog, App sync for card stroke | Done | SWD-539 | docs/agents/PLAN-planner-card-stroke.md | — |
| SWD-536 | Task | [Iterate] Mode-general Next Compute and MPC Load KPIs | Done | — | docs/agents/ITERATE-kpi-mpc-general.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/678 (`e56b7edc`) |
| SWD-537 | Sub-task | Unify Next Compute ring and MPC Load KPIs | Done | SWD-536 | docs/agents/ITERATE-kpi-mpc-general.md | — |
| SWD-538 | Sub-task | Tests, CalVer, changelog, App sync for KPI copy | Done | SWD-536 | docs/agents/ITERATE-kpi-mpc-general.md | — |
| SWD-532 | Task | [Iterate] Nonlinear MPC on the same sample grid as Linear | Done | — | docs/agents/ITERATE-nmpc-equiv-lmpc.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/676 (`b07c39d8`) |
| SWD-533 | Sub-task | Single-rate NMPC equivalent to Linear | Done | SWD-532 | docs/agents/ITERATE-nmpc-equiv-lmpc.md | — |
| SWD-534 | Sub-task | Tests, TUNING.md, CalVer, App sync | Done | SWD-532 | docs/agents/ITERATE-nmpc-equiv-lmpc.md | — |
| SWD-526 | Task | [Iterate] Tuning mode cards, Apply gate, and solver knobs | Done | — | docs/agents/ITERATE-tuning-mode-cards.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/673 (`257d7c4b`) |
| SWD-527 | Sub-task | Tuning mode cards and Apply-to-switch | Done | SWD-526 | docs/agents/ITERATE-tuning-mode-cards.md | — |
| SWD-528 | Sub-task | Solver knobs, copy, tests, CalVer | Done | SWD-526 | docs/agents/ITERATE-tuning-mode-cards.md | — |
| SWD-522 | Task | [Feature] Choose linear or nonlinear MPC on Controller Tuning | Done | — | docs/agents/PLAN-mpc-mode-choice.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/672 (`4cc5a506`) |
| SWD-523 | Sub-task | Engine: exclusive linear vs nonlinear MPC | Done | SWD-522 | docs/agents/PLAN-mpc-mode-choice.md | — |
| SWD-524 | Sub-task | UI: Tuning mode cards and mode-specific params | Done | SWD-522 | docs/agents/PLAN-mpc-mode-choice.md | — |
| SWD-525 | Sub-task | Tests, CalVer, changelog, App sync | Done | SWD-522 | docs/agents/PLAN-mpc-mode-choice.md | — |
| SWD-519 | Task | [Iterate] Compute overlay and KPIs lag after NMPC/P finish | Done | — | docs/agents/ITERATE-compute-refresh.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/671 (`ee376de5`) |
| SWD-520 | Sub-task | Publish compute status at NMPC start/end; refresh UI on finish | Done | SWD-519 | docs/agents/ITERATE-compute-refresh.md | — |
| SWD-521 | Sub-task | Tests, CalVer, changelog, App sync for compute refresh | Done | SWD-519 | docs/agents/ITERATE-compute-refresh.md | — |
| SWD-513 | Task | [Iterate] Next compute overlay toggles while computing is no | Done | — | docs/agents/ITERATE-next-compute-overlay-cycle.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/670 (`16319e7d`) |
| SWD-514 | Sub-task | Stop wrap overlay fighting computing flags | Done | SWD-513 | docs/agents/ITERATE-next-compute-overlay-cycle.md | — |
| SWD-515 | Sub-task | Tests, CalVer, changelog, App sync for overlay cycle | Done | SWD-513 | docs/agents/ITERATE-next-compute-overlay-cycle.md | — |
| SWD-510 | Task | [Bug] Overview health warns on sensors that are no longer configured | Done | — | docs/agents/PLAN-sensor-health-config-cycle.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/668 |
| SWD-511 | Sub-task | Rebuild configured-sensor health each cycle | Done | SWD-510 | docs/agents/PLAN-sensor-health-config-cycle.md | — |
| SWD-512 | Sub-task | Tests, CalVer, changelog, App sync for sensor health | Done | SWD-510 | docs/agents/PLAN-sensor-health-config-cycle.md | — |
| SWD-516 | Task | [Tweak] Unique device+entity names on config sensor chips | Done | — | docs/agents/PLAN-unique-config-sensor-labels.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/669 (`8170dd4d`) |
| SWD-517 | Sub-task | Unique display-name helper and catalog names | Done | SWD-516 | docs/agents/PLAN-unique-config-sensor-labels.md | — |
| SWD-518 | Sub-task | Tests, CalVer, changelog, App sync for unique sensor labels | Done | SWD-516 | docs/agents/PLAN-unique-config-sensor-labels.md | — |
| SWD-507 | Task | [Iterate] Ingress LOAD ERROR: try without catch/finally after PE popup close | Done | — | docs/agents/ITERATE.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/667 (`57a81075`) |
| SWD-508 | Sub-task | Fix waitForPeJob try without catch/finally | Done | SWD-507 | docs/agents/ITERATE.md | — |
| SWD-509 | Sub-task | Tests, CalVer, changelog, App sync for PE panel parse fix | Done | SWD-507 | docs/agents/ITERATE.md | — |
| SWD-504 | Task | [Tweak] PE popup stays open with convergence info and close control | Done | — | docs/agents/PLAN-pe-popup-close-exit.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/666 (`60f325e2`) |
| SWD-505 | Sub-task | Popup close control, stay-open, human-readable exit | Done | SWD-504 | docs/agents/PLAN-pe-popup-close-exit.md | — |
| SWD-506 | Sub-task | Tests, CalVer, changelog, App sync for PE popup close | Done | SWD-504 | docs/agents/PLAN-pe-popup-close-exit.md | — |
| SWD-503 | Task | [Sandbox] Single-start N-step MLE vs production PE multistart | Done | — | docs/agents/SANDBOX-pe-single-mle.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/665 (`083cbe3`) |
| SWD-498 | Task | [Feature] App UI consistency: typography, plots, shared elements, styleguide | Done | — | docs/agents/PLAN-app-ui-consistency.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/664 (`ba064c9`) |
| SWD-499 | Sub-task | Design tokens + App UI styleguide | Done | SWD-498 | docs/agents/PLAN-app-ui-consistency.md | — |
| SWD-500 | Sub-task | Unify fonts and shared chrome across pages | Done | SWD-498 | docs/agents/PLAN-app-ui-consistency.md | — |
| SWD-501 | Sub-task | Unify plot sizes and Chart.js / PE canvas styling | Done | SWD-498 | docs/agents/PLAN-app-ui-consistency.md | — |
| SWD-502 | Sub-task | Tests, CalVer, changelog, App sync | Done | SWD-498 | docs/agents/PLAN-app-ui-consistency.md | — |
| SWD-497 | Task | [Sandbox] PE popup KPIs, log plot, and Jacobian check | Done | — | docs/agents/SANDBOX-pe-progress.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/663 (`74934ce`) |
| SWD-494 | Task | [Bug] Next Compute timers do not show computing while NMPC/P is solving | Done | — | docs/agents/PLAN-next-compute-timers-computing.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/662 (`caab25b`) |
| SWD-495 | Sub-task | Show computing overlay on wrap without waiting for Ingress poll | Done | SWD-494 | docs/agents/PLAN-next-compute-timers-computing.md | — |
| SWD-496 | Sub-task | Tests, CalVer, changelog, App sync for compute timers | Done | SWD-494 | docs/agents/PLAN-next-compute-timers-computing.md | — |
| SWD-491 | Task | [Bug] Schedule periods counted but not shown or editable on room detail | Done | — | docs/agents/PLAN-schedule-periods-not-displayed.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/660 |
| SWD-492 | Sub-task | Restore ensureWhenState and hide empty inactive header | Done | SWD-491 | docs/agents/PLAN-schedule-periods-not-displayed.md | — |
| SWD-493 | Sub-task | Spec-lock harness, CalVer, changelog, App sync | Done | SWD-491 | docs/agents/PLAN-schedule-periods-not-displayed.md | — |
| SWD-486 | Task | [Sandbox] Live PE optimisation progress popup | Done | — | docs/agents/SANDBOX-pe-progress.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/661 (`c8068a3`) |
| SWD-490 | Task | [Iterate] Persist solar-gain LPF state across App restart | Done | — | docs/agents/ITERATE-solar-gain-filt-persist.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/659 |
| SWD-488 | Sub-task | Low-pass solar gain on the forecast/history path | Done | SWD-487 | docs/agents/PLAN-solar-gain-lpf.md | — |
| SWD-489 | Sub-task | Tests, THEORY, CalVer, changelog, App sync | Done | SWD-487 | docs/agents/PLAN-solar-gain-lpf.md | — |
| SWD-481 | Task | [Feature] Horizon-matched N-step PE MLE with EKF Jacobians | Done | — | docs/agents/PLAN-pe-nstep-mle.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/657 (`21df120`) |
| SWD-482 | Sub-task | Formulate N-step PEM with EKF Jacobians | Done | SWD-481 | docs/agents/MODEL-pe-nstep-mle.md | — |
| SWD-483 | Sub-task | Production receding N-step MLE estimator | Done | SWD-481 | docs/agents/PLAN-pe-nstep-mle.md | — |
| SWD-484 | Sub-task | PE time cap and Advanced config page | Done | SWD-481 | docs/agents/PLAN-pe-nstep-mle.md | — |
| SWD-485 | Sub-task | N-step harness bar, tests, CalVer | Done | SWD-481 | docs/agents/PLAN-pe-nstep-mle.md | — |
| SWD-477 | Task | [Bug] Open-loop wall initial temperature uses air seed instead of PE fit | Done | — | docs/agents/PLAN-pe-fitted-tw0.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/656 (`fc124b0`) |
| SWD-478 | Sub-task | Persist fitted Tw0 on the current parameter set | Done | SWD-477 | docs/agents/PLAN-pe-fitted-tw0.md | — |
| SWD-479 | Sub-task | Resolve Tw0 from fitted set or window fit | Done | SWD-477 | docs/agents/PLAN-pe-fitted-tw0.md | — |
| SWD-480 | Sub-task | Tw0 source in UI, tests, CalVer | Done | SWD-477 | docs/agents/PLAN-pe-fitted-tw0.md | — |
| SWD-476 | Task | [Iterate] Hide KPI description on collapsed cards | Done | — | docs/agents/ITERATE-kpi-collapsed-no-lead.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/655 (`ed674fc`) |
| SWD-475 | Task | [Sandbox] Animate KPI expand to top with viewport follow | Done | — | docs/agents/SANDBOX-kpi-expand-motion.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/654 (`00f1cc1`) |
| SWD-474 | Task | [Tweak] Short KPI description on Overview and room cards | Done | — | docs/agents/ITERATE-kpi-description.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/653 (`412eb31`) |
| SWD-469 | Task | [Feature] Expandable KPI detail cards on Overview and room view | Done | — | docs/agents/PLAN-kpi-expand-detail.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/652 (`cdd42be`) |
| SWD-470 | Sub-task | Expand host + CSS for KPI detail cards | Done | SWD-469 | docs/agents/PLAN-kpi-expand-detail.md | — |
| SWD-471 | Sub-task | KPI detail copy catalog + last NMPC duration | Done | SWD-469 | docs/agents/PLAN-kpi-expand-detail.md | — |
| SWD-472 | Sub-task | Wire Overview and room-view KPI expansion | Done | SWD-469 | docs/agents/PLAN-kpi-expand-detail.md | — |
| SWD-473 | Sub-task | Tests, CalVer, changelog, App sync for KPI expand | Done | SWD-469 | docs/agents/PLAN-kpi-expand-detail.md | — |
| SWD-465 | Task | [Bug] P-controller must track original NMPC trajectory for the 2 h window | Done | — | docs/agents/PLAN-p-frozen-nmpc-tref.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/651 (`3719368`) |
| SWD-466 | Sub-task | Keep P T_ref frozen at the last accepted NMPC plan | Done | SWD-465 | docs/agents/PLAN-p-frozen-nmpc-tref.md | — |
| SWD-467 | Sub-task | Tests, CalVer, changelog, App sync for frozen P T_ref | Done | SWD-465 | docs/agents/PLAN-p-frozen-nmpc-tref.md | — |
| SWD-468 | Sub-task | Room view Forecast stays on original NMPC T_ref | Done | SWD-465 | docs/agents/PLAN-p-frozen-nmpc-tref.md | — |
| SWD-462 | Task | [Bug] Solar gain history is unattenuated clear-sky on cloudy days | Done | — | docs/agents/PLAN-solar-gain-cloud-cover.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/650 (`27ccf06`) |
| SWD-463 | Sub-task | Cloud-cover now + k=0 attenuation; no stray GHI | Done | SWD-462 | docs/agents/PLAN-solar-gain-cloud-cover.md | — |
| SWD-464 | Sub-task | Tests, CalVer, changelog, App sync for solar cloud cover | Done | SWD-462 | docs/agents/PLAN-solar-gain-cloud-cover.md | — |
| SWD-459 | Task | [Bug] PE historical heater power uses heating capacity for cooling | Done | — | docs/agents/PLAN-pe-asymmetric-cooling.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/649 (`3a30be0`) |
| SWD-460 | Sub-task | Map PE heater power through asymmetric heating/cooling | Done | SWD-459 | docs/agents/PLAN-pe-asymmetric-cooling.md | — |
| SWD-461 | Sub-task | Tests, CalVer, changelog, App sync for PE cooling power | Done | SWD-459 | docs/agents/PLAN-pe-asymmetric-cooling.md | — |
| SWD-456 | Task | [Iterate] Room view still shows idle U=0 / free-response instead of the NMPC plan | Done | — | docs/agents/ITERATE.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/648 (`87be700`) |
| SWD-457 | Sub-task | Import slow_slot_start_s so NMPC apply can install the plan | Done | SWD-456 | docs/agents/ITERATE.md | — |
| SWD-458 | Sub-task | Tests, CalVer, changelog, App sync for NMPC plan plot | Done | SWD-456 | docs/agents/ITERATE.md | — |
| SWD-453 | Task | [Bug] Parameter estimation Load failed on one-week dataset | Done | — | docs/agents/PLAN-pe-week-load-failed.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/647 (`5d4f748`) |
| SWD-454 | Sub-task | Background PE job so Ingress does not drop the request | Done | SWD-453 | docs/agents/PLAN-pe-week-load-failed.md | — |
| SWD-455 | Sub-task | Tests, CalVer, changelog, App sync for PE job | Done | SWD-453 | docs/agents/PLAN-pe-week-load-failed.md | — |
| SWD-450 | Task | [Bug] Room plots missing optimal trajectories, price forecast, and outdoor temperature | Done | — | docs/agents/PLAN-2026-08-30-swd-450-catalog-forecast-attrs.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/646 (`e9af33c`) |
| SWD-451 | Sub-task | Preserve forecast attrs on catalog overlay + outdoor fallback | Done | SWD-450 | docs/agents/PLAN-2026-08-30-swd-450-catalog-forecast-attrs.md | — |
| SWD-452 | Sub-task | Tests, CalVer, changelog, App sync | Done | SWD-450 | docs/agents/PLAN-2026-08-30-swd-450-catalog-forecast-attrs.md | — |
| SWD-447 | Task | [Iterate] Ingress LOAD ERROR — extendDatasetToNow not found | Done | — | docs/agents/ITERATE.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/645 (`d82931e`) |
| SWD-448 | Sub-task | Import extendDatasetToNow from room-charts | Done | SWD-447 | docs/agents/ITERATE.md | — |
| SWD-449 | Sub-task | Tests, CalVer, changelog, App sync for panel import | Done | SWD-447 | docs/agents/ITERATE.md | — |
| SWD-437 | Task | [Tweak] P deadband when NMPC is near zero | Done | — | docs/agents/PLAN-p-deadband-nmpc-off.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/637 (`07c3ac0`) |
| SWD-438 | Sub-task | Gated P deadband + live tuning keys | Done | SWD-437 | docs/agents/PLAN-p-deadband-nmpc-off.md | — |
| SWD-439 | Sub-task | Tuning pane, tests, CalVer, App sync | Done | SWD-437 | docs/agents/PLAN-p-deadband-nmpc-off.md | — |
| SWD-440 | Story | [Adopt] Meet structure catalog on the production tree | Done | — | docs/agents/ADOPT.md | Done — SWD-441–446; last PR #643 (`c7f67fb`) |
| SWD-441 | Task | [Adopt] Split engine controller facade into SDE, EKF, linearised, MPC | Done | SWD-440 | docs/agents/ADOPT.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/638 (`3b4122d`) |
| SWD-442 | Task | [Adopt] Split HeatingRuntime into ticker, MQTT, NMPC, panel-state collaborators | Done | SWD-440 | docs/agents/ADOPT.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/639 (`3ac73c7`) |
| SWD-443 | Task | [Adopt] Split ControlEngine build, live loop, and tuning preview | Done | SWD-440 | docs/agents/ADOPT.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/640 (`1421b56`) |
| SWD-444 | Task | [Adopt] Split estimation, diagnostics, and PE HTTP god modules | Done | SWD-440 | docs/agents/ADOPT.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/641 (`9d736b6`) |
| SWD-445 | Task | [Adopt] Split remaining Ingress panel god modules | Done | SWD-440 | docs/agents/ADOPT.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/642 (`01652bf`) |
| SWD-446 | Task | [Adopt] Remaining engine, MQTT, and thin-bridge catalog rows | Done | SWD-440 | docs/agents/ADOPT.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/643 (`c7f67fb`) |
| SWD-434 | Task | [Iterate] Room DISTURBANCES outdoor/solar history as solid lines | Done | — | docs/agents/ITERATE.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/636 (`161ad7f`) |
| SWD-435 | Sub-task | Restore DISTURBANCES outdoor/solar history to solid lines | Done | SWD-434 | docs/agents/ITERATE.md | — |
| SWD-436 | Sub-task | Tests, CalVer, changelog, App sync for DISTURBANCES lines | Done | SWD-434 | docs/agents/ITERATE.md | — |
| nmpc-input-bias | Task | [Bug] NMPC input bias (u_ref) must step on each accepted plan | Done | — | docs/agents/PLAN-nmpc-input-bias.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/635 (`ff1449e`) |
| SWD-432 | Task | [Sandbox] Room-view temperature forecast oscillates while planned power is smooth | Done | — | docs/agents/SANDBOX-forecast-oscillation.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/634 (`9d815d1`) |
| SWD-431 | Task | [Sandbox] Controller Tuning preview vs room view predictions in HA app plots | Done | — | docs/agents/SANDBOX-preview-room-plots.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/633 (`eb3fa55`) |
| SWD-430 | Task | [Sandbox] Loading animation belongs on NMPC/P countdown timers | Done | — | docs/agents/SANDBOX-kpi-loading.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/632 (`fa64ee6`) |
| SWD-426 | Task | [Tweak] Align NMPC/P timers on one grid; independent solves; KPI loading | Done | — | docs/agents/PLAN-nmpc-p-independent-grid.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/631 (`507873f`) |
| SWD-427 | Sub-task | Shared grid + independent NMPC and P (no extra P after NLP) | Done | SWD-426 | docs/agents/PLAN-nmpc-p-independent-grid.md | — |
| SWD-428 | Sub-task | Loading animation on compute KPI cards while solving | Done | SWD-426 | docs/agents/PLAN-nmpc-p-independent-grid.md | — |
| SWD-429 | Sub-task | Tests, CalVer, changelog, App sync | Done | SWD-426 | docs/agents/PLAN-nmpc-p-independent-grid.md | — |
| SWD-417 | Task | [Sandbox] Forecast temperature jitter vs EKF/OCP integrator substeps | Done | — | docs/agents/SANDBOX-forecast-jitter.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/630 (`eb28be6`) |
| SWD-424 | Sub-task | Keep room-view Forecast on the NMPC air path | Done | SWD-417 | docs/agents/SANDBOX-forecast-jitter.md | — |
| SWD-425 | Sub-task | Tests, CalVer, App sync for NMPC Forecast plot | Done | SWD-417 | docs/agents/SANDBOX-forecast-jitter.md | — |
| SWD-418 | Task | [Bug] NMPC long timer resets when the solve finishes — schedule must stay drift-free | Done | — | docs/agents/PLAN-nmpc-timer-drift.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/628 (`554e9fc`) |
| SWD-419 | Sub-task | Wall-clock epoch: do not restamp NMPC/control timers when a solve finishes | Done | SWD-418 | docs/agents/PLAN-nmpc-timer-drift.md | — |
| SWD-420 | Sub-task | Tests, CalVer, changelog, App sync for drift-free NMPC timer | Done | SWD-418 | docs/agents/PLAN-nmpc-timer-drift.md | — |
| SWD-421 | Task | [Iterate] Room view plots 15-minute steps instead of the 2-hour NMPC trajectory | Done | — | docs/agents/ITERATE.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/629 (`c0a2c13`) |
| SWD-422 | Sub-task | Keep Ingress plots on the installed 2-hour NMPC plan | Done | SWD-421 | docs/agents/ITERATE.md | — |
| SWD-423 | Sub-task | Tests, CalVer, changelog, App sync | Done | SWD-421 | docs/agents/ITERATE.md | — |
| SWD-414 | Task | [Iterate] Room view optimal trajectory still U=0 / 30°C free response | Done | — | docs/agents/ITERATE.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/627 (`434027a`) |
| SWD-415 | Sub-task | Accept NMPC plans that beat zero-heat and plot that trajectory | Done | SWD-414 | docs/agents/ITERATE.md | — |
| SWD-416 | Sub-task | Tests, CalVer, changelog, App sync for trajectory plot | Done | SWD-414 | docs/agents/ITERATE.md | — |
| SWD-408 | Task | [Tweak] Proper Heating Assistant icon for App and HA integration | Done | — | docs/agents/PLAN-heating-assistant-icon.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/625 (`acbd43b`) |
| SWD-409 | Sub-task | Brand mark SVG/PNGs + App and integration wiring | Done | SWD-408 | docs/agents/PLAN-heating-assistant-icon.md | — |
| SWD-410 | Sub-task | Tests, CalVer, changelog, App sync | Done | SWD-408 | docs/agents/PLAN-heating-assistant-icon.md | — |
| SWD-411 | Task | [Iterate] Heat and cool on the fast loop when comfort bounds are already violated | Done | — | docs/agents/ITERATE.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/626 (`ae030d9`) |
| SWD-412 | Sub-task | Fast P comfort fallback and publish actuators on NMPC apply | Done | SWD-411 | docs/agents/ITERATE.md | — |
| SWD-413 | Sub-task | Tests, CalVer, App sync for comfort fallback | Done | SWD-411 | docs/agents/ITERATE.md | — |
| SWD-405 | Task | [Iterate] NMPC planned power stays at 0 kW when cooling is needed | Done | — | docs/agents/ITERATE.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/624 (`68d86cf`) |
| SWD-406 | Sub-task | Refresh NMPC forecast on apply and retry idle zero plans | Done | SWD-405 | docs/agents/ITERATE.md | — |
| SWD-407 | Sub-task | Tests, CalVer, App sync for cooling plan plot | Done | SWD-405 | docs/agents/ITERATE.md | — |
| SWD-400 | Task | [Iterate] NMPC must choose negative heater power when cooling is allowed | Done | — | docs/agents/ITERATE.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/623 (`61c56e7`) |
| SWD-401 | Sub-task | Scale NMPC NLP so SLSQP can choose negative u | Done | SWD-400 | docs/agents/ITERATE.md | — |
| SWD-402 | Sub-task | Tests, CalVer, App sync for signed NMPC u | Done | SWD-400 | docs/agents/ITERATE.md | — |
| SWD-403 | Sub-task | Publish NMPC cycle attrs and dual countdown rings in the UI | Done | SWD-400 | docs/agents/ITERATE.md | — |
| SWD-404 | Sub-task | Tests, cache-bust, changelog, App sync for dual countdown | Done | SWD-400 | docs/agents/ITERATE.md | — |
| SWD-392 | Story | [Explore] Hierarchical nonlinear OCP + P tracking | Done | — | docs/ROADMAP.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/622 (`c1701de`) |
| SWD-393 | Task | [Model] Formulate hierarchical NMPC + P-FF, hold/fail/watchdog | Done | SWD-392 | docs/agents/MODEL-nmpc-p-ff.md | Done — `/sandbox SWD-394` |
| SWD-394 | Task | [Sandbox] Offline NMPC period + closed-loop P eval | Done | SWD-392 | docs/agents/SANDBOX-nmpc-p-ff.md | Done — `/define SWD-395` |
| SWD-395 | Task | [Define] Production NMPC + P, single heater, last-plan hold, 5 h → off + notify | Done | SWD-392 | docs/agents/PLAN-nmpc-p-ff.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/622 (`c1701de`) |
| SWD-396 | Sub-task | Mean OCP + analytic Jacobian + accept/reject (replace QP path) | Done | SWD-395 | docs/agents/PLAN-nmpc-p-ff.md | — |
| SWD-397 | Sub-task | Fast P + heater K_p; EKF uses applied u | Done | SWD-395 | docs/agents/PLAN-nmpc-p-ff.md | — |
| SWD-398 | Sub-task | NLP worker thread + 5 h fail watchdog + notify | Done | SWD-395 | docs/agents/PLAN-nmpc-p-ff.md | — |
| SWD-399 | Sub-task | Timing triple 2 h / 8 substeps / 36 h, Tuning UI, tests, CalVer, App sync | Done | SWD-395 | docs/agents/PLAN-nmpc-p-ff.md | — |
| SWD-389 | Task | [Tweak] Guide PE users on how much data to gather | Done | — | docs/agents/PLAN-pe-data-duration.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/621 |
| SWD-390 | Sub-task | PE page + TUNING duration guidance copy | Done | SWD-389 | docs/agents/PLAN-pe-data-duration.md | — |
| SWD-391 | Sub-task | Tests, CalVer, App sync | Done | SWD-389 | docs/agents/PLAN-pe-data-duration.md | — |
| SWD-385 | Task | [Bug] System Status BAD tag quality despite fine HA sensor measurements | Done | — | docs/agents/PLAN-tag-quality-stale-bad.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/620 |
| SWD-386 | Sub-task | Catalog overlay + prune persisted BAD tag quality | Done | SWD-385 | docs/agents/PLAN-tag-quality-stale-bad.md | — |
| SWD-387 | Sub-task | Republish inbound tags when HA has started | Done | SWD-385 | docs/agents/PLAN-tag-quality-stale-bad.md | — |
| SWD-388 | Sub-task | Tests, CalVer, App sync | Done | SWD-385 | docs/agents/PLAN-tag-quality-stale-bad.md | — |
| SWD-356 | Task | [Iterate] Restart required as Settings repair, not an Update card | Done | — | docs/agents/ITERATE.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/619 |
| SWD-357 | Sub-task | Settings Restart required repair + tombstone MQTT update | Done | SWD-356 | docs/agents/ITERATE.md | — |
| SWD-358 | Sub-task | Tests, CalVer, App sync | Done | SWD-356 | docs/agents/ITERATE.md | — |
| SWD-352 | Task | [Tweak] App update changelog, restart-required Settings card | Done | — | docs/agents/PLAN-app-update-path.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/618 |
| SWD-353 | Sub-task | App CHANGELOG.md for Supervisor update dialog | Done | SWD-352 | docs/agents/PLAN-app-update-path.md | — |
| SWD-354 | Sub-task | Restart-required Settings update entity | Done | SWD-352 | docs/agents/PLAN-app-update-path.md | — |
| SWD-355 | Sub-task | Tests, CalVer, App sync | Done | SWD-352 | docs/agents/PLAN-app-update-path.md | — |
| SWD-349 | Task | [Tweak] PE thermal-mass bounds and prior toward selected room size | Done | — | docs/agents/PLAN-pe-mass-prior.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/617 |
| SWD-350 | Sub-task | Relative C bounds + MAP toward selected room size | Done | SWD-349 | docs/agents/PLAN-pe-mass-prior.md | — |
| SWD-351 | Sub-task | Tests, CalVer, App sync | Done | SWD-349 | docs/agents/PLAN-pe-mass-prior.md | — |
| SWD-344 | Task | [Bug] PE simulation missing heater/disturbances, poor wall init, category copy | Done | — | docs/agents/PLAN-pe-sim-aux-tw0.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/616 |
| SWD-345 | Sub-task | Plot PE heater/disturbances from ID history | Done | SWD-344 | docs/agents/PLAN-pe-sim-aux-tw0.md | — |
| SWD-346 | Sub-task | Compute and apply optimal Tw0 on Simulate | Done | SWD-344 | docs/agents/PLAN-pe-sim-aux-tw0.md | — |
| SWD-347 | Sub-task | Simplify PE category descriptions | Done | SWD-344 | docs/agents/PLAN-pe-sim-aux-tw0.md | — |
| SWD-348 | Sub-task | Tests, cache-bust, CalVer, App sync | Done | SWD-344 | docs/agents/PLAN-pe-sim-aux-tw0.md | — |
| SWD-343 | Task | [Iterate] Clickable PE category guides for low-comfort identification data | Done | — | docs/agents/ITERATE.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/615 |
| SWD-323 | Story | [Explore] Parameter estimation effectiveness and guidance | Done | — | docs/ROADMAP.md | Done — map complete (PR #612) |
| SWD-334 | Task | [Model] Contact-gated UA + occupancy disturbance (no envelope lock) | Done | SWD-323 | docs/agents/MODEL-pe-contact-ua-occupancy.md | Done — SWD-335 shipped |
| SWD-335 | Task | [Define] Robust open-loop PE for household extras | Done | SWD-323 | docs/agents/PLAN-pe-robust-open-loop.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/614 |
| SWD-336 | Sub-task | Identified contact-gated UA in production open-loop PE | Done | SWD-335 | docs/agents/PLAN-pe-robust-open-loop.md | — |
| SWD-337 | Sub-task | Backend dataset category coverage for PE | Done | SWD-335 | docs/agents/PLAN-pe-robust-open-loop.md | — |
| SWD-338 | Sub-task | PE page recommended-data checklist | Done | SWD-335 | docs/agents/PLAN-pe-robust-open-loop.md | — |
| SWD-339 | Sub-task | Tests, val bar, version bump, App sync | Done | SWD-335 | docs/agents/PLAN-pe-robust-open-loop.md | — |
| SWD-332 | Task | [Tweak] Offline PE validation open-loop prediction accuracy | Done | SWD-323 | docs/agents/PLAN-pe-validation-accuracy.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/613 |
| SWD-333 | Sub-task | Harness train/val open-loop score + report | Done | SWD-332 | docs/agents/REPORT-pe-robustness-household.md | — |
| SWD-328 | Task | [Research] Synthesise household-like single-room traces and identify robust PE approaches | Done | SWD-323 | docs/agents/RESEARCH-pe-robustness-household.md | Done — SWD-329 shipped |
| SWD-329 | Task | [Define] Offline PE robustness analysis on synthetic household-like data | Done | SWD-323 | docs/agents/PLAN-pe-robustness-household.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/612 |
| SWD-330 | Sub-task | Offline PE robustness harness + on-demand factorial + report | Done | SWD-329 | docs/agents/REPORT-pe-robustness-household.md | — |
| SWD-326 | Task | [Define] Offline PE combined vs separated/staged benchmark | Done | SWD-323 | docs/agents/PLAN-pe-split-benchmark.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/611 (`9b1e380`) |
| SWD-327 | Sub-task | Offline PE split/staging benchmark harness + report | Done | SWD-326 | docs/agents/REPORT-pe-dataset-separation.md | — |
| SWD-325 | Task | [Model] Formulate PE treatment of hidden wall temperature and staged windows | Done | SWD-323 | docs/agents/MODEL-pe-hidden-tw.md | `/define SWD-326` |
| SWD-324 | Task | [Research] Diagnose current PE and survey applicable improvements | Done | SWD-323 | docs/agents/RESEARCH-pe-effectiveness.md | `/define SWD-326` |
| SWD-322 | Task | [Tweak] Exclude open door/window room samples from Parameter Estimation | Done | — | docs/agents/PLAN-pe-exclude-window-open.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/610 (`ee41ee6`) |
| SWD-321 | Task | [Tweak] Room DISTURBANCES outdoor/solar history as Measured-style points | Done | — | docs/agents/PLAN-disturbances-history-points.md | Done — feature #607; CalVer closeout https://github.com/marcuskrogh/HeatingAssistant/pull/609 |
| SWD-316 | Story | [Explore] Estimation history hole while plots + control OK | Done | — | docs/ROADMAP.md | Done — map complete |
| SWD-319 | Task | [Research] Discriminate id_history JSONL hole vs horizon load ignoring disk | Done | SWD-316 | docs/agents/RESEARCH-estimation-history-hole.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/601 |
| SWD-320 | Task | [Bug] resolve_history(horizon) merges id_history JSONL | Done | SWD-316 | docs/agents/PLAN-resolve-history-horizon-jsonl.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/602 |
| SWD-318 | Task | [Bug] Align ID sample write with plot cadence | Done | SWD-316 | docs/agents/PLAN-id-sample-plot-cadence.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/603 (`58d71a7`) |
| SWD-317 | Task | [Tweak] Surface ID history health on System Status | Done | SWD-316 | docs/agents/PLAN-id-history-status-card.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/605 |
| SWD-315 | Task | [Tweak] Remove IPOPT from parameter estimation — SciPy only | Done | — | docs/agents/PLAN-remove-ipopt-scipy.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/599 (`0397afa`) |
| SWD-311 | Task | [Refine] App-first README and docs cleanup | Done | — | docs/agents/PLAN-app-first-docs.md | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/598 (`ebb8aae`) |
| SWD-312 | Sub-task | Consumer README rewrite + App sync | Done | SWD-311 | docs/agents/PLAN-app-first-docs.md | — |
| SWD-313 | Sub-task | Consumer docs update/delete | Done | SWD-311 | docs/agents/PLAN-app-first-docs.md | — |
| SWD-314 | Sub-task | Maintainer docs + cleanup + remove HACS | Done | SWD-311 | docs/agents/PLAN-app-first-docs.md | — |
| SWD-307 | Task | [Tweak] Calendar versioning YYYY.MM.PATCH (HA-style) | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/597 |
| SWD-308 | Sub-task | Cut over live versions to 2026.08.0 | Done | SWD-307 | (archived) | — |
| SWD-310 | Sub-task | Encode YYYY.MM.PATCH in sync lock + docs | Done | SWD-307 | (archived) | — |
| SWD-309 | Sub-task | Tests for calver lock and assertions | Done | SWD-307 | (archived) | — |
| SWD-300 | Task | [Feature] System Status page, health indicator, and Parameter Estimation rename | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/595 |
| SWD-304 | Sub-task | Backend quality enum + status payload | Done | SWD-300 | (archived) | — |
| SWD-302 | Sub-task | System Status page + health indicator + remove pill | Done | SWD-300 | (archived) | — |
| SWD-303 | Sub-task | Overview system strip + controller KPIs split | Done | SWD-300 | (archived) | — |
| SWD-301 | Sub-task | Hard-cut Parameter Estimation rename | Done | SWD-300 | (archived) | — |
| SWD-305 | Sub-task | Tests + version bump + package sync | Done | SWD-300 | (archived) | — |
| SWD-299 | Bug | [Bug] Identification KPIs (model fit / R² / RMSE / Estimated) not populating Overview or System Identification index | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/593 |
| SWD-298 | Bug | [Bug] Door/window sensors do not turn off heaters after configured debounce — App missing window override | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/592 |
| SWD-297 | Bug | [Bug] Applied / measured solar gain stuck at 0 — App hass_states hardcodes solar_gain_measured | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/590 |
| SWD-296 | Bug | [Bug] Sysid Apply Parameters not restored — defaults on reload + panel jumps to overview | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/588 |
| SWD-289 | Task | [Define] Restore system identification page — end App sysid no-ops + fix panel chart imports | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/586 |
| SWD-293 | Sub-task | Fix sysid panel ES-module imports/exports + cache bust | Done | SWD-289 | (archived) | — |
| SWD-292 | Sub-task | Restore engine sysid modules deleted in SWD-262 | Done | SWD-289 | (archived) | — |
| SWD-294 | Sub-task | Wire P0 compute services + publish sysid/open-loop sensors | Done | SWD-289 | (archived) | — |
| SWD-290 | Sub-task | Wire Apply/persist + parameter_history on controller_config | Done | SWD-289 | (archived) | — |
| SWD-295 | Sub-task | Wire DatasetStore create/delete under App data_dir | Done | SWD-289 | (archived) | — |
| SWD-291 | Sub-task | Regression tests + version 2.0.27 + App package sync | Done | SWD-289 | (archived) | — |
| SWD-288 | Bug | [Bug] Climate card setpoints reset to default — overview and room view cannot change target or comfort band | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/584 |
| SWD-286 | Bug | [Bug] Room temperature plot ignores schedule comfort_offset — constraints stay at room default | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/582 |
| SWD-287 | Bug | [Bug] Expanded schedule on Schedules detail collapses on its own during reconfiguration | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/582 |
| SWD-285 | Bug | [Bug] Controller Tuning preview ignores unapplied params — only works after Apply | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/580 |
| SWD-284 | Bug | [Bug] Room view Price plot missing historical data — App never publishes electricity_price sensor | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/578 |
| SWD-283 | Bug | [Bug] Large whitespace between Save Current Window inputs on mobile | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/576 |
| SWD-282 | Bug | [Bug] Solar gain plot stuck at zero despite High exposure — App room build drops aperture | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/574 |
| SWD-281 | Task | [Iterate] App update clears room-plot / ID history — persist under /data like original integration | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/572 |
| SWD-280 | Task | [Iterate] Climate heat-pump actuation missing after thin bridge — planned cooling never reaches HA entity | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/570 |
| SWD-279 | Task | [Iterate] Plot forecasts still flat — JSON-safe attrs, weather.get_forecasts, linearised from estimated output | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/568 |
| SWD-278 | Task | [Iterate] Incomplete plot forecasts — wire outdoor/solar/price into MPC compute + MQTT attrs | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/567 |
| SWD-277 | Task | [Iterate] Plot samples too dense + empty forecasts — gate history to update_interval and expose MPC trajectories | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/566 |
| SWD-276 | Task | [Iterate] KPIs/plots flat overnight — App has no wall-clock history/control ticker | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/565 |
| SWD-275 | Task | [Iterate] MQTT rc=5 — SUPERVISOR_TOKEN missing without with-contenv entrypoint | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/564 |
| SWD-274 | Task | [Iterate] MQTT rc=5 — SUPERVISOR_TOKEN missing without hassio_api | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/563 |
| SWD-273 | Task | [Iterate] MQTT still disconnected after mqtt:need — one-shot discovery + ignored SSL/endpoint | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/560 |
| SWD-271 | Task | [Iterate] Streamline config UX — searchable HA entity picker + Environment recommendations | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/559 |
| SWD-270 | Task | [Iterate] Ingress shows MQTT disconnected — App missing Supervisor Mosquitto credentials | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/558 |
| SWD-269 | Task | [Iterate] Ingress features empty / Controller Tuning 502 after MQTT non-blocking start | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/557 |
| SWD-268 | Task | [Iterate] Ingress 502 Bad Gateway after MQTT update — App not ready | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/554 |
| SWD-267 | Task | [Iterate] Ingress entity picker only shows App sensors — cannot wire HA room temperatures | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/551 |
| SWD-266 | Task | [Iterate] Ingress panel LOAD ERROR — bare module path fails dynamic import | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/550 |
| SWD-265 | Task | [Iterate] Ingress UI stuck on Loading App API | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/549 |
| SWD-264 | Task | [Iterate] Ingress UI 404 — static assets missing from pip install | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/548 |
| SWD-263 | Task | [Iterate] App rejects --options-path and crash-loops on start | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/547 |
| SWD-262 | Task | [Iterate] Finish HAOS App: Ingress parity, thin-only tree, port clash | Done | — | (archived) | Done — https://github.com/marcuskrogh/HeatingAssistant/pull/546 |
| SWD-255 | Task | HAOS App + thin MQTT integration (compute isolation) | Done | — | (archived) | Done |
| SWD-258 | Sub-task | App packaging skeleton (sync + version lock) | Done | SWD-255 | (archived) | — |
| SWD-259 | Sub-task | Thin MQTT integration (entity↔tag bridge) | Done | SWD-255 | (archived) | — |
| SWD-260 | Sub-task | MQTT contract (topics, bindings, status) | Done | SWD-255 | (archived) | — |
| SWD-261 | Sub-task | Move compute into App (parity + persistence) | Done | SWD-255 | (archived) | — |
| SWD-257 | Sub-task | Port dashboard to App Ingress | Done | SWD-255 | (archived) | — |
| SWD-256 | Sub-task | E2E hardening (load isolation + regressions) | Done | SWD-255 | (archived) | — |
| SWD-254 | Bug | [Bug] Remove dual-mode nonlinear MPC (revert to pre-SWD-240) — HA hang | Done | — | (archived) | Done |
| SWD-238 | Story | Dual-mode MPC (linear / non-linear) | To Do | — | — | Dual-mode removed from main by SWD-254; optional Story closeout |
| SWD-248 | Task | [Bug] stop NMPC hang (executor, timeout, SciPy horizon cap) | Done | — | — | Done — superseded by SWD-254; PR #542 closed |

## Log

Frozen with the table above on 14 Dec 2026. Do not append. Later status belongs on the Linear issue.

- 2026-09-25 — `/ship` SWD-571 via PR #692 (`39708164`): Overview MPC Load can show above 100% when the planner overruns; review CLEAN (focused); changelog `# 2026.09.36`. Next: Done.
- 2026-09-21 — `/review-fix` SWD-571 CLEAN (focused): 0 blockers / 0 should-fix. COMMENT review (cannot APPROVE own PR). Next `/ship SWD-571`.
- 2026-09-21 — `/implement` SWD-571: uncap `mpcLoadPercent`; 108.8 s / 90 s → 121%. Gauge bar still saturates at 100% width. Dual tree synced. Next `/review-fix SWD-571`.
- 2026-09-21 — `/define` SWD-571: uncap Overview MPC Load percent when the planner overruns 10% of the sample interval. Gauge bar may stay full. PLAN `docs/agents/PLAN-mpc-load-uncap.md`. Class tweak / delta-fast. Next `/implement SWD-571`.
- 2026-09-21 — `/define`+`/architect`+`/implement` SWD-573: background PE overlay session; close hides; Stop cancels; Overview/Tuning/PE banners + Estimating nav chip; exclusive start. PLAN `docs/agents/PLAN-pe-background-progress.md`. Next `/test SWD-573`.
- 2026-09-21 — `/ship` SWD-572 via PR #693 (`d875c8f9`): 1R1C Identification, room plots, wall IC; review CLEAN (focused); changelog `# 2026.09.29`. Next: Done.
- 2026-09-21 — `/iterate` SWD-572 from SWD-570: Identification still 2R2C splits/Tw0; room/ID plots still had wall series; Tw0 could write into `x[n:]`. Artifact `docs/agents/ITERATE-1r1c-surfaces.md`. Relates SWD-570. Next `/implement SWD-572`.
- 2026-09-21 — `/define` SWD-570: live control is NMPC (`U*[k]`), not NMPC+P. Canonical `docs/agents/CONTROL.md`. Stale two-rate docs marked historical. Next `/implement SWD-570`.
- 2026-09-21 — `/model`+`/define`+`/architect` SWD-570: live plant is 1R1C (user). MODEL `docs/agents/MODEL-1r1c.md`, PLAN `docs/agents/PLAN-1r1c-control.md`, ARCH `docs/agents/ARCHITECTURE-1r1c-control.md`. Next `/implement SWD-570`.
- 2026-09-20 — `/model` SWD-570: CD-Kalman with \(K_w=0\) (latent wall ODE); not UKF. Artifact `docs/agents/MODEL-state-estimation.md`. Branch `cursor/constrained-cdkf-wall-5de1` (no PR). Relates SWD-564. Next `/define SWD-570`. Superseded by 1R1C plant.
- 2026-09-17 — `/ship` SWD-561 via PR #688 (`6e0798ce`): revert fake 2 h PE origin stride; keep η plateau, best-RMS overlay, wait/cancel. Review CLEAN (focused). CI green (6 checks). Overnight 24 h PE was not a gate. Next: Done.
- 2026-09-17 — `/test`+`/restructure`+`/review` SWD-561: pytest 48 passed (stall, N-step grid, CalVer). No extra structure. CLEAN focused. Next `/ship SWD-561` on https://github.com/marcuskrogh/HeatingAssistant/pull/688.
- 2026-09-17 — `/define`+`/architect` SWD-561: revert fake 2 h / stride-8 PE origins; keep η plateau, best-RMS overlay, wait/cancel. PLAN `docs/agents/PLAN-revert-pe-slow-origin-grid.md`. Relates SWD-558 / SWD-557. Sub-tasks SWD-562–563. Branch `cursor/swd-561-revert-pe-slow-origin-9845`. Overnight 24 h PE is parallel. Next `/implement SWD-561`.
- 2026-09-16 — `/ship` SWD-558 via PR #687 (`4e5d51c5`): PE origin stride 8 @ 15 min, η plateau on capped jobs, overlay best RMS; wait follows cap then cancel. Review CLEAN (focused). Changelog `# 2026.09.25`. Overnight 24 h PE was not a gate. Next: Done.
- 2026-09-16 — CI fix: η plateau only when PE has a compute cap; uncapped identifiability tests keep SciPy. pytest-slow rest had failed on Q_int / heater scale.
- 2026-09-16 — `/review` SWD-558 CLEAN (focused, sequential). Next `/ship SWD-558` — stop before merge unless CI is green. Overnight 24 h PE is still parallel.
- 2026-09-16 — `/test`+`/restructure` SWD-558: extra origin-stride lock; extract `_pe_eta_from_misfit` / `_note_pe_best_eta` / `_raise_if_pe_eta_plateaued`. Next `/review SWD-558`.
- 2026-09-16 — `/implement` SWD-558: origin stride 8 @ 15 min, PeEtaPlateau, overlay eta_best, waitForPeJob follows cap_s then cancel. CalVer 2026.09.25. Next `/test SWD-558`.
- 2026-09-16 — `/architect` SWD-558: shape stamp `docs/agents/ARCHITECTURE-pe-optimizer-stall.md` — pe_origin_stride, PeEtaPlateau, best-RMS overlay. Next `/implement SWD-558`.
- 2026-09-16 — `/define` SWD-558: PE floors on 2 h cap; KPI is last spike not best RMS; origin_stride=1. PLAN `docs/agents/PLAN-pe-optimizer-stall.md` (bug / fix-fast). Story SWD-557 Relates. Sub-tasks SWD-559–560. Branch `cursor/swd-558-pe-optimizer-stall-67bc`. Overnight 24 h is parallel. Next `/architect SWD-558`.
- 2026-09-15 — `/ship` SWD-554 via PR #686 (`4fffaae4`): room plots show EKF wall history and forecast (gray); review CLEAN (focused); changelog `# 2026.09.24`. Next: Done.
- 2026-09-15 — `/review-fix` SWD-554 CLEAN (focused): live Wall Forecast refresh. Next closeout merge https://github.com/marcuskrogh/HeatingAssistant/pull/686.
- 2026-09-15 — `/define`+`/implement` SWD-554: room temperature plot shows EKF wall history + plan-roll forecast (gray). Relates SWD-548. Next `/review-fix SWD-554`.
- 2026-09-15 — `/ship` SWD-551 via PR #685 (`5a0f9048`): room plots share one time-axis plot box; review CLEAN (focused); changelog `# 2026.09.24`. Next: Done.
- 2026-09-15 — `/review` SWD-551 CLEAN (focused, sequential). COMMENT on PR #685. Browser: aligned at 1296px and 503px. Next `/ship SWD-551`.
- 2026-09-15 — `/restructure` SWD-551: no leftover catalog breach on `chart-align.js` / TimeSeriesChart. Next `/review SWD-551`.
- 2026-09-15 — `/test` SWD-551: spec lock `panel_chart_align.harness.mjs`; panel syntax 58 files; CalVer tests 21 passed (`--noconftest`); working surface: room-plot-align-preview.html. Next `/restructure SWD-551`.
- 2026-09-15 — `/implement` SWD-551: shared plot box + time domain; room-view `alignGroup`. Next `/test SWD-551`.
- 2026-09-15 — `/architect` SWD-551: shape stamp `docs/agents/ARCHITECTURE-room-view-plot-grid-alignment.md` — chart-align.js + TimeSeriesChart `alignGroup`. Next `/implement SWD-551`.
- 2026-09-15 — `/define` SWD-551: room view time grids and NOW do not share a plot box (y vs y2 padding). PLAN `docs/agents/PLAN-room-view-plot-grid-alignment.md` (bug / fix-fast). Sub-tasks SWD-552–553. Branch `cursor/swd-551-room-plot-grid-4b29`. Draft PR https://github.com/marcuskrogh/HeatingAssistant/pull/685. Next `/architect SWD-551`.
- 2026-09-11 — `/implement` SWD-545: off-period NMPC bounds are frost-floor only; schedule-off no longer zeros heaters; trajectory uses NMPC grid. Next `/test SWD-545`.
- 2026-09-11 — `/define` SWD-545: NMPC horizon ignores scheduled comfort/off for preheat; Sub-tasks SWD-546/547; branch `cursor/nmpc-schedule-horizon-605a`. Next `/implement SWD-545`.
- 2026-09-10 — `/ship` SWD-539 via PR #680 (`7c7ef1e9`): even 1px planner-card frames; review CLEAN (focused); changelog `heating_assistant/CHANGELOG.md` `# 2026.09.22`. Next: Done.
- 2026-09-09 — `/ship` SWD-536 via PR #678 (`e56b7edc`): one Next Compute ring and mode-general MPC Load; review CLEAN (focused); changelog `heating_assistant/CHANGELOG.md` `# 2026.09.21`. Next: Done.
- 2026-09-09 — `/iterate` SWD-526 from SWD-522: mode-card design, Apply-to-switch, operator timing knobs. Next `/review-fix SWD-526`.
- 2026-09-09 — `/ship` SWD-522 via PR #672 (`4cc5a506`): exclusive linear vs nonlinear MPC; NMPC holds `U*` (ZOH); two-layer P and heater P gain gone; inner climate setpoint mapping stays. Review CLEAN (focused). Changelog `heating_assistant/CHANGELOG.md` `# 2026.09.18`. Next: Done.
- 2026-09-09 — `/review-fix` SWD-522 CLEAN (focused): 0 blockers / 0 should-fix. Next `/ship SWD-522`.
- 2026-09-09 — `/define` SWD-522: exclusive linear vs NMPC on Tuning; Sub-tasks SWD-523/524/525; branch `cursor/swd-522-mpc-mode-choice-58e6`. Next `/implement SWD-522`.
- 2026-09-08 — `/ship` SWD-513: merged #670 as `16319e7d`. Task Done. Changelog `# 2026.09.16`.
- 2026-09-08 — `/review-fix` SWD-513 CLEAN (focused Core+Integration). COMMENT on PR #670 (self-review cannot REQUEST_CHANGES). Harness now locks CONTROL wrap cap and flag. Next closeout merge.
- 2026-09-08 — `/iterate` SWD-513 In Review: wrap overlay no longer fights idle computing flags; PR https://github.com/marcuskrogh/HeatingAssistant/pull/670. Next `/review-fix SWD-513`.
- 2026-09-08 — `/ship` SWD-510: Overview health from current configured sensors only on PR https://github.com/marcuskrogh/HeatingAssistant/pull/668. Changelog `# 2026.09.15`.
- 2026-09-08 — `/define` SWD-510: Overview health from current configured sensors only; Sub-tasks SWD-511/SWD-512; branch `swd-510-sensor-health-config-cycle`; draft PR https://github.com/marcuskrogh/HeatingAssistant/pull/668; Next `/architect SWD-510`.
- 2026-09-08 — `/ship` SWD-516: merged #669 as `8170dd4d`. Task Done. Changelog `# 2026.09.14`.
- 2026-09-07 — `/ship` SWD-503: merged #665 as `083cbe3`. Task Done. Changelog `# 2026.09.11`.
- 2026-09-07 — `/review` SWD-503 CLEAN (focused sequential). GitHub blocked self-APPROVE; COMMENT on PR #665. Next closeout merge.
- 2026-09-06 — `/sandbox` SWD-503 iteration 1 (post-merge after SWD-481): single N-step MLE matches production η/θ with 99 vs 432 evals. Next operator verdict (`/implement` or delta).
- 2026-09-06 — `/ship` SWD-497: merged #663 as `74934ce`. Task Done. Changelog `# 2026.09.10`.
- 2026-09-06 — `/sandbox` SWD-497 iteration 5: normalised RMS η vs η_tol=2 (1 °C). Next operator verdict.
- 2026-09-06 — `/sandbox` SWD-497 (post-merge after SWD-486): log-scale popup KPIs + Jacobian FD check. Next operator verdict.
- 2026-09-06 — `/ship` SWD-494: merged #662 as `caab25b`. Task Done. Changelog `# 2026.09.9`.
- 2026-09-06 — `/review` SWD-494 CLEAN (focused sequential, skip Integration). COMMENT on PR #662. Next closeout merge after CI.
- 2026-09-06 — `/test`+`/restructure` SWD-494: spec locks for wrap+15s+closest guard; CRAP runner skips JS; no live HA panel (harness is the working surface). Extracted `wrapOverlayCapS`. Next `/review SWD-494`.
- 2026-09-06 — `/define`+`/architect`+`/implement` SWD-494: wrap-aware computing overlay on NEXT CONTROL / NEXT NMPC; CalVer 2026.09.9. Next `/test SWD-494`.
- 2026-09-06 — `/ship` SWD-491: review CLEAN (focused sequential, COMMENT). Next merge #660.
- 2026-09-06 — `/review` SWD-491 CLEAN (focused sequential). COMMENT on PR #660. Next `/ship SWD-491`.
- 2026-09-06 — `/restructure` SWD-491: no extract. Helper already sits next to period-editor locals; `[hidden]` is the campground CSS fix. Next `/review SWD-491`.
- 2026-09-06 — `/test` SWD-491: DOM spec lock renders one Evening card, expands editor, hides empty inactive; source lock still requires ensureWhenState. CRAP runner skips JS. Next `/restructure SWD-491`.
- 2026-09-06 — `/implement` SWD-491: restored `ensureWhenState`; inactive header honors `hidden`. PR https://github.com/marcuskrogh/HeatingAssistant/pull/660. Next `/test SWD-491`.
- 2026-09-06 — `/define`+`/architect` SWD-491: periods counted but not rendered (`ensureWhenState` dropped). Next `/implement SWD-491`.
- 2026-09-06 — `/ship` SWD-486: merged #661 as `c8068a3`. Task Done. Changelog `# 2026.09.7`.
- 2026-09-06 — `/ship` SWD-486 review CLEAN (focused sequential, COMMENT) on PR #661. Next closeout merge (CalVer 2026.09.7 after main 2026.09.6).
- 2026-09-06 — `/ship` SWD-486 remaining: implement promote of PE progress popup. Next test → restructure → review → closeout.
- 2026-09-05 — `/sandbox` SWD-486 iteration 3: N-step eval time vs window (6 h–5 d) on production PEM. Next operator verdict.
- 2026-09-05 — `/sandbox` SWD-486 iteration 2: J-toward-zero plot, larger countdown, no ftol jargon. Next operator verdict.
- 2026-09-05 — `/sandbox` SWD-486 (post-merge after SWD-481): live PE popup isolation `sandbox/pe-progress/`. Next operator verdict.
- 2026-09-05 — `/review` SWD-487 CLEAN (focused sequential). Fast suite 1152 passed, 88 skipped, 18 deselected. PR https://github.com/marcuskrogh/HeatingAssistant/pull/658. Next `/ship SWD-487`.
- 2026-09-05 — `/test`+`/harden` SWD-487: EMA spec locks + SWD-462/432; panel cache-bust fallback 150. No extract. Next `/review SWD-487`.
- 2026-09-04 — `/ship` SWD-481 remaining: N-step PEM + Advanced cap + CalVer 2026.09.4; review CLEAN (focused sequential) on PR #657. Next merge.
- 2026-09-04 — `/ship` SWD-477: merged #656 as `fc124b0`. Task Done. Changelog `# 2026.09.3` already on the delivery PR.
- 2026-09-04 — `/review` SWD-477 CLEAN (focused sequential). COMMENT on PR #656 (`6d769ae`; GitHub blocks self-APPROVE). Next `/ship SWD-477`.
- 2026-09-04 — `/restructure` SWD-477: split fitted Tw0 lookup by dataset vs window. Next `/review SWD-477`.
- 2026-09-04 — `/test` SWD-477: spec locks + midpoint fallback; 24 passed. Next `/restructure SWD-477`.
- 2026-09-04 — `/implement` SWD-477: fitted Tw0 persist + simulate resolve. PR https://github.com/marcuskrogh/HeatingAssistant/pull/656. Next `/test SWD-477`.
- 2026-09-04 — `/define` SWD-477: fitted Tw0 for current parameter set; PLAN-pe-fitted-tw0.md. Next implement.
- 2026-09-03 — `/ship` SWD-476: merged #655 as `ed674fc`. Task Done. Changelog `# 2026.09.2` already on the delivery PR.
- 2026-09-03 — `/review` SWD-476 CLEAN (focused sequential). COMMENT on PR #655. Next ship merge.
- 2026-09-03 — `/restructure` SWD-476: collapsed-lead unit already removed; host/catalog/engine split unchanged. Next `/review SWD-476`.
- 2026-09-03 — `/test` SWD-476: collapsed wrap has no lead; open inset still writes Description. Motion/load locks from SWD-475 still pass. CRAP runner is Python-only. Next `/restructure SWD-476`.
- 2026-09-03 — `/iterate` SWD-476 from SWD-475: collapsed KPI cards have no description sentence; Description stays in the open inset. Next `/test SWD-476`.
- 2026-09-03 — `/ship` SWD-475 via PR #654 (`00f1cc1`): same-card KPI expand motion with viewport follow; Overview NMPC Load vs room Regulator Load; Description topic and row separators; CalVer 2026.09.1; review CLEAN (focused); changelog `heating_assistant/CHANGELOG.md` `# 2026.09.1`. Next Done.
- 2026-09-03 — `/review` SWD-475 CLEAN (focused sequential). COMMENT on PR #654 (self-review cannot APPROVE). Next ship merge.
- 2026-09-03 — `/restructure` SWD-475: drop unused mixed `mpcLoadDetail`; drop leftover dotted-leader span. Host/catalog/engine split stays. Next `/review SWD-475`.
- 2026-09-03 — `/test` SWD-475: catalog harness executes NMPC-only vs Regulator+NMPC payloads (3% / 9% fixture). Host harness locks Description topic. CRAP tool is Python-only; JS paint/FLIP are flat maps. Next `/restructure SWD-475`.
- 2026-09-03 — `/implement` SWD-475: promote sandbox expand motion, Description topic, NMPC Load vs Regulator Load into production. CalVer 2026.09.1. Next `/test SWD-475`.
- 2026-09-03 — `/sandbox` SWD-475 iteration 3: NMPC Load (Overview) vs Regulator Load (room), subsections, faint leaders. Next `/sandbox SWD-475` or `/implement SWD-475`.
- 2026-09-03 — `/sandbox` SWD-475 iteration 2: nested inset for description + values inside the outer KPI frame. Next `/sandbox SWD-475` or `/implement SWD-475`.
- 2026-09-03 — `/sandbox` SWD-475 (post-merge after SWD-474): FLIP move + same-card grow + viewport follow in `sandbox/kpi-expand/`. Artifact `docs/agents/SANDBOX-kpi-expand-motion.md`. No PR. Next `/sandbox SWD-475` or `/implement SWD-475`.
- 2026-09-03 — `/ship` SWD-474 via PR #653 (`412eb31`): one-sentence KPI description on Overview and room cards; CalVer 2026.09.0; review CLEAN (focused); changelog `heating_assistant/CHANGELOG.md` `# 2026.09.0`. Next Done.
- 2026-09-03 — `/review` SWD-474 CLEAN (focused sequential). COMMENT on PR #653. Next ship merge.
- 2026-09-03 — `/test`+`/restructure` SWD-474: harness locks collapsed lead text; kpi-expand host campground OK. Next `/review SWD-474`.
- 2026-09-03 — `/iterate` SWD-474 from SWD-469: always-visible one-sentence KPI description; CalVer 2026.09.0. Next `/test SWD-474`.
- 2026-09-02 — `/ship` SWD-469 via PR #652 (`cdd42be`): expandable Overview/room KPI cards; last NMPC duration on mpc_performance; review CLEAN (focused); changelog `heating_assistant/CHANGELOG.md` `# 2026.08.41`. Next Done.
- 2026-09-02 — `/review` SWD-469 CLEAN (focused sequential). COMMENT on PR #652. last NMPC duration wraps `solve_nmpc_blocking`; overview harness `appendChild` matches DOM move. Next ship merge.
- 2026-09-02 — `/ship` SWD-469 remaining: architect, sandbox accept, implement expand host + last NMPC duration, tests 4 passed + node harness, CalVer 2026.08.41. Next `/review SWD-469`.
- 2026-09-02 — `/define` SWD-469: PLAN `docs/agents/PLAN-kpi-expand-detail.md` (feature / feature-standard, sandbox inject). Click KPI → top of section + detail panel; last NMPC duration on expand. Sub-tasks SWD-470–473. Next `/architect SWD-469`.
- 2026-08-31 — `/ship` SWD-465 via PR #651 (`3719368`): P and room Forecast stay on the original NMPC air trajectory for the 2 h window; review CLEAN (focused); changelog `heating_assistant/CHANGELOG.md` `# 2026.08.40`. Next Done.
- 2026-08-31 — `/test`+`/restructure` SWD-465: 93 passed. Wind-stable leftover `T_ref`; pad-past-end and no-plan `_forecast_T`. `_pad_plan_tail` campground OK (flat C=6). Next `/review SWD-465`.
- 2026-08-31 — `/test`+`/harden` SWD-465: 87 passed (frozen T_ref, input-bias, deadband, plot grid, forecast resim, SWD-395). Copy at accept only. Next `/review SWD-465`.
- 2026-08-31 — `/implement` SWD-465 In Progress: freeze P `T_ref` copies at accept; PR https://github.com/marcuskrogh/HeatingAssistant/pull/651. Next `/test SWD-465`.
- 2026-08-31 — `/define` SWD-465: PLAN `docs/agents/PLAN-p-frozen-nmpc-tref.md` (bug / fix-fast). P tracks accept-time NMPC `(T_ref, u_ref)` for the 2 h window; Forecast resim stays plot-only. Sub-tasks SWD-466–467. Next `/implement SWD-465`.
- 2026-08-30 — `/ship` SWD-462 via PR #650 (`27ccf06`): historical solar gain follows weather cloud cover; review-fix CLEAN (focused); changelog `heating_assistant/CHANGELOG.md` `# 2026.08.39`. Next Done.
- 2026-08-30 — `/review-fix` SWD-462 CLEAN (focused sequential): 0 blockers / 0 should-fix. APPROVE on PR #650. Next `/ship SWD-462`.
- 2026-08-30 — `/define` SWD-462: PLAN `docs/agents/PLAN-solar-gain-cloud-cover.md` (bug / fix-fast). Historical solar k=0 must use cloud cover; Sub-tasks SWD-463–464. Next `/implement SWD-462`.
- 2026-08-30 — `/ship` SWD-459 via PR #649 (`3a30be0`): PE Heating Input uses cooling capacity for `u < 0`; review-fix CLEAN (focused); changelog `heating_assistant/CHANGELOG.md` `# 2026.08.38`. Next Done.
- 2026-08-30 — `/ship` SWD-459 closeout: merged `origin/main`; CalVer 2026.08.38 (main shipped 37). Changelog `heating_assistant/CHANGELOG.md` `# 2026.08.38`. Next merge PR #649.
- 2026-08-30 — `/review-fix` SWD-459 CLEAN (focused sequential): 0 blockers / 1 should-fix (cooling fallback to heating gain) fixed forward. COMMENT on PR #649. Next `/ship SWD-459`.
- 2026-08-30 — `/harden` SWD-459: heat-only `can_cool` guard; drop stray GSHP pellet comment. Next `/review-fix SWD-459`.
- 2026-08-30 — `/test` SWD-459: 1088 passed / 88 skipped / 18 deselected (fast). Extra partial-cool and heat-only PE series. No extra product behaviour. Next `/harden SWD-459`.
- 2026-08-30 — `/implement` SWD-459 In Progress: PE Heating Input uses cooling capacity for `u < 0`; CalVer 2026.08.38. Next `/test SWD-459`.
- 2026-08-30 — `/define` SWD-459: PLAN `docs/agents/PLAN-pe-asymmetric-cooling.md` (bug / fix-fast). PE Heating Input used heating capacity for negative `u`; Sub-tasks SWD-460–461. Next `/implement SWD-459`.
- 2026-08-30 — `/ship` SWD-456 via PR #648 (`87be700`): restore NMPC plan on plots and heater command; review-fix CLEAN (focused); changelog `heating_assistant/CHANGELOG.md` `# 2026.08.37`. Next Done.
- 2026-08-30 — `/review-fix` SWD-456 CLEAN (focused sequential): 0 blockers / 0 should-fix. COMMENT on PR #648. Next `/ship SWD-456`.
- 2026-08-30 — `/harden` SWD-456: import sits with the other `nmpc_timing` helpers on `TickerMixin`; `_slow_slot_start` still one branch. No extract. Next `/review-fix SWD-456`.
- 2026-08-30 — `/test` SWD-456: 75 passed (SWD-456, input-bias, SWD-426/414/395, CalVer). Added None-epoch `_slow_slot_start` and `_u_prev` lock. Working surface: none (no live HA). Next `/harden SWD-456`.
- 2026-08-30 — `/iterate` SWD-456 In Progress: import `slow_slot_start_s` so NMPC apply can install the plan; PR https://github.com/marcuskrogh/HeatingAssistant/pull/648; CalVer 2026.08.37. Next `/test SWD-456`.
- 2026-08-30 — `/ship` SWD-453 via PR #647 (`5d4f748`): background PE job so Ingress does not drop week-length fits; review-fix CLEAN (focused); changelog `heating_assistant/CHANGELOG.md` `# 2026.08.36`. Next Done.
- 2026-08-30 — `/review-fix` SWD-453 CLEAN (focused sequential): 0 blockers / 0 should-fix. COMMENT on PR #647. Next `/ship SWD-453`.
- 2026-08-30 — `/harden` SWD-453: clump PE worker args into `_PeJobWork`; snapshot copy extracted. Next `/review-fix SWD-453`.
- 2026-08-30 — `/test` SWD-453: 1080 passed / 88 skipped / 18 deselected (fast). Extra HTTP double-start while running. No extra product behaviour. Next `/harden SWD-453`.
- 2026-08-30 — `/implement` SWD-453 In Progress: background PE job + Ingress poll; CalVer 2026.08.36; PR https://github.com/marcuskrogh/HeatingAssistant/pull/647. Next `/test SWD-453`.
- 2026-08-30 — `/define` SWD-453: PLAN `docs/agents/PLAN-pe-week-load-failed.md` (bug / fix-fast). Background PE job so Ingress does not drop one-week fits; Sub-tasks SWD-454–455. Next `/implement SWD-453`.
- 2026-08-30 — `/ship` SWD-450 via PR #646 (`e9af33c`): catalog overlay keeps weather/price forecast attrs; review-fix CLEAN (focused); changelog `heating_assistant/CHANGELOG.md` `# 2026.08.35`. Next Done.
- 2026-08-30 — `/review-fix` SWD-450 CLEAN (focused sequential): 0 blockers / 0 should-fix. COMMENT on PR #646. Next `/ship SWD-450`.
- 2026-08-30 — `/harden` SWD-450: outdoor °C extracted to `_temperature_from_tag`; overlay comment explains attr re-attach vs MQTT scalar-only. Next `/review-fix SWD-450`.
- 2026-08-30 — `/test` SWD-450: 52 passed / 1 skipped (catalog overlay, SWD-278/279/385, price history, CalVer). No extra tests. Next `/harden SWD-450`.
- 2026-08-30 — `/implement` SWD-450 In Progress: catalog overlay preserves weather/price forecast attrs; skip non-numeric catalog states; outdoor °C falls back to weather `temperature` attr; CalVer 2026.08.35; PR https://github.com/marcuskrogh/HeatingAssistant/pull/646. Next `/test SWD-450`.
- 2026-08-30 — `/ship` SWD-447 via PR #645 (`d82931e`): Ingress LOAD ERROR — `extendDatasetToNow` imported from `room-charts.js`; review-fix CLEAN (focused); changelog `heating_assistant/CHANGELOG.md` `# 2026.08.34`. Next Done.
- 2026-08-30 — `/review-fix` SWD-447 CLEAN (focused): 0 blockers / 0 should-fix. COMMENT on PR #645. CI green. Next `/ship SWD-447`.
- 2026-08-30 — `/iterate` SWD-447 In Progress: Ingress LOAD ERROR — `extendDatasetToNow` imported from `room-charts.js`; PR https://github.com/marcuskrogh/HeatingAssistant/pull/645; CalVer 2026.08.34. Next `/test SWD-447`.
- 2026-08-29 — `/adopt` SWD-444 characterize: lock suite 68 passed / 5 skipped / 6 deselected. Branch `cursor/swd-444-adopt-estimation-1253`. Next `/implement SWD-444`.
- 2026-08-29 — `/ship` SWD-443 via PR #640 (`1421b56`): ControlEngine build/preview mixins; changelog skipped (internal structure). Next `/adopt SWD-444`.
- 2026-08-29 — `/review-fix` SWD-443 CLEAN (focused): 0 blockers / 0 should-fix. COMMENT on PR #640. Lock suite 223 passed / 5 skipped. Next `/ship SWD-443`.
- 2026-08-29 — `/harden` SWD-443: DRY live forecast cache via `_snapshot_from_controller`; flatten preview nested tries. Lock suite 223 passed / 5 skipped. PR https://github.com/marcuskrogh/HeatingAssistant/pull/640. Next `/review-fix SWD-443`.
- 2026-08-29 — `/adopt` SWD-443 characterize: lock suite 221 passed / 5 skipped on current `control_loop.py`. Branch `cursor/swd-443-adopt-control-engine-1253`. Next `/implement SWD-443`.
- 2026-08-29 — `/ship` SWD-442 via PR #639 (`3ac73c7`): HeatingRuntime mixins for ticker/NMPC/`hass_states`/wiring/history; changelog skipped (internal structure). Next `/adopt SWD-443`.
- 2026-08-29 — `/review-fix` SWD-442 CLEAN (focused): 0 blockers / 0 should-fix. COMMENT on PR #639. Lock suite 132 passed / 1 skipped. Next `/ship SWD-442`.
- 2026-08-29 — `/adopt` SWD-442 implement: HeatingRuntime mixins for ticker/NMPC/`hass_states`/wiring/history; PR https://github.com/marcuskrogh/HeatingAssistant/pull/639. Lock suite 132 passed / 1 skipped. Next `/review-fix SWD-442`.
- 2026-08-29 — `/ship` SWD-441 via PR #638 (`3b4122d`): controller facade split into SDE/EKF/linearised/MPC modules; changelog skipped (internal structure). Next `/adopt SWD-442`.
- 2026-08-29 — `/ship` SWD-437 via PR #637 (`07c3ac0`): gated P deadband when NMPC is near zero; live `p_deadband` / `u_ref_gate`; review-fix CLEAN (focused); changelog `heating_assistant/CHANGELOG.md` `# 2026.08.33`. Next Done.
- 2026-08-29 — `/review-fix` SWD-441 CLEAN (focused): 0 blockers / 0 should-fix. COMMENT on PR #638. Lock suite 226 passed / 6 skipped. Next `/ship SWD-441`.
- 2026-08-29 — `/ship` SWD-434 via PR #636 (`161ad7f`): DISTURBANCES outdoor/solar history restored to solid lines; forecasts stay dashed; Indoor Measured stays points; review-fix CLEAN (focused); changelog `heating_assistant/CHANGELOG.md` `# 2026.08.32`. Next Done.
- 2026-08-29 — `/review-fix` SWD-434 CLEAN (focused): 0 blockers / 0 should-fix / 0 notes. COMMENT (cannot APPROVE own PR). Local fast suite 994 passed, 88 skipped, 18 deselected. GitHub pytest-fast + panel-harness green; slow shards in flight at review. Next `/ship SWD-434`.
- 2026-08-29 — `/iterate` SWD-434 In Review: DISTURBANCES outdoor/solar history restored to solid lines (grey/yellow); PR https://github.com/marcuskrogh/HeatingAssistant/pull/636; CalVer 2026.08.32. Fast suite 994 passed, 88 skipped, 18 deselected. Next `/review-fix SWD-434`.
- 2026-08-29 — `/iterate` SWD-434 from SWD-321: restore DISTURBANCES outdoor/solar history to solid lines (keep colours); Relates SWD-321; Sub-tasks SWD-435–436. Next `/review-fix SWD-434`.
- 2026-08-28 — `/ship` nmpc-input-bias via PR #635 (`ff1449e`): `u_ref` steps on accept; NLP warm-start recedes one slow interval; P-only apply without EKF; review-fix CLEAN (focused); changelog `heating_assistant/CHANGELOG.md` `# 2026.08.31`. Next Done.
- 2026-08-28 — `/review-fix` nmpc-input-bias CLEAN (focused): 0 blockers / 0 should-fix / 2 deferred notes (lock-timeout actuators vs `_u_prev`; un-awaited P publish coroutine). COMMENT (cannot APPROVE own PR). CI 6/6 green. Next `/ship`.
- 2026-08-28 — `/implement` nmpc-input-bias In Review: `u_ref` steps on accept; NLP warm-start recedes one slow interval; P-only apply without EKF. PR https://github.com/marcuskrogh/HeatingAssistant/pull/635; CalVer 2026.08.31. Jira MCP unavailable. Next `/review-fix`.
- 2026-08-28 — `/define`+`/implement` nmpc-input-bias: PLAN `docs/agents/PLAN-nmpc-input-bias.md` (bug / fix-fast). `u_ref` steps on accept; NLP warm-start recedes one slow interval; P-only apply without EKF. Jira MCP unavailable. Next `/review-fix`.
- 2026-08-22 — `/ship` SWD-432 via PR #634 (`9d815d1`): missing GHI steps use cloud/clear, not `ghi_now`; review-fix CLEAN (focused); changelog `heating_assistant/CHANGELOG.md` `# 2026.08.30`. Next Done.
- 2026-08-22 — `/review-fix` SWD-432 CLEAN (focused): 0 blockers / 0 should-fix / 2 deferred notes (live GHI holes; `c_air_fraction` ignored). COMMENT (cannot APPROVE own PR). Fast suite 987 passed, 88 skipped, 18 deselected. Next `/ship SWD-432`.
- 2026-08-22 — `/implement` SWD-432 In Review: GHI `None` uses cloud/clear, not `ghi_now`; PR https://github.com/marcuskrogh/HeatingAssistant/pull/634; CalVer 2026.08.30. Next `/review-fix SWD-432`.
- 2026-08-21 — `/ship` SWD-431 via PR #633 (`eb3fa55`): remaining-`U*` Forecast resim from the current EKF with OCP `step_hold` (not freeze-`T_ref`); matching Tuning preview overlays; review-fix CLEAN (focused); changelog `heating_assistant/CHANGELOG.md` `# 2026.08.29`. Next Done.
- 2026-08-21 — `/review-fix` SWD-431 CLEAN (focused): 0 blockers / 0 should-fix / 2 deferred notes (worker apply vs `_control_lock`; empty-preview NLP). `gh` review API 403, posted comment. Merging `main` (SWD-430). Next `/ship SWD-431`.
- 2026-08-21 — `/sandbox`+implement SWD-431: Forecast is remaining-`U*` resim from the current EKF with OCP `step_hold` (not freeze-`T_ref`). vs resim 0 K; vs frozen `T_ref[k:]` 1.30 K. Matching Tuning preview still overlays. Inspect `sandbox/preview-vs-room/inspect/04_*`. CalVer 2026.08.28. PR https://github.com/marcuskrogh/HeatingAssistant/pull/633. Next `/review-fix SWD-431`.
- 2026-08-21 — `/sandbox`+implement SWD-431: room-view Forecast is remaining OCP `T_ref` (implicit-Euler `n_int`), vs OCP 0.000 K. Matching Tuning preview still overlays. Inspect `sandbox/preview-vs-room/inspect/03_*`. CalVer 2026.08.28. PR https://github.com/marcuskrogh/HeatingAssistant/pull/633. Next `/review-fix SWD-431`. (Withdrawn: freeze-`T_ref` ignores updated disturbances.)
- 2026-08-21 — `/ship` SWD-430 via PR #632 (`fa64ee6`): loading animation on NEXT NMPC / NEXT CONTROL while that solver is busy; live KPIs stay applied values; review-fix CLEAN (focused); changelog `heating_assistant/CHANGELOG.md` `# 2026.08.28`. Next Done.
- 2026-08-21 — `/review-fix` SWD-430 CLEAN (focused): 0 blockers / 1 should-fix (dual-tree overlay asserts). Fix-forward on PR #632. Fast suite 973 passed, 88 skipped, 18 deselected. Next `/ship SWD-430`.
- 2026-08-21 — `/implement` SWD-430 In Review: countdown loading overlay on NEXT NMPC / NEXT CONTROL; live KPIs stay applied values; PR https://github.com/marcuskrogh/HeatingAssistant/pull/632; CalVer 2026.08.28. Fast suite 973 passed, 88 skipped, 18 deselected. Next `/review-fix SWD-430`.
- 2026-08-21 — `/sandbox` SWD-430 iteration 2: overlay on NEXT CONTROL / NEXT NMPC per flag; live KPIs stay actual values. Inspect `sandbox/kpi-loading/inspect/02_nmpc.png`. Next `/sandbox SWD-430`.
- 2026-08-21 — `/sandbox` SWD-430 iteration 1: shipped overlay is 8% white on `--bg-card` (invisible); candidate teal sweep + accent border + ` · computing`. Inspect `sandbox/kpi-loading/inspect/01_computing.png`. Next `/sandbox SWD-430`.
- 2026-08-21 — `/ship` SWD-426 via PR #631 (`507873f`): shared NMPC/P Start epoch; independent solves (no extra P after NLP); KPI loading; review-fix CLEAN (focused); changelog `heating_assistant/CHANGELOG.md` `# 2026.08.27`. Next Done.
- 2026-08-21 — `/review-fix` SWD-426 CLEAN (focused): 0 blockers / 4 should-fix (accept index from plan origin; lock P sync; room forecast stamp; System Status last P ts). Fix-forward on PR #631. Fast suite 970 passed, 88 skipped, 18 deselected. Next `/ship SWD-426`.
- 2026-08-21 — `/implement` SWD-426 In Review: shared NMPC/P Start epoch; independent solves (no extra P after NLP); KPI loading; PR https://github.com/marcuskrogh/HeatingAssistant/pull/631; CalVer 2026.08.27. Fast suite 969 passed, 88 skipped, 18 deselected. Next `/review-fix SWD-426`.
- 2026-08-21 — `/define` SWD-426: PLAN `docs/agents/PLAN-nmpc-p-independent-grid.md` (tweak / delta-fast). Shared Start epoch; independent NMPC and P; no extra P after NLP; KPI loading while computing. Sub-tasks SWD-427–429. Next `/implement SWD-426`.
- 2026-08-21 — `/ship` SWD-417 via PR #630 (`eb28be6`): remaining-`U*` resim on room-view Forecast (not freeze-`t_ref`); Planned Power keeps leftover 2 h outdoor ZOH; review-fix CLEAN (focused); changelog `heating_assistant/CHANGELOG.md` `# 2026.08.26`. Next Done.
- 2026-08-21 — `/review-fix` SWD-417 CLEAN (focused): 0 blockers remaining / 3 should-fix (disabled-source idle-U overlay; `_nmpc_k` vs apply identity; SWD-421 tests still expected frozen `T_ref`). Fix-forward on PR #630 (`e461dd2`). Merged `main` (SWD-418/421). CalVer 2026.08.26. Fast suite 962 passed, 88 skipped, 18 deselected. Next `/ship SWD-417`.
- 2026-08-21 — `/implement` SWD-417 In Review: remaining-`U*` resim on room-view Forecast (not freeze-`t_ref`); PR https://github.com/marcuskrogh/HeatingAssistant/pull/630; CalVer 2026.08.25. Fast suite 950 passed, 88 skipped, 18 deselected. Next `/review-fix SWD-417`.
- 2026-08-21 — `/sandbox` SWD-417 iteration 4: room-view live cache vs Tuning preview re-solve; max |T| 1.88 K after 8 ticks; different U*. Next `/sandbox SWD-417`.
- 2026-08-20 — `/sandbox` SWD-417 iteration 3: freeze production `U*`, re-roll T at n_int 1/10/40/100; n_int=10 vs 100 is 23 mK; 15 min wiggles remain on the high-fidelity path. Next `/sandbox SWD-417`.
- 2026-08-20 — `/sandbox` SWD-417 iteration 2: peaked price × s_rom 0.05/0.1/1/5; traces overlay; ROM does not move Forecast jitter. Next `/sandbox SWD-417`.
- 2026-08-20 — `/sandbox` SWD-417 from SWD-414: Forecast T jitter vs `n_int_steps`; Relates SWD-414; inspect `sandbox/forecast-jitter/inspect/01_*`. n_int=40 smoother; live 2.5 K swing not reproduced. Next `/sandbox SWD-417`.
- 2026-08-20 — `/ship` SWD-418 via PR #628 (`554e9fc`): two-hour planner countdown stays on the Start epoch; NLP finish does not restamp; plot/ID ticks stay off that grid. Review-fix CLEAN (focused); changelog `heating_assistant/CHANGELOG.md` `# 2026.08.25`. Next Done.
- 2026-08-20 — `/review-fix` SWD-418: 1 blocker / 1 should-fix (history ticker aligned to NMPC epoch; SWD-318 test stamped `_last_control_ts`). Fix-forward on PR #628 (`803e982`): plot/ID ticks stay `now + interval`; control stays on the Start grid. Local pytest-fast 951 passed, 88 skipped, 18 deselected. Next `/ship SWD-418`.
- 2026-08-20 — `/implement` SWD-418 In Review: Start epoch is `last_nmpc_ts` / `last_run_ts`; NMPC finish does not restamp; PR https://github.com/marcuskrogh/HeatingAssistant/pull/628; CalVer 2026.08.25. Fast suite 951 passed, 88 skipped, 18 deselected. Next `/review-fix SWD-418`.
- 2026-08-20 — `/define` SWD-418: PLAN `docs/agents/PLAN-nmpc-timer-drift.md` (bug / fix-fast). `last_nmpc_ts` is the Start epoch; NMPC finish must not restamp it. Sub-tasks SWD-419–420. Next `/implement SWD-418`.
- 2026-08-20 — `/ship` SWD-421 via PR #629 (`c0a2c13`): room view Forecast / Planned Power stay on the two-hour planner path after 15-minute ticks; review-fix CLEAN (focused); changelog `heating_assistant/CHANGELOG.md` `# 2026.08.25`. Next Done.
- 2026-08-20 — `/iterate` SWD-421 In Review: keep room-view Forecast / Planned Power on the installed 2-hour `U*` hold and `T_ref` after 15-minute ticks; PR https://github.com/marcuskrogh/HeatingAssistant/pull/629; CalVer 2026.08.25. Fast suite 948 passed, 88 skipped, 18 deselected. Next `/review-fix SWD-421`.
- 2026-08-20 — `/iterate` SWD-421 from SWD-414: room view still plots 15-minute power steps and a jittery Forecast after each fast `compute()`; keep Planned Power / Forecast on the installed 2-hour `U*` hold and `T_ref`. Relates SWD-414; Sub-tasks SWD-422–423. Next `/review-fix SWD-421`.
- 2026-08-20 — `/ship` SWD-414 via PR #627 (`434027a`): room view plots the two-hour planner path when it beats leaving the heater off; accept at ≥0.1% better than J(u=0); review-fix CLEAN (focused); changelog `heating_assistant/CHANGELOG.md` `# 2026.08.24`. Next Done.
- 2026-08-20 — `/review-fix` SWD-414: 0 blockers / 1 should-fix (accept threshold used strict `<` at the 0.1% bar). Fix-forward on PR #627.
- 2026-08-20 — `/iterate` SWD-414 In Review: accept NMPC when J is 0.1% better than J(u=0); room view refetches on `last_nmpc_ts`; PR https://github.com/marcuskrogh/HeatingAssistant/pull/627; CalVer 2026.08.24. Fast suite 945 passed, 88 skipped, 18 deselected. Next `/review-fix SWD-414`.
- 2026-08-20 — `/iterate` SWD-414 from SWD-411: room-view optimal trajectory still U=0 / 30°C free response; accept plans that beat J(u=0); Relates SWD-411; Sub-tasks SWD-415–416. Next `/implement SWD-414`.
- 2026-08-20 — `/ship` SWD-408 via PR #625 (`acbd43b`): proper Heating Assistant icon for App store, Ingress, and HA 2026.3+ `brand/`; review-fix CLEAN (focused); changelog `heating_assistant/CHANGELOG.md` `# 2026.08.23`. Next Done.
- 2026-08-20 — `/review-fix` SWD-408 CLEAN (focused): 1 blocker / 6 should-fix (CalVer behind main; brands README; font fallbacks; favicon size + cache-bust; Python `copytree brand/`; PLAN logo 500×200). Fix-forward on PR #625. Next `/ship SWD-408`.

- 2026-08-20 — `/implement` SWD-408 In Review: brand SVG/PNGs, Supervisor icon/logo, HA `brand/` folder, Ingress favicon; CalVer 2026.08.21. Fast suite 928 passed, 88 skipped. PR https://github.com/marcuskrogh/HeatingAssistant/pull/625. Next `/review-fix SWD-408`.
- 2026-08-20 — `/define` SWD-408: PLAN `docs/agents/PLAN-heating-assistant-icon.md` (tweak / delta-fast). Shared house + settling-curve mark; Supervisor icon/logo; HA 2026.3+ `brand/` folder; brands lift copy. Sub-tasks SWD-409–410. Next `/implement SWD-408`.
- 2026-08-20 — `/ship` SWD-411 via PR #626 (`ae030d9`): heat/cool on the 15 min loop when already out of band; post-accept publish works off ticker/start ephemeral loops; review-fix CLEAN (focused); changelog `heating_assistant/CHANGELOG.md` `# 2026.08.22`. Next Done.
- 2026-08-20 — `/review-fix` SWD-411: 1 blocker / 3 should-fix (ephemeral `_nmpc_loop` skipped post-accept publish; lock wait; tests; changelog). Fix-forward on PR #626.
- 2026-08-20 — `/iterate` SWD-411 In Review: fast P comfort fallback + publish actuators on NMPC apply; PR https://github.com/marcuskrogh/HeatingAssistant/pull/626; CalVer 2026.08.22. Next `/review-fix SWD-411`.
- 2026-08-20 — `/iterate` SWD-411 from SWD-405: live heat/cool idle at `u = 0` while comfort bounds are already violated; fast P fallback + publish actuators on NMPC apply; Relates SWD-405; Sub-tasks SWD-412–413. Next `/implement SWD-411`.
- 2026-08-20 — `/iterate` SWD-405 from SWD-400: planned cooling still 0 kW on the room plot; refresh forecast on apply + retry idle zero plans; Relates SWD-400; Sub-tasks SWD-406–407. Next `/review-fix SWD-405`.
- 2026-08-20 — `/define` SWD-395: PLAN `docs/agents/PLAN-nmpc-p-ff.md` (feature / feature-standard). Timing triple 2 h / 8 fast substeps / 36 h (`T_s` derived); `K_p` 0.1 /K; robust accept/reject; worker + 5 h watchdog. Sub-tasks SWD-396–399. Next `/implement SWD-395`.
- 2026-08-19 — `/sandbox` SWD-394 **accepted** (2 h, analytic Jacobian, worker thread). Supportive Task Done. Next `/define SWD-395`.
- 2026-08-19 — `/sandbox` SWD-394 iteration 3: analytic `dJ/dU` via production `dfdx`/`dfdu` (rel error 1.3e-5 vs FD). 2 h cold **22 s** / 80 iters (J=0.81, hit cap); warm **7.7 s** / 26 iters success. Inspect `sandbox/nmpc-p-ff/inspect/03_report.md`. Next `/sandbox SWD-394`.
- 2026-08-19 — `/sandbox` SWD-394 iteration 2: operator locked **2 h**. Cold SLSQP 94 s / 47 iters (success, cap 80). Warm polish hit maxiter. NMPC must use a worker thread (today’s `compute_actions` is inline on the App asyncio loop). Inspect `sandbox/nmpc-p-ff/inspect/02_report.md`. Next `/sandbox SWD-394`.
- 2026-08-19 — `/sandbox` SWD-394 iteration 1: approximate SLSQP solve times on synthetic two-room heat-pump house (live traces waived). QP ~0.7 s; 15 min NMPC ~112 s; 1 h ~77 s (maxiter); 2 h ~24 s. Inspect `sandbox/nmpc-p-ff/inspect/01_report.md`. Next `/sandbox SWD-394`.
- 2026-08-19 — `/sandbox` SWD-394 representativeness: measure bar is solve-time (p95/timeouts/warm-start) + closed-loop vs `HeatingLinearisedMPC`; live household traces named as a gap; inspect-loop not started. Artifact `docs/agents/SANDBOX-nmpc-p-ff.md`. Next `/sandbox SWD-394`.
- 2026-08-19 — `/model` SWD-393 Done: hierarchical mean OCP + P-FF; artifact `docs/agents/MODEL-nmpc-p-ff.md` on `cursor/swd-395-nmpc-p-tracker-46be` (no PR). Next `/sandbox SWD-394`.
- 2026-08-19 — `/explore` SWD-392: hierarchical nonlinear OCP + P tracking; route SWD-393 model → SWD-394 sandbox → SWD-395 define; last-plan hold; 5 h fail → u = 0 + persistent notification. Next `/model SWD-393`.
- 2026-08-19 — shipped SWD-389 via PR #621: PE duration guidance (one day covers categories; several days for a good model); review-fix CLEAN (focused); changelog `heating_assistant/CHANGELOG.md` `# 2026.08.10`. Next Done.
- 2026-08-19 — `/review-fix` SWD-389 CLEAN (focused): 0 blockers / 0 should-fix; APPROVE intent on PR #621 (`gh` review API 403, posted comment). Fast suite 885 passed, 88 skipped. Next `/ship SWD-389`.
- 2026-08-18 — shipped SWD-385 via PR #620: System Status clears stale BAD tag quality when HA sensors already measure; review-fix CLEAN (focused); changelog `heating_assistant/CHANGELOG.md` `# 2026.08.9`. Next Done.
- 2026-08-18 — `/review-fix` SWD-385 CLEAN (focused): 0 blockers / 3 should-fix (retain/null-ts; HA-running republish; shared catalog/inbound snapshot timestamp). Focused tests 10 passed. Fast suite 885 passed, 88 skipped. Next `/ship SWD-385`.
- 2026-08-18 — `/implement` SWD-385 In Review: catalog overlay + ignore stale retained BAD + HA-started republish; PR https://github.com/marcuskrogh/HeatingAssistant/pull/620; CalVer 2026.08.9. Fast suite 881 passed, 88 skipped. Next `/review-fix SWD-385`.
- 2026-08-18 — `/define` SWD-385: System Status BAD tag quality despite fine HA measurements; catalog overlay + ignore stale retained BAD + HA-started republish; PLAN `docs/agents/PLAN-tag-quality-stale-bad.md`; Sub-tasks SWD-386–388; bug/fix-fast. Next `/implement SWD-385`.
- 2026-08-16 — shipped SWD-356 via PR #619: Restart required as Settings repair (HACS path), tombstone leftover MQTT Update card; review-fix CLEAN (focused); changelog `heating_assistant/CHANGELOG.md` `# 2026.08.8`. Next Done.
- 2026-08-16 — `/review-fix` SWD-356 CLEAN (focused): 0 blockers / 2 should-fix (split fused repair tests + default delete path; document 2026.08.8 one-hop). Fast suite 875 passed, 88 skipped. Next `/ship SWD-356`.
- 2026-08-16 — `/implement` SWD-356 In Review: Restart required is a Settings **repair** (HACS path), not an MQTT Update card; tombstone leftover discovery; PR https://github.com/marcuskrogh/HeatingAssistant/pull/619; CalVer 2026.08.8. Fast suite 873 passed, 88 skipped. Next `/review-fix SWD-356`.
- 2026-08-16 — `/iterate` SWD-356 from SWD-352: Restart required as Settings repair (HACS path), not MQTT Update card; Relates SWD-352; Sub-tasks SWD-357–358. Next `/implement SWD-356`.
- 2026-08-16 — shipped SWD-352 via PR #618: App changelog on the update dialog + Restart required on Settings (no persistent notification); review-fix CLEAN (focused); changelog `heating_assistant/CHANGELOG.md` `# 2026.08.7`. Next Done.
- 2026-08-16 — `/review-fix` SWD-352 CLEAN (focused): 1 blocker / 6 should-fix addressed (stamp capture before dest replace; clear Restart required after Core restart). Deferred notes: native `update.py` stays unregistered; dual-tree CI. Fast suite 871 passed, 88 skipped. Next `/ship SWD-352`.
- 2026-08-16 — `/implement` SWD-352 In Review: App CHANGELOG.md + MQTT Restart required on Settings; no persistent notification / auto Core restart; PR https://github.com/marcuskrogh/HeatingAssistant/pull/618; CalVer 2026.08.7. Next `/review-fix SWD-352`.
- 2026-08-16 — `/define` SWD-352: App changelog on Supervisor update dialog + MQTT Restart required on Settings (no persistent notification, no auto Core restart); download % out (local Docker build); PLAN `docs/agents/PLAN-app-update-path.md`; Sub-tasks SWD-353–355; tweak/delta-fast. Next `/implement SWD-352`.
- 2026-08-16 — shipped SWD-349 via PR #617: PE \(C\) factor-5 upper box around selected room size + adaptive MAP toward that prior; review-fix CLEAN (focused; `gh` review API 403, posted comment); changelog skipped (none). Next Done.
- 2026-08-16 — `/review-fix` SWD-349 CLEAN (focused): 0 blockers / 0 should-fix / 5 non-actionable notes. Next `/ship SWD-349`.
- 2026-08-16 — `/implement` SWD-349 In Review: PE \(C\) factor-5 upper box around selected room size + MAP toward that prior; PR https://github.com/marcuskrogh/HeatingAssistant/pull/617; CalVer 2026.08.6. Next `/review-fix SWD-349`.
- 2026-08-16 — `/define` SWD-349: PE \(C\) relative box ×5 around selected room size + MAP toward that prior; PLAN `docs/agents/PLAN-pe-mass-prior.md`; Sub-tasks SWD-350–351; tweak/delta-fast; Relates SWD-335, SWD-344. Next `/implement SWD-349`.
- 2026-08-16 — shipped SWD-344 via PR #616: PE aux charts from ID history, optimal Tw0 on Simulate, shorter category guides; review-fix CLEAN (focused); changelog skipped (none). Next Done.
- 2026-08-15 — `/implement` SWD-344 In Review: PE aux charts from ID history, optimal Tw0 on Simulate, shorter category guides; PR https://github.com/marcuskrogh/HeatingAssistant/pull/616; CalVer 2026.08.5. Next `/review-fix SWD-344`.
- 2026-08-15 — `/define` SWD-344: PE aux charts from ID history, optimal Tw0 on Simulate, shorter category guides; PLAN `docs/agents/PLAN-pe-sim-aux-tw0.md`; Sub-tasks SWD-345–348; bug/fix-fast; Relates SWD-343. Next `/implement SWD-344`.
- 2026-08-15 — shipped SWD-343 via PR #615: clickable PE category guides, live save-window coverage preview, four-up dataset chips; review-fix CLEAN (focused); changelog skipped (none).
- 2026-08-15 — SWD-343 copy: Heater guide states the dataset must include this room's heater command off and on.
- 2026-08-15 — SWD-343 copy: Heater guide states heater power scale (off vs on duty) vs rated power.
- 2026-08-15 — `/iterate` SWD-343 In Review: clickable PE category guides + live save preview; PR https://github.com/marcuskrogh/HeatingAssistant/pull/615; CalVer 2026.08.4. Next `/review-fix SWD-343`.
- 2026-08-15 — `/iterate` SWD-343 from SWD-335: clickable PE category guides + live save-window coverage preview; comfort-first recipes; Relates SWD-335. Next `/review-fix SWD-343`.
- 2026-08-15 — shipped SWD-329 via PR #612 into `main`: offline household PE robustness harness + report; review-fix CLEAN; changelog skipped (none). Stack also lands SWD-332 and SWD-335. Story SWD-323 Done — map complete.
- 2026-08-15 — shipped SWD-332 via PR #613: hold-out open-loop val RMSE/MAE/R² on the household PE harness; review-fix CLEAN (PLAN seam init); changelog skipped (test/report only). Story SWD-323 stays open. Next `/review-fix SWD-329`.
- 2026-08-15 — shipped SWD-335 via PR #614: identified contact-gated UA_open + grey/teal PE category tiles; review-fix CLEAN; changelog skipped (none). Story SWD-323 stays open. Next `/review-fix SWD-332`.
- 2026-08-14 — `/review-fix` SWD-335 CLEAN (focused): 0 blockers / 3 should-fix addressed (Apply persists UA_open, pe_coverage 400, on-demand val bar). Next `/ship SWD-335`.
- 2026-08-14 — `/implement` SWD-335 UX: recommended-data category tiles (grey Not set to teal Supplied); not native checkboxes. Cache-bust 123. Next `/review-fix SWD-335`.
- 2026-08-14 — `/implement` SWD-335 UX: compact category checkboxes driven by Use on stored datasets; dataset summary chips; Run recommended estimation when all required boxes are checked. Next `/review-fix SWD-335`.
- 2026-08-14 — `/implement` SWD-335: identified contact-gated UA_open in production open-loop PE; PE recommended-data checklist + `/api/pe_coverage`; CalVer 2026.08.3; PR #614. Next `/review-fix SWD-335`.
- 2026-08-14 — `/define` SWD-335: product winner = identified contact-gated UA + 24 h q_int (not day-gated occupancy). PE page read-only data-coverage checklist. PLAN `docs/agents/PLAN-pe-robust-open-loop.md`; Sub-tasks SWD-336–339; feature-standard. Next `/implement SWD-335`.
- 2026-08-14 — SWD-323: 1R1C vs 2R2C estimator on the household 2R2C plant; 1R1C degenerate mean val RMSE 4.17 °C vs 2R2C 1.53 °C (clean rooms 3.46 vs 0.45). Keep 2R2C. Next `/define SWD-335`.
- 2026-08-14 — `/model` SWD-334: identify contact-gated \(UA_{\mathrm{open}}\) + day-gated \(q_{\mathrm{day}}\) (MAP prior toward 0, no \(C,R\) lock, keep OE). Probe: id-UA mean val 0.64 °C vs assumed-UA 0.83 °C; unregularized day-\(q\) grid overfits weak occ. Artifact `docs/agents/MODEL-pe-contact-ua-occupancy.md` on `cursor/swd-335-robust-ol-pe-747e`. SWD-334 Done. Next `/define SWD-335`.
- 2026-08-14 — `/explore` SWD-323 rechart: robust/reliable open-loop PE; identify contact-gated UA + occupancy disturbance (no C,R lock); keep OE; SWD-334 then SWD-335 (blocked by 334). Val bar: beat `window_ua`+OL 0.83 °C, no closed-window regression. Next `/model SWD-334`.
- 2026-08-14 — `/implement` SWD-332: train/val open-loop RMSE/MAE/R² on SWD-329 harness; 11 helper tests + on-demand 108-fit grid (~62 s); report updated; PR #613. Next `/review-fix SWD-332`.
- 2026-08-14 — `/define` SWD-332: hold-out open-loop val RMSE/MAE/R² on SWD-329 harness (MPC-relevant); θ error secondary; PLAN `docs/agents/PLAN-pe-validation-accuracy.md`; Sub-task SWD-333; delta-fast. Next `/implement SWD-332`.
- 2026-08-13 — `/implement` SWD-329: on-demand household PE factorial + helper tests; report `docs/agents/REPORT-pe-robustness-household.md`; PR #612; In Review. Next `/review-fix SWD-329`.
- 2026-08-13 — `/define` SWD-329: offline PE robustness factorial (occupancy × openings; six procedures × open-loop/Kalman); occupancy + extra UA harness-only; PLAN `docs/agents/PLAN-pe-robustness-household.md`; Sub-task SWD-330; feature-standard. Next `/implement SWD-329`.
- 2026-08-13 — `/research` SWD-328: household-like 2R2C extras (occupancy ≠ window); finding docs on `cursor/swd-329-pe-robustness-747e`; SWD-328 Done. Next `/define SWD-329`.
- 2026-08-13 — `/explore` SWD-323 rechart: do not pick a product PE procedure; synthesise household-like single-room data (window/door, occupancy); research SWD-328 then analysis SWD-329. Next `/research SWD-328`.
- 2026-08-13 — shipped SWD-326 via PR #611: offline combined vs separated/staged PE bake-off; review-fix CLEAN; changelog skipped (none). Story SWD-323 stays open.
- 2026-08-13 — `/define`+implement SWD-326: offline combined vs separated/staged PE bake-off; report `docs/agents/REPORT-pe-dataset-separation.md`; Sub-task SWD-327. Next `/review-fix SWD-326`.
- 2026-08-13 — `/model` SWD-325: `docs/agents/MODEL-pe-hidden-tw.md` on `cursor/swd-326-pe-effectiveness-747e`; \(T_w(t_0)\) PE decision, 24 h box \(\pm 25\%\) width; SWD-325 Done. Next `/define SWD-326`.
- 2026-08-13 — `/explore` SWD-323 rechart: SWD-325 model (hidden \(T_w\) / staged windows) blocks SWD-326 define (PE effectiveness + guidance, one delivery unit). Next `/model SWD-325`.
- 2026-08-13 — `/research` SWD-324: PE effectiveness brief `docs/agents/RESEARCH-pe-effectiveness.md`; joint \(T_w\) unused leading-window; literature on hidden state, regimes, excitation, guidance. Next `/explore SWD-323`.
- 2026-08-13 — `/explore` SWD-323: PE effectiveness + user guidance; route SWD-324 research (current state, why poor, what to apply); 2R2C + cheap indoor sensors only. Next `/research SWD-324`.
- 2026-08-13 — shipped SWD-322 via PR #610 (`ee41ee6`): PE excludes override-active room samples; review-fix CLEAN; changelog skipped (none).
- 2026-08-13 — `/review-fix` SWD-322 CLEAN (focused): 0 blockers / 0 should-fix; APPROVE intent on PR #610 (`gh` review API 403); Next ship closeout.
- 2026-08-13 — `/implement` SWD-322: revived PE window-exclusion regressions + App ID flag coverage; CONFIGURATION note; 18 passed; PR #610; In Review; Next `/review-fix SWD-322`.
- 2026-08-13 — `/define` SWD-322: exclude override-active room samples from offline Parameter Estimation (per-room only; chart gaps only); PLAN `docs/agents/PLAN-pe-exclude-window-open.md`; tweak/delta-fast; Relates SWD-298; branch `cursor/swd-322-pe-exclude-window-open-f7b1`; Next `/implement SWD-322` (await PLAN approval).
- 2026-08-12 — shipped SWD-321 via PR #607: DISTURBANCES outdoor/solar history Measured-style points; formal review-fix CLEAN (COMMENT reviews); Task Done.
- 2026-08-12 — `/ship` SWD-321 closeout follow-up: CalVer bump **2026.08.1 → 2026.08.2** via https://github.com/marcuskrogh/HeatingAssistant/pull/609 (missing from #607 merge; mirror #606 file set); no CHANGELOG.md in repo.
- 2026-08-12 — `/review-fix` SWD-321 CLEAN (focused): 0 blockers / 0 should-fix / 0 notes; APPROVE on PR #607; Next `/ship SWD-321`.
- 2026-08-12 — `/implement` SWD-321: DISTURBANCES outdoor/solar history → Measured-style points; tests `tests/test_swd321_disturbance_history_points.py` (2 passed); PR https://github.com/marcuskrogh/HeatingAssistant/pull/607; In Review; Next `/review-fix SWD-321`.
- 2026-08-12 — shipped SWD-317 via PR #605: ID history System Status card (warning=duration, error=3 append failures); review-fix CLEAN; Story SWD-316 Done (map complete). Rebuild HAOS App for System Status card.
- 2026-08-12 — `/define` SWD-317: ID history System Status card only (not overall health); warning=2× interval duration, error=3 consecutive append failures; PLAN `docs/agents/PLAN-id-history-status-card.md`; tweak/delta-fast; branch `cursor/swd-317-id-history-status-card-2dd4`; Next `/implement SWD-317` (await PLAN approval).
- 2026-08-11 — shipped SWD-318 via PR #603 (`58d71a7`): ID samples on ticker + `update_tag` + durable-first; review-fix CLEAN. Rebuild HAOS App to pick up writers. Next `/define SWD-317`.
- 2026-08-11 — `/implement` SWD-318: ID samples on ticker + `update_tag` + durable-first; tests `tests/test_swd318_id_sample_plot_cadence.py`; PR #603; In Review; Next `/review-fix SWD-318`.
- 2026-08-11 — `/define` SWD-318: align ID sample write with plot cadence (Option B + durable-first); PLAN `docs/agents/PLAN-id-sample-plot-cadence.md`; bug/fix-fast; branch `cursor/swd-318-id-sample-plot-cadence-2dd4`; Next `/implement SWD-318`.
- 2026-08-11 — shipped SWD-320 via PR #602: resolve_history(horizon) merges id_history JSONL (Option A); review-fix CLEAN; Next `/define SWD-318`.
- 2026-08-11 — `/define` SWD-320: resolve_history(horizon) merges id_history JSONL (Option A); PLAN `docs/agents/PLAN-resolve-history-horizon-jsonl.md`; bug/fix-fast; branch `cursor/swd-320-resolve-history-horizon-jsonl-2dd4`; Next `/implement SWD-320`.
- 2026-08-11 — `/research` SWD-319: load-path defect + write asymmetry code-proven; artifact `docs/agents/RESEARCH-estimation-history-hole.md`; Next `/define SWD-320`.
- 2026-08-11 — `/explore` SWD-316: estimation history hole while plots + control OK; route SWD-319/320/318/317.
- 2026-08-11 — shipped SWD-315 via PR #599 (`0397afa`): SciPy-only parameter estimation (remove IPOPT/cyipopt path); review-fix CLEAN.
- 2026-08-11 — SWD-315 review-fix CLEAN (focused): SciPy-only estimation; deferred MPC legacy IPOPT labels in slow perf harness; Next `/ship SWD-315`.
- 2026-08-11 — `/implement` SWD-315: SciPy-only estimation; PR https://github.com/marcuskrogh/HeatingAssistant/pull/599; Next `/review-fix SWD-315`.
- 2026-08-11 — `/define` SWD-315: remove IPOPT from parameter estimation (SciPy L-BFGS-B only); PLAN `docs/agents/PLAN-remove-ipopt-scipy.md`; branch `cursor/swd-315-remove-ipopt-scipy-a072`; delta-fast; Next `/implement SWD-315`.
- 2026-08-11 — shipped SWD-311 via PR #598 (`ebb8aae`): App-first README + docs cleanup; HACS removed; review-fix CLEAN.

- 2026-08-11 — SWD-311 review-fix CLEAN (focused): THEORY App paths, App README `../docs/` links, ISSUES archived artifacts; Next `/ship SWD-311`.
- 2026-08-11 — `/ship` SWD-311: App-first README + docs cleanup; remove HACS; purge leftover roadmaps; branch `cursor/swd-311-app-first-docs-75fa`.
- 2026-08-11 — shipped SWD-307 via PR #597 (`022c9e8`): calendar versioning `YYYY.MM.PATCH`; v2026.08.0; CI green. Rebuild App on HAOS to pick up the new version stamp.
- 2026-08-11 — SWD-307 review-fix CLEAN on PR #597; calendar versioning `YYYY.MM.PATCH` / `2026.08.0`; shipping closeout.
- 2026-08-11 — `/define`+`/ship` SWD-307: calendar versioning `YYYY.MM.PATCH`; PLAN `docs/agents/PLAN-calver-versioning.md`; Sub-tasks SWD-308/310/309; branch `cursor/swd-307-calver-versioning-d25e`; delta-fast; cutover to `2026.08.0`.
- 2026-08-10 — shipped SWD-300 via PR #595: System Status page + health indicator + Parameter Estimation rename; v2.0.32; CI green. Rebuild App on HAOS so System Status / health indicator / Overview split appear.
- 2026-08-10 — `/define`+`/ship` SWD-300: System Status page + health indicator + Parameter Estimation rename; PLAN `docs/agents/PLAN-system-status.md`; Sub-tasks SWD-304/302/303/301/305; branch `cursor/swd-300-system-status-c2e7`; feature-heavy; Next `/implement SWD-300`.
- 2026-08-10 — shipped marcuskrogh/skills Cloud install via PR #594: committed `.agents/skills/`, prefer-workflow pointers, install+start sync + home mirrors; review-fix CLEAN. Start a new Cloud Agent on main to pick up skills; if `<agent_skills>` still empty, enable skills as a Required marketplace plugin.
- 2026-08-10 — shipped SWD-299 via PR #593: publish identification fit KPIs (`*_model_fit_quality` / `*_parameter_confidence`); v2.0.31; review-fix CLEAN. Rebuild App on HAOS so Overview MODEL FIT and System Identification R²/RMSE/Estimated populate.
- 2026-08-10 — SWD-299 review-fix CLEAN on PR #593; identification fit KPIs; v2.0.31; shipping closeout.
- 2026-08-10 — `/ship` SWD-299 implement: publish `*_model_fit_quality` + `*_parameter_confidence` in App hass_states; port fit helpers; v2.0.31; PR #593; Next `/review-fix SWD-299`.
- 2026-08-10 — `/define` SWD-299: identification KPIs (model fit / R² / RMSE / Estimated) not populating Overview or System Identification index — App never publishes `*_model_fit_quality` / `*_parameter_confidence` after SWD-262; PLAN `docs/agents/PLAN-identification-kpis.md`; branch `cursor/swd-299-identification-kpis-3a87`; Next `/implement SWD-299`.
- 2026-08-10 — shipped SWD-298 via PR #592: App door/window heater override after debounce; v2.0.30; review-fix CLEAN. Rebuild App on HAOS so open sensors shut heaters after `window_open_debounce`.
- 2026-08-10 — `/ship` SWD-298 implement: App window override + timers + disabled_sources/Q inflation; v2.0.30; PR #592; Next `/review-fix SWD-298`.
- 2026-08-10 — `/define` SWD-298: door/window sensors do not turn off heaters after debounce — App missing window override deleted in SWD-262; PLAN `docs/agents/PLAN-window-heater-override.md`; branch `cursor/swd-298-window-heater-override-1125`; Next `/implement SWD-298`.
- 2026-08-10 — shipped SWD-297 via PR #590 (`6288e22`): publish applied solar_gain_measured; v2.0.29; review-fix CLEAN. Rebuild App on HAOS so DISTURBANCES Solar Gain left of NOW tracks daytime dynamics.
- 2026-08-10 — `/ship` SWD-297: implement measured solar_gain_measured from applied solar forecast; v2.0.29; PR #590; Next `/review-fix SWD-297`.
- 2026-08-10 — `/define` SWD-297: applied/measured solar gain stuck at 0 while forecast is correct — `hass_states` hardcodes `solar_gain_measured`; BUG `docs/agents/BUG.md`; branch `cursor/swd-297-measured-solar-gain-zero-f475`; Next `/implement SWD-297`.
- 2026-08-10 — shipped SWD-296 via PR #588 (`6ccce63`): restore sysid Apply params + panel route; v2.0.28; review-fix CLEAN. Rebuild App on HAOS so Apply Parameters stick and the panel keeps the current page across remounts.
- 2026-08-10 — SWD-296 review-fix CLEAN on PR #588; restore sysid Apply params + panel route; v2.0.28; CI green. Next: merge + rebuild HAOS.
- 2026-08-10 — SWD-296 In Review + PR #588: restore sysid Apply params + panel route; v2.0.28; Next `/review-fix SWD-296`.
- 2026-08-10 — `/bug`+implement SWD-296: sysid Apply Parameters not restored + panel overview remount; restore `estimated_params` on engine rebuild, publish thermal attrs on `temperature_filtered`, sessionStorage route restore; v2.0.28; branch `cursor/swd-296-sysid-params-overview-5009`.
- 2026-08-10 — shipped SWD-289 via PR #586 (`197c307`): restore system identification (panel imports + App sysid ownership); v2.0.27; review-fix CLEAN. Rebuild App on HAOS so EKF / open-loop / automatic identification work.
- 2026-08-10 — SWD-289 review-fix CLEAN on PR #586; panel imports + App sysid ownership; v2.0.27; shipping closeout.
- 2026-08-10 — `/ship` SWD-289: implement → review-fix → closeout for system identification restore.
- 2026-08-10 — `/define` SWD-289: restore system identification page (panel import gaps + end App sysid no-ops deferred from SWD-281); PLAN `docs/agents/PLAN-sysid-services.md`; Sub-tasks SWD-293/292/294/290/295/291; branch `cursor/swd-289-sysid-services-851a`; Next `/implement SWD-289`.
- 2026-08-10 — shipped SWD-288 via PR #584 (`a084c5a`): climate setpoint persistence; v2.0.26; review-fix CLEAN. Rebuild App on HAOS so TARGET / COMFORT BAND stick on Overview and room view.
- 2026-08-10 — SWD-288 review-fix CLEAN on PR #584; shipping closeout (v2.0.26).
- 2026-08-10 — SWD-288 In Review + PR #584: climate setpoint persistence; v2.0.26; Next `/review-fix SWD-288`.
- 2026-08-10 — `/bug`+implement SWD-288: climate card setpoints reset — App climate services were no-ops; wire set_temperature/turn_on/off + panel set_room_setpoint; v2.0.26; branch `cursor/swd-288-climate-setpoint-reset-d3ac`.
- 2026-08-09 — shipped SWD-286/SWD-287 via PR #582 (`bc6b090`): schedule comfort constraints + expand collapse; v2.0.25; rebuild App on HAOS so Night Mode ±3 shows on room plot and expanded schedules stay open.
- 2026-08-09 — SWD-286/SWD-287 In Review + PR #582: schedule comfort constraints + expand collapse; v2.0.25; Next `/review-fix`.
- 2026-08-09 — `/bug`+implement SWD-286/SWD-287: schedule comfort_offset on plot/controller + schedules expand collapse; v2.0.25; branch `cursor/swd-286-schedule-comfort-constraints-7e7d`.
- 2026-08-09 — shipped SWD-285 via PR #580 (`093e547`): Controller Tuning preview uses unapplied draft params; v2.0.24; review-fix CLEAN. Rebuild App on HAOS so Preview reflects draft weights before Apply.
- 2026-08-09 — SWD-285 review-fix CLEAN on PR #580; shipping closeout (v2.0.24).
- 2026-08-09 — `/bug`+implement SWD-285: Controller Tuning preview ignores unapplied params — restore App `preview_tuning_forecast`; v2.0.24; branch `cursor/swd-285-tuning-preview-unapplied-ebd3`.
- 2026-08-09 — shipped SWD-284 via PR #578 (`afcbea7`): publish electricity_price + day-ahead history backfill; v2.0.23; review-fix CLEAN. Rebuild App on HAOS so room Price shows left of NOW.
- 2026-08-09 — SWD-284 review-fix CLEAN on PR #578; shipping closeout (v2.0.23).
- 2026-08-09 — `/ship` SWD-284: room view Price plot missing historical data — App never publishes electricity_price; v2.0.23; branch `cursor/swd-284-price-history-a08d`.
- 2026-08-09 — SWD-284 In Review + PR #578: publish electricity_price + day-ahead history backfill; v2.0.23; Next `/review-fix SWD-284`.
- 2026-08-09 — `/bug` SWD-284: room view Price plot missing historical data — App never publishes `electricity_price` synthetic; synthesize from day-ahead attrs; v2.0.23; branch `cursor/swd-284-price-history-a08d`.
- 2026-08-09 — shipped SWD-283 via PR #576 (`f117f93`): Save Current Window mobile flex gap; v2.0.22; review-fix CLEAN. Rebuild App on HAOS so identification save fields stack tightly on phone.
- 2026-08-09 — SWD-283 review-fix CLEAN on PR #576; shipping closeout (v2.0.22).
- 2026-08-09 — `/ship` SWD-283: large whitespace between Save Current Window inputs on mobile — `flex: 1 1 220px` became height under column layout; v2.0.22; branch `cursor/fix-sysid-save-row-mobile-gap-6a4c`.
- 2026-08-09 — shipped SWD-282 via PR #574 (`38846fb`): Option A solar exposure aperture wired in App room build; v2.0.21; review-fix CLEAN. Rebuild App on HAOS so DISTURBANCES Solar Gain shows dynamics.
- 2026-08-09 — SWD-282 review-fix CLEAN on PR #574; shipping closeout (v2.0.21).
- 2026-08-09 — `/ship` SWD-282: solar gain flat zero despite High exposure — `_build_house_model` dropped aperture; v2.0.21; branch `cursor/swd-282-solar-exposure-aperture-3296`.
- 2026-08-09 — shipped SWD-281 via PR #572 (`11325cc`): persist plot/ID history under `/data`; v2.0.20; review-fix CLEAN. Rebuild App on HAOS so room plots survive updates.
- 2026-08-09 — SWD-281 review-fix CLEAN on PR #572; shipping closeout (v2.0.20).
- 2026-08-09 — SWD-281 In Review + PR #572: persist plot/ID history under `/data`; v2.0.20; Next `/review-fix SWD-281`.
- 2026-08-09 — `/iterate` SWD-281 from SWD-279 deferred scope: App update clears room-plot / ID history — persist under `/data`; v2.0.20; branch `cursor/swd-281-history-persistence-32e0`.
- 2026-08-09 — shipped SWD-280 via PR #570 (`7106752`): climate HP actuation + thermal measured power; v2.0.19; review-fix CLEAN. Rebuild App on HAOS so planned cooling reaches the climate entity.
- 2026-08-09 — SWD-280 review-fix CLEAN on PR #570; shipping closeout (v2.0.19).
- 2026-08-09 — SWD-280 In Review + PR #570: climate HP actuation + thermal measured power; v2.0.19; Next `/review-fix SWD-280`.
- 2026-08-09 — `/iterate` SWD-280: climate HP actuation missing after thin bridge — planned −3.5 kW cooling never reaches HA entity; measured −1 W was raw fraction; v2.0.19; branch `cursor/swd-280-climate-actuation-c648`.
- 2026-08-09 — shipped SWD-279 via PR #568 (`d894c79`): JSON-safe attrs, weather.get_forecasts, EKF bridge; v2.0.18; review-fix CLEAN. Rebuild App on HAOS for Price Forecast / Disturbances / Linearised from Filtered.
- 2026-08-09 — SWD-279 review-fix CLEAN on PR #568; shipping closeout (v2.0.18).
- 2026-08-09 — SWD-279 In Review + PR #568: JSON-safe attrs, weather.get_forecasts, EKF bridge; v2.0.18; Next `/review-fix SWD-279`.
- 2026-08-09 — `/iterate` SWD-279 from SWD-278: plot forecasts still flat — JSON-safe attrs, weather.get_forecasts, linearised from estimated output; v2.0.18; branch `cursor/swd-279-forecast-bridge-attrs-4b6c`.
- 2026-08-09 — shipped SWD-278 via PR #567: outdoor/solar/price into MPC + MQTT attrs; v2.0.17; review-fix CLEAN. Rebuild App on HAOS for Disturbances + day-ahead Price Forecast.
- 2026-08-09 — SWD-278 In Review + PR #567: outdoor/solar/price into MPC + MQTT attrs; v2.0.17; Next `/review-fix SWD-278`.
- 2026-08-09 — `/iterate` SWD-278 from SWD-277: incomplete outdoor/solar/price/linearised forecasts — MQTT attrs + stop zeroing solar; v2.0.17; branch `cursor/swd-278-forecast-disturbances-f56e`.
- 2026-08-09 — shipped SWD-277 via PR #566: history gated to update_interval + MPC forecasts; v2.0.16; review-fix CLEAN. Rebuild App on HAOS for ~15 min plot cadence and Forecast / Planned Power.
- 2026-08-09 — SWD-277 review-fix CLEAN: room_slug keys, price_tag, power capacity meta, forecast lock; Next `/ship SWD-277`.
- 2026-08-09 — SWD-277 In Review + PR #566: history gated to update_interval + MPC forecast payload; v2.0.16; Next `/review-fix SWD-277`.
- 2026-08-09 — `/iterate` SWD-277 from SWD-276: plot samples too dense + empty forecasts — gate history to update_interval + expose MPC trajectories; v2.0.16; branch `cursor/swd-277-plot-cadence-forecasts-f56e`.
- 2026-08-09 — shipped SWD-276 via PR #565: wall-clock history/control ticker; v2.0.15; review-fix CLEAN. Rebuild App on HAOS so quiet-period plots keep sampling.
- 2026-08-09 — SWD-276 In Review + PR #565: wall-clock history/control ticker; v2.0.15; Next `/review-fix SWD-276`.
- 2026-08-09 — `/iterate` SWD-276 from SWD-275: MQTT ok but KPIs/plots flat overnight — no wall-clock history/control ticker; v2.0.15; branch `cursor/swd-276-wall-clock-ticker-f56e`.
- 2026-08-08 — shipped SWD-275 via PR #564: with-contenv entrypoint for SUPERVISOR_TOKEN; v2.0.14; review-fix CLEAN. Rebuild App on HAOS to pick up token export.
- 2026-08-08 — SWD-275 In Review + PR #564: with-contenv entrypoint for SUPERVISOR_TOKEN; v2.0.14; Next `/review-fix SWD-275`.
- 2026-08-08 — `/iterate` SWD-275 from SWD-274: SUPERVISOR_TOKEN still missing after hassio_api — run.sh lacked with-contenv; v2.0.14; branch `cursor/swd-275-with-contenv-token-f56e`.
- 2026-08-08 — shipped SWD-274 via PR #563: hassio_api + homeassistant_api for SUPERVISOR_TOKEN; v2.0.13; review-fix CLEAN (`supervisor_token_present`). Rebuild App on HAOS to pick up token injection.
- 2026-08-08 — SWD-274 review-fix CLEAN on PR #563: hassio_api confirmed necessary (user still on v2.0.12); health exposes `supervisor_token_present`; packaging flags OK. Next `/ship SWD-274`.
- 2026-08-08 — SWD-274 In Review + PR #563: hassio_api + homeassistant_api for SUPERVISOR_TOKEN; v2.0.13; Next `/review-fix SWD-274`.
- 2026-08-08 — `/iterate` SWD-274 from SWD-273: MQTT rc=5 not authorised — SUPERVISOR_TOKEN missing without `hassio_api`; v2.0.13; branch `cursor/swd-274-hassio-api-token-f56e`.
- 2026-08-08 — shipped SWD-273 via PR #560 (`a536861`): retry Supervisor MQTT discovery + SSL endpoint; v2.0.12; review-fix CLEAN (ssl CI, retry stop-on-creds, no explicit-cred overwrite, HTTP diagnostics, result=error path).
- 2026-08-08 — SWD-273 review-fix CLEAN on PR #560: ssl CI expectation, retry stop-on-creds, no explicit-cred overwrite, HTTP diagnostics, result=error path; shipping.
- 2026-08-08 — SWD-273 In Review + PR #560: retry Supervisor MQTT discovery + SSL endpoint; v2.0.12; Next `/review-fix SWD-273`.
- 2026-08-08 — `/iterate` SWD-273 from SWD-270: MQTT still disconnected after mqtt:need — retry discovery + apply host/port/ssl + TLS + diagnostics; v2.0.12; branch `cursor/swd-273-mqtt-discovery-retry-f56e`.

- 2026-08-08 — shipped SWD-271 via PR #559 (`1306eab`): searchable HA entity catalog + Environment UX; v2.0.11; review-fix CLEAN (catalog flag + weather outdoor °C fallback).
- 2026-08-08 — `/iterate` SWD-271 from SWD-270: streamline config UX — MQTT HA entity catalog for searchable pickers; Environment recommends price+weather, collapses outdoor temp, removes solar irradiance; v2.0.11; branch `cursor/swd-271-config-ux-entity-picker-7676`.
- 2026-08-08 — shipped SWD-270 via PR #558 (`b8201de`): mqtt:need + Supervisor MQTT credential discovery; v2.0.10; review-fix CLEAN.
- 2026-08-08 — SWD-270 review-fix CLEAN: credential pair rule, durable secret fallback, honest `mqtt_source`, redact `mqtt_password` from HTTP JSON; Next Done / ship via PR #558.
- 2026-08-08 — SWD-270 In Review + PR #558: mqtt:need + Supervisor MQTT credential discovery; v2.0.10; Next `/review-fix SWD-270`.
- 2026-08-08 — `/iterate` SWD-270 from SWD-269: MQTT disconnected because Mosquitto rejects anonymous and App lacked `mqtt:need` + Supervisor credential discovery; v2.0.10; branch `cursor/swd-270-mqtt-supervisor-creds-65c0`.
- 2026-08-08 — shipped SWD-269 via PR #557: soft MQTT writes, retain tag/in, in-memory history, KPI sensors, MQTT status; v2.0.9; review-fix CLEAN (energy gap + bare 503 handlers fixed forward).
- 2026-08-08 — SWD-269 In Review + PR #557: soft MQTT writes, retain tag/in, in-memory history, KPI sensors, MQTT status; v2.0.9; Next `/review-fix SWD-269`.
- 2026-08-08 — `/iterate` SWD-269 from SWD-268: empty KPIs/plots + Controller Tuning 502 when MQTT publish hard-fails; soft MQTT writes, retain tag/in, in-memory history, KPI sensors, MQTT status in panel; v2.0.9; branch `cursor/swd-269-empty-kpi-tuning-502-65c0`.
- 2026-08-08 — shipped SWD-268 via PR #554: non-blocking MQTT so Ingress binds without Mosquitto; v2.0.8.
- 2026-08-08 — SWD-268 review-fix CLEAN (focused); should-fix message-dispatch deadlock fixed forward.
- 2026-08-08 — SWD-268 In Review + PR #554: non-blocking MQTT so Ingress binds without Mosquitto; v2.0.8; Next `/review-fix SWD-268`.
- 2026-08-08 — `/iterate` SWD-268: Ingress 502 after v2.0.7 MQTT ship (PR #553); Paho connect raised before HTTP bind; v2.0.8; branch `cursor/swd-268-mqtt-ingress-502-72da`.
- 2026-08-08 — shipped KPI MQTT live sync via PR #553 (v2.0.7): App connects to Mosquitto + panel live state sync; KPIs/room temps populate. (Mirror previously labeled this SWD-268 before the Ingress-502 iterate claimed that key in Jira.)
- 2026-08-08 — shipped SWD-267 via PR #551: typed HA entity IDs + auto MQTT bindings; v2.0.6.
- 2026-08-08 — SWD-267 PR #551: free-text HA entity IDs + auto MQTT bindings; v2.0.6; In Review.
- 2026-08-08 — `/iterate` SWD-267: Ingress entity picker only shows App sensors; free-text entity IDs + auto MQTT bindings; v2.0.6; branch `cursor/swd-267-ha-entity-wiring-5d31`.
- 2026-08-08 — shipped SWD-266 via PR #550: Ingress BASE_PATH from script URL fixes dynamic import LOAD ERROR; v2.0.5.
- 2026-08-08 — `/iterate` SWD-266 from SWD-265: bare `BASE_PATH` breaks dynamic `import()` under Ingress; v2.0.5; PR #550.
- 2026-08-08 — shipped SWD-265 via PR #549: Ingress base href + relative asset/API paths fix loading stall; v2.0.4.
- 2026-08-07 — `/iterate` SWD-262 from SWD-255: port 8100 (PLC clash), Ingress industrial panel App shim, thin-only custom_components; branch `cursor/swd-262-finish-haos-app-01f0`.
- 2026-08-07 — shipped SWD-255 via PR #545 (merge `973a2c5`): HAOS App + thin MQTT integration; Sub-tasks SWD-258/259/260/261/257/256 Done.
- 2026-08-07 — `/ship` SWD-255 implement: App packaging, MQTT bridge, engine compute, Ingress shell, hardening tests (39 passed). Moving to review-fix.
- 2026-08-07 — `/define` SWD-255: HAOS App + thin MQTT integration plan approved; Sub-tasks SWD-258/259/260/261/257/256; branch `cursor/swd-255-haos-app-mqtt-01f0`; Next `/implement SWD-255`.
- 2026-08-06 — shipped SWD-254 via PR #544 (merge `5fa0ac6`): product tree restored to `30814c4`; dual-mode nonlinear MPC removed from main.
- 2026-08-06 — SWD-254 implement: product tree matches `30814c4` (excl. SWD-254 docs); pytest 1750 passed / 6 skipped. PR #544.
- 2026-08-06 — SWD-254: restore tree to `30814c4` (pre PR #539 / SWD-240) to remove dual-mode nonlinear MPC after HA Core hang. Branch `cursor/swd-254-remove-nonlinear-mpc-2550`. Dual-mode artifacts (SWD-239/240/246/247/253 docs) removed with the revert.
