"""Physical constants and input limits shared by the data layer."""

from __future__ import annotations

# Profile shift coefficients outside this range are not supported by the
# textbook design method and are almost always input mistakes.
MIN_PROFILE_SHIFT = -1.0
MAX_PROFILE_SHIFT = 1.0

# A pressure angle of exactly 0 or 90 degrees produces a degenerate involute.
MIN_PRESSURE_ANGLE_DEG = 0.0
MAX_PRESSURE_ANGLE_DEG = 90.0

MIN_TEETH = 1
MAX_DAYS_PER_YEAR = 366
MAX_HOURS_PER_DAY = 24.0

# T = 9.55e6 * P / n converts power in kW and speed in r/min to torque in
# N*mm.  The factor is 60 * 1000 / (2 * pi) * 1000, rounded as in the textbook.
TORQUE_FACTOR_NMM_PER_KW_RPM = 9.55e6
