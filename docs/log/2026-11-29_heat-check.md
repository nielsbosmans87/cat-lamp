# Heat check: PLA and PETG with LED and CFL bulbs

**Role(s):** mechanical engineering, product safety

- New `cad/thermal.py`: steady-state heat model on the exported round-6 mesh. It includes bulb radiation with view
  factors and a depth-map visibility test, chimney air flow (bowl windows to ridge vent), the hot layer and plume
  under the head roof, and per-triangle wall balance with real thickness. Results: `cad/out/thermal_report.md`.
- Checks: energy balance closes within 1 %, bulb off gives room temperature, hand calculation of the hottest
  triangle matches the script (61.6 degC).
- Limits: heat deflection PLA 55 degC, PETG 68 degC (safe end of datasheets). Shell OK 10 degC below, ring/bowl 20 degC below.
- Result: PETG with an LED is safe. PLA with an LED is fine for the shell but marginal at the ring.
  CFL 7 W: PETG marginal at the ring. CFL 11 W and up, and every incandescent bulb: not safe.
- Hottest shell point: head roof under the ridge vent. The vent (280 mm2) limits the air flow: 3x larger lowers it by 4-6 degC.
- Main uncertainty: socket temperature at the ring (assumed bulb base minus 15 degC). Test: 2 h run with a thermometer.
