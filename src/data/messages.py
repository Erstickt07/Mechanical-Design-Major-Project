"""Bilingual message catalog for the calculation kernel.

Every user-visible rule of the kernel is identified by a stable ``code`` and
carries the parameters needed to render it.  The English and Chinese templates
live here, so the GUI can pick a language instead of pattern-matching English
sentences.  The default language remains English for the reports and exports.
"""

from __future__ import annotations

from collections.abc import Mapping

__all__ = ["MESSAGES", "SUPPORTED_LANGUAGES", "format_message"]

#: Languages in which every message is available.
SUPPORTED_LANGUAGES: tuple[str, ...] = ("en", "zh")

_MESSAGES: dict[str, dict[str, str]] = {
    # -- generic validation -------------------------------------------------
    "not_number": {
        "en": "must be a number; got {value!r}",
        "zh": "必须是数字，当前为 {value!r}",
    },
    "not_finite_number": {
        "en": "must be a finite number; got {value!r}",
        "zh": "必须是有限数字，当前为 {value!r}",
    },
    "not_finite": {
        "en": "must be finite; got {value!r}",
        "zh": "必须是有限数字，当前为 {value!r}",
    },
    "not_integer": {
        "en": "must be an integer; got {value!r}",
        "zh": "必须是整数，当前为 {value!r}",
    },
    "below_minimum": {
        "en": "must be at least {minimum}; got {number}",
        "zh": "不得小于 {minimum}，当前为 {number}",
    },
    "above_maximum": {
        "en": "must be at most {maximum}; got {number}",
        "zh": "不得超过 {maximum}，当前为 {number}",
    },
    "out_of_range": {
        "en": "must be in {left}{minimum}, {maximum}{right}; got {number}",
        "zh": "应在 {left}{minimum}, {maximum}{right} 范围内，当前为 {number}",
    },
    "not_positive": {
        "en": "must be greater than 0; got {number}",
        "zh": "必须大于 0，当前为 {number}",
    },
    "not_negative": {
        "en": "must not be negative",
        "zh": "不能为负数",
    },
    "below_zero": {
        "en": "must be greater than or equal to 0; got {number}",
        "zh": "必须不小于 0，当前为 {number}",
    },
    "not_text": {
        "en": "must be text; got {actual}",
        "zh": "必须是文本，当前为 {actual}",
    },
    "empty_text": {
        "en": "must not be empty",
        "zh": "不能为空",
    },
    "wrong_type": {
        "en": "must be a {expected}; got {actual}",
        "zh": "必须是 {expected}，当前为 {actual}",
    },
    "boolean_required": {
        "en": "must be a boolean; got {value!r}",
        "zh": "必须是布尔值，当前为 {value!r}",
    },
    # -- data model ---------------------------------------------------------
    "yield_above_tensile": {
        "en": "must not exceed tensile_strength_mpa",
        "zh": "不得超过抗拉强度 tensile_strength_mpa",
    },
    "theta_singular": {
        "en": "theta iteration is singular",
        "zh": "θ 迭代出现奇异",
    },
    "theta_not_converged": {
        "en": "theta iteration did not converge",
        "zh": "θ 迭代未收敛",
    },
    "invalid_root_geometry": {
        "en": "invalid root geometry for this tooth count",
        "zh": "该齿数下齿根几何无效",
    },
    "tip_too_small_for_base": {
        "en": "must exceed the base-circle diameter",
        "zh": "必须大于基圆直径",
    },
    "tip_load_arm_non_positive": {
        "en": "non-positive tip load arm",
        "zh": "齿顶载荷作用臂非正",
    },
    "qs_out_of_range": {
        "en": "qs is outside the valid range [1, 8)",
        "zh": "qs 超出有效范围 [1, 8)",
    },
    "unknown_load_condition": {
        "en": "unknown load condition {value!r}; expected one of {allowed}",
        "zh": "未知的载荷状态 {value!r}；可选：{allowed}",
    },
    "unknown_support_arrangement": {
        "en": "unknown support arrangement {value!r}; expected one of {allowed}",
        "zh": "未知的轴支承布置 {value!r}；可选：{allowed}",
    },
    "unsupported_combination": {
        "en": (
            "unsupported combination hardened={hardened}, support={support!r}, "
            "grade={grade}; soft grades are 6/7/8 and hardened grades are 5/6"
        ),
        "zh": (
            "齿面硬度与支承布置组合下没有可用的精度等级"
            "（软齿面可用 6、7、8 级，硬齿面可用 5、6 级）"
        ),
    },
    "kh_beta_too_small": {
        "en": "must be at least 1.0",
        "zh": "不得小于 1.0",
    },
    "expected_one_of": {
        "en": "expected one of {allowed}",
        "zh": "可选值：{allowed}",
    },
    "missing_hardness": {
        "en": "is required to select a material row",
        "zh": "必须给出硬度以选择材料行",
    },
    "no_fatigue_data_at_hardness": {
        "en": "no fatigue data for {name!r} at {hardness:g} HBS; expected {expected}",
        "zh": "没有材料“{name}”在 {hardness:g} HBS 下的疲劳极限数据；可选硬度：{expected}",
    },
    "no_fatigue_data": {
        "en": "no fatigue data for {name!r}; known materials: {known}",
        "zh": "没有材料“{name}”的疲劳极限数据；可选材料：{known}",
    },
    "hardness_required": {
        "en": "is required for this material",
        "zh": "该材料必须指定硬度",
    },
    "no_quality_line": {
        "en": "{material_key} has no {quality} line",
        "zh": "材料 {material_key} 没有 {quality} 质量等级的数据",
    },
    # -- geometry and forces ------------------------------------------------
    "involute_invalid": {
        "en": "the involute value must be a finite non-negative number; got {value!r}",
        "zh": "渐开线值必须是有限非负数，当前为 {value!r}",
    },
    "no_pressure_angle": {
        "en": "no pressure angle solves inv(a) = {value!r}",
        "zh": "没有压力角满足 inv(a) = {value!r}",
    },
    "inverse_involute_not_converged": {
        "en": "the inverse involute solver did not converge for inv(a) = {value!r}",
        "zh": "渐开线反求未收敛：inv(a) = {value!r}",
    },
    "shift_sum_too_negative": {
        "en": "the profile shift sum x1 + x2 is too negative for backlash-free meshing",
        "zh": "变位系数之和 x₁ + x₂ 过小，无法无侧隙啮合",
    },
    "tip_inside_base": {
        "en": "the tip circle must lie outside the base circle for this tooth count",
        "zh": "齿顶圆必须大于基圆：齿数太少或变位系数过大",
    },
    "pointed_tip": {
        "en": "the tooth tip would be pointed; reduce the profile shift or add teeth",
        "zh": "齿顶会变尖：请减小变位系数或增加齿数",
    },
    "circle_unknown": {
        "en": "must be 'working' or 'reference'; got {value!r}",
        "zh": "必须是 'working' 或 'reference'，当前为 {value!r}",
    },
    "radius_below_base": {
        "en": "must be at least the base radius {base}; got {radius}",
        "zh": "必须不小于基圆半径 {base}，当前为 {radius}",
    },
    "tooth_space_vanishes": {
        "en": "the tooth space vanishes at the root circle; reduce the profile shift",
        "zh": "齿根圆处齿槽消失，请减小变位系数",
    },
    "contact_ratio_below_one": {
        "en": "must be at least 1; got {contact_ratio}",
        "zh": "不得小于 1，当前为 {contact_ratio}",
    },
    "fatigue_limits_invalid": {
        "en": "must be two positive MPa values; got {override!r}",
        "zh": "必须是两个正的 MPa 值，当前为 {override!r}",
    },
    # -- drawing ------------------------------------------------------------
    "canvas_no_layout": {
        "en": "the canvas has no layout to rotate",
        "zh": "画布上还没有可旋转的布局",
    },
    "mesh_bounds_invalid": {
        "en": "must be (left, bottom, width, height) in axes fractions",
        "zh": "必须是 (left, bottom, width, height) 形式的坐标轴比例",
    },
    "mesh_zoom_bounds_positive": {
        "en": "width and height must be positive",
        "zh": "宽度和高度必须大于 0",
    },
    "must_be_positive": {
        "en": "must be positive",
        "zh": "必须大于 0",
    },
    "profiles_not_pair": {
        "en": "must be a (pinion, wheel) pair of GearProfile",
        "zh": "必须是 (pinion, wheel) 形式的 GearProfile 对",
    },
    "profiles_wrong_type": {
        "en": "must contain GearProfile objects",
        "zh": "必须包含 GearProfile 对象",
    },
    "profiles_mismatch": {
        "en": "the profiles belong to a different gear pair than the one being placed",
        "zh": "这些齿廓属于另一对齿轮，与当前布置不匹配",
    },
    "points_shape": {
        "en": "must be an (n, 2) array; got {shape}",
        "zh": "必须是 (n, 2) 数组，当前形状为 {shape}",
    },
    # -- form-only messages -------------------------------------------------
    "form_empty": {
        "en": "must not be empty",
        "zh": "不能为空",
    },
    "form_not_number": {
        "en": "must be a number; got {text!r}",
        "zh": "必须是数字，当前为“{text}”",
    },
    "form_not_integer": {
        "en": "must be an integer; got {text!r}",
        "zh": "必须是整数，当前为“{text}”",
    },
    "hardness_out_of_range": {
        "en": (
            "hardness {hardness:g} HBS is outside the recommended range "
            "{minimum:g}–{maximum:g} {unit} of material {material}"
        ),
        "zh": (
            "硬度 {hardness:g} HBS 超出材料 {material} 的推荐范围 "
            "{minimum:g}–{maximum:g} {unit}"
        ),
    },
    # -- strength report remedies ------------------------------------------
    "gear_pinion": {"en": "pinion", "zh": "小齿轮"},
    "gear_wheel": {"en": "wheel", "zh": "大齿轮"},
    "remedy_contact": {
        "en": (
            "Contact fatigue fails: use a material or heat treatment with a higher "
            "sigma_Hlim, increase the face width, or increase the diameter; at the "
            "current phi_d the reference diameter should grow from {diameter:.2f} mm "
            "to about {grown:.2f} mm."
        ),
        "zh": (
            "齿面接触疲劳强度不足：改用 σ_Hlim 更高的材料或热处理、加大齿宽或增大直径；"
            "按当前齿宽系数，分度圆直径应从 {diameter:.2f} mm 增大到约 {grown:.2f} mm。"
        ),
    },
    "remedy_bending": {
        "en": (
            "Bending fatigue of the {gear} fails (sigma_F = {stress:.1f} MPa > "
            "[sigma_F] = {allowable:.1f} MPa): increase the module or face width, "
            "use a positive profile shift, or a material with a higher sigma_Flim; "
            "with the current tooth numbers the module should grow by a factor of about "
            "{factor:.3f}."
        ),
        "zh": (
            "{gear}齿根弯曲疲劳强度不足（σ_F = {stress:.1f} MPa > [σ_F] = {allowable:.1f} MPa）："
            "增大模数或齿宽、采用正变位，或改用 σ_Flim 更高的材料；"
            "按当前齿数，模数应增大到约原来的 {factor:.3f} 倍。"
        ),
    },
}

#: Read-only view used by callers that just need to inspect the catalog.
MESSAGES: Mapping[str, Mapping[str, str]] = _MESSAGES


def format_message(
    code: str,
    params: Mapping[str, object] | None = None,
    *,
    language: str = "en",
) -> str:
    """Return the message *code* rendered in *language*.

    Parameters
    ----------
    code:
        Stable identifier of the rule, for example ``"not_positive"``.
    params:
        Values referenced by the message template.
    language:
        ``"en"`` (default) or ``"zh"``.  An unknown language raises
        :class:`ValueError`, so a missing translation fails loudly.
    """
    if language not in SUPPORTED_LANGUAGES:
        raise ValueError(
            f"unsupported language {language!r}; expected one of {SUPPORTED_LANGUAGES}"
        )
    try:
        templates = _MESSAGES[code]
    except KeyError:
        raise KeyError(f"unknown message code {code!r}") from None
    try:
        template = templates[language]
    except KeyError:
        raise KeyError(f"message {code!r} has no {language!r} translation") from None
    return template.format_map(dict(params or {}))
