import json
import re
from app.services.groq_service import call_groq_json, get_ai_config, get_cached_evaluation

EVALUATION_CRITERIA = [
    {
        "key": "overall_vs_core",
        "label": "Đồng điệu tổng thể & giá trị cốt lõi",
        "description": "Đối chiếu tỷ lệ trùng khớp chung với tỷ lệ đồng điệu ở nhóm câu hỏi cốt lõi.",
    },
    {
        "key": "strongest_harmony",
        "label": "Điểm chạm mạnh nhất",
        "description": "Xác định 1-2 nhóm chủ đề hai người có mức độ ăn ý cao nhất.",
    },
    {
        "key": "complementary_diff",
        "label": "Khác biệt bổ trợ",
        "description": "Ghi nhận chủ đề đa chiều nhất theo hướng tích cực, tôn trọng góc nhìn riêng.",
    },
    {
        "key": "drift_trajectory",
        "label": "Nhịp chuyển biến theo thời gian",
        "description": "Đánh giá xu hướng hội tụ, ổn định hay phân tách qua các lần hẹn.",
    },
    {
        "key": "conversation_prompt",
        "label": "Gợi ý kết nối đời thường",
        "description": "Đưa ra một gợi ý trò chuyện ngắn gọn, tự nhiên dựa trên kết quả.",
    },
    {
        "key": "privacy_guard",
        "label": "Tôn trọng quyền riêng tư",
        "description": "Chỉ phân tích trên tổng quan chủ đề khi chưa bật mở khóa chi tiết hai chiều.",
    },
]

_FORBIDDEN_WORDS_RE = re.compile(r"\b(ai|groq|trí tuệ nhân tạo|mô hình ngôn ngữ)\b", re.IGNORECASE)


def _sanitize_text(text):
    cleaned = _FORBIDDEN_WORDS_RE.sub("hệ thống", str(text or "")).strip()
    return re.sub(r"\s{2,}", " ", cleaned)


def _normalize_eval_payload(raw, fallback, title_default):
    if not isinstance(raw, dict):
        return fallback
    headline = _sanitize_text(raw.get("headline") or fallback["headline"])
    summary = _sanitize_text(raw.get("summary") or fallback["summary"])
    raw_hl = raw.get("highlights")
    if isinstance(raw_hl, list) and raw_hl:
        highlights = [_sanitize_text(x) for x in raw_hl[:4] if str(x or "").strip()]
    else:
        highlights = fallback["highlights"]
    suggestion = _sanitize_text(raw.get("suggestion") or fallback["suggestion"])
    return {
        "title": title_default,
        "headline": headline,
        "summary": summary,
        "highlights": highlights,
        "suggestion": suggestion,
        "criteria": fallback.get("criteria") or [],
        "source": "enhanced",
    }


def build_pair_evaluation(comparison):
    if not comparison:
        return None

    my_uid = comparison.get("my_attempt_uid") or ""
    p_uid = comparison.get("partner_attempt_uid") or ""
    low_uid, high_uid = sorted([str(my_uid), str(p_uid)])
    consent_lvl = "detailed" if comparison.get("mutual_unlocked") else "summary"
    ref_key = f"pair:{low_uid}:{high_uid}:{consent_lvl}"

    my_name = comparison.get("my_name") or "Bạn"
    partner_name = comparison.get("partner_name") or "bạn bè"
    match_pct = int(comparison.get("match_percent") or 0)
    weighted_pct = int(comparison.get("weighted_percent") or match_pct)
    match_count = int(comparison.get("match_count") or 0)
    overlap_count = int(comparison.get("overlap_count") or 0)
    by_category = comparison.get("by_category") or []
    unlocked = bool(comparison.get("mutual_unlocked"))

    if match_pct >= 80:
        headline = "Nhịp đồng điệu rất cao và tự nhiên"
        tone_note = (
            f"{my_name} và {partner_name} trùng khớp {match_count}/{overlap_count} câu ({match_pct}%), "
            f"cho thấy cách nhìn nhận tình huống đời thường khá gần nhau."
        )
    elif match_pct >= 60:
        headline = "Ăn ý ở nhiều điểm chung, đủ khoảng riêng thú vị"
        tone_note = (
            f"Với mức đồng điệu {match_pct}% ({match_count}/{overlap_count} câu), "
            f"hai bạn dễ bắt nhịp khi trò chuyện nhưng vẫn giữ được nét cá tính riêng."
        )
    elif match_pct >= 40:
        headline = "Cân bằng giữa điểm chạm và góc nhìn mới"
        tone_note = (
            f"Hai bạn gặp nhau ở {match_pct}% lựa chọn ({match_count}/{overlap_count} câu) — "
            f"đủ điểm chung để hiểu nhau và đủ khác biệt để cuộc trò chuyện thêm nhiều chiều."
        )
    else:
        headline = "Hai góc nhìn đa chiều và bổ trợ cho nhau"
        tone_note = (
            f"Mức trùng khớp đạt {match_pct}% ({match_count}/{overlap_count} câu). "
            f"Sự khác biệt này giúp mỗi người có thêm một lăng kính mới khi chia sẻ cùng nhau."
        )

    core_delta = weighted_pct - match_pct
    if core_delta >= 5:
        core_line = (
            f"Độ đồng điệu cốt lõi đạt {weighted_pct}% (cao hơn tổng thể {core_delta}%), "
            f"cho thấy hai bạn đặc biệt hợp nhau ở những quan điểm nền tảng."
        )
    elif core_delta <= -5:
        core_line = (
            f"Hai bạn dễ hợp nhau ở thói quen hằng ngày ({match_pct}%), "
            f"còn ở các câu hỏi giá trị cốt lõi ({weighted_pct}%) lại có những cách tiếp cận riêng đáng lắng nghe."
        )
    else:
        core_line = f"Sự ăn ý giữa thói quen thường ngày ({match_pct}%) và giá trị cốt lõi ({weighted_pct}%) giữ mức ổn định."

    highlights = [core_line]

    if by_category:
        top_cat = by_category[0]
        if top_cat.get("percent", 0) >= 60:
            highlights.append(
                f"Điểm chạm rõ nhất nằm ở chủ đề {top_cat['category']} ({top_cat['percent']}% · {top_cat['match']}/{top_cat['total']} câu)."
            )
        low_cat = by_category[-1]
        if len(by_category) > 1 and low_cat["category"] != top_cat["category"] and low_cat.get("percent", 100) < 60:
            highlights.append(
                f"Chủ đề {low_cat['category']} ({low_cat['percent']}%) là nơi hai bạn có nhiều góc nhìn bổ trợ nhất."
            )

    if by_category:
        focus_topic = by_category[-1]["category"] if len(by_category) > 1 else by_category[0]["category"]
        if unlocked:
            suggestion = f"Thử mở phần đối chiếu chi tiết bên dưới và hỏi nhau về một câu thuộc chủ đề {focus_topic} để nghe thêm câu chuyện đằng sau lựa chọn đó."
        else:
            suggestion = f"Hai bạn có thể trò chuyện thêm xoay quanh chủ đề {focus_topic}, hoặc cùng bật công tắc mở khóa để xem chi tiết từng câu."
    else:
        suggestion = "Gửi thêm một bộ câu hỏi mới hoặc hẹn làm lại sau một thời gian để xem góc nhìn có thay đổi không."

    fallback = {
        "title": "Đánh giá độ đồng điệu",
        "headline": headline,
        "summary": tone_note,
        "highlights": highlights,
        "suggestion": suggestion,
        "criteria": [c["label"] for c in EVALUATION_CRITERIA[:3]],
        "source": "rule_based",
    }

    if my_uid and p_uid:
        try:
            cached = get_cached_evaluation(ref_key)
            if cached:
                return _normalize_eval_payload(cached, fallback, "Đánh giá độ đồng điệu")
        except Exception:
            pass

    return fallback


def generate_enhanced_pair_evaluation(comparison, is_guest=False, force_refresh=False):
    fallback = build_pair_evaluation(comparison)
    if not comparison:
        return fallback

    cfg = get_ai_config()
    if not cfg.is_enabled:
        return fallback
    if is_guest and not cfg.allow_guests:
        return fallback
    if cfg.require_mutual_reveal and not comparison.get("mutual_unlocked"):
        return fallback

    low_uid, high_uid = sorted([str(comparison.get("my_attempt_uid") or ""), str(comparison.get("partner_attempt_uid") or "")])
    consent_lvl = "detailed" if comparison.get("mutual_unlocked") else "summary"
    ref_key = f"pair:{low_uid}:{high_uid}:{consent_lvl}"

    system_prompt = (
        "Bạn là biên tập viên viết nhận xét kết quả trắc nghiệm góc nhìn giữa bạn bè bằng tiếng Việt tự nhiên, ấm áp, tích cực. "
        "QUY TẮC BẮT BUỘC: Tuyệt đối KHÔNG nhắc đến từ AI, trí tuệ nhân tạo, mô hình hay Groq. "
        "Trả về duy nhất JSON hợp lệ gồm các trường: headline (chuỗi ngắn dưới 14 từ), summary (1-2 câu), "
        "highlights (mảng 3 gạch đầu dòng ngắn theo 3 tiêu chí: tổng thể vs cốt lõi, điểm chạm mạnh nhất, khác biệt bổ trợ), "
        "suggestion (1 câu gợi ý trò chuyện đời thường)."
    )
    compact_data = {
        "nguoi_1": comparison.get("my_name"),
        "nguoi_2": comparison.get("partner_name"),
        "dong_dieu_tong_the": comparison.get("match_percent"),
        "dong_dieu_cot_loi": comparison.get("weighted_percent"),
        "so_cau_trung": f"{comparison.get('match_count')}/{comparison.get('overlap_count')}",
        "theo_chu_de": (comparison.get("by_category") or [])[:6],
        "da_mo_khoa_chi_tiet": bool(comparison.get("mutual_unlocked")),
    }
    raw = call_groq_json(
        system_prompt=system_prompt,
        user_prompt=json.dumps(compact_data, ensure_ascii=False),
        eval_type="pair",
        ref_key=ref_key,
        consent_level=consent_lvl,
        force_refresh=force_refresh,
    )
    return _normalize_eval_payload(raw, fallback, "Đánh giá độ đồng điệu")


def build_drift_evaluation(drift_report):
    if not drift_report:
        return None

    sched_uid = drift_report.get("schedule_uid") or ""
    unlocked = bool((drift_report.get("comparison") or {}).get("mutual_unlocked"))
    consent_lvl = "detailed" if unlocked else "summary"
    ref_key = f"drift:{sched_uid}:{consent_lvl}"

    my_name = drift_report.get("my_name") or "Bạn"
    partner_name = drift_report.get("partner_name") or "bạn bè"
    new_pct = int(drift_report.get("new_match_percent") or 0)
    prev_pct = drift_report.get("prev_match_percent")
    delta = int(drift_report.get("delta_match") or 0)
    retake_mode = drift_report.get("retake_mode") or "same_deck"
    ts = drift_report.get("transition_summary") or {}
    radar = drift_report.get("radar") or {}
    cons_me = drift_report.get("self_consistency_me")
    cons_partner = drift_report.get("self_consistency_partner")

    if prev_pct is None:
        headline = "Cột mốc đầu tiên trên hành trình đồng điệu"
        summary = f"{my_name} và {partner_name} ghi nhận mức đồng điệu {new_pct}% ở lần hẹn này."
    elif delta >= 5:
        headline = f"Hai bạn xích lại gần nhau hơn (+{delta}%)"
        summary = f"Mức đồng điệu tăng từ {prev_pct}% lên {new_pct}%, cho thấy góc nhìn giữa {my_name} và {partner_name} ngày càng gặp nhau nhiều hơn."
    elif delta <= -5:
        headline = f"Góc nhìn mở rộng thêm nhiều sắc thái mới ({delta}%)"
        summary = f"Tỷ lệ trùng khớp dịch chuyển từ {prev_pct}% sang {new_pct}%. Mỗi người đang có những trải nghiệm và ưu tiên mới đáng để chia sẻ."
    else:
        sign = "+" if delta > 0 else ""
        headline = f"Giữ vững nhịp đồng điệu ổn định ({sign}{delta}%)"
        summary = f"Qua thời gian, mức ăn ý giữa hai bạn vẫn duy trì bền vững quanh mốc {new_pct}% (lần trước {prev_pct}%)."

    highlights = []
    if retake_mode == "same_deck":
        anchored = int(ts.get("anchored_match") or 0)
        converged = int(ts.get("convergence") or 0)
        co_evo = int(ts.get("co_evolution") or 0)
        diverged = int(ts.get("divergence") or 0)
        swaps = int(ts.get("swap_count") or 0)
        if anchored > 0:
            highlights.append(f"Có {anchored} câu giữ vững đồng điệu bền vững qua cả hai lần.")
        if converged + co_evo > 0:
            highlights.append(f"Ghi nhận {converged} câu hội tụ góc nhìn và {co_evo} câu cùng chuyển hóa theo hướng mới.")
        if diverged > 0 or swaps > 0:
            parts = []
            if diverged > 0:
                parts.append(f"{diverged} câu phân tách góc nhìn")
            if swaps > 0:
                parts.append(f"{swaps} câu hoán đổi vị trí thú vị")
            highlights.append("Điểm đáng chú ý: " + ", ".join(parts) + ".")
        if cons_me is not None and cons_partner is not None:
            highlights.append(
                f"Độ ổn định quan điểm cá nhân: {my_name} giữ {cons_me}% đáp án cũ, {partner_name} giữ {cons_partner}%."
            )

    top_rising = radar.get("top_rising")
    top_dropping = radar.get("top_dropping")
    if top_rising:
        highlights.append(f"Chủ đề tăng nhịp đồng điệu mạnh nhất: {top_rising['category']} (+{top_rising['delta']}%).")
    if top_dropping:
        highlights.append(f"Chủ đề có nhiều thay đổi góc nhìn nhất: {top_dropping['category']} ({top_dropping['delta']}%).")

    if retake_mode == "same_deck":
        suggestion = "Hãy dành vài phút hỏi nhau điều gì đã khiến một trong hai bạn đổi lựa chọn so với lần trước."
    else:
        suggestion = "Đặt thêm một lịch hẹn mới sau 1–3 tháng để tiếp tục theo dõi biểu đồ hành trình của hai bạn."

    fallback = {
        "title": "Đánh giá nhịp chuyển biến",
        "headline": headline,
        "summary": summary,
        "highlights": highlights,
        "suggestion": suggestion,
        "criteria": [c["label"] for c in EVALUATION_CRITERIA[:4]],
        "source": "rule_based",
    }

    if sched_uid:
        try:
            cached = get_cached_evaluation(ref_key)
            if cached:
                return _normalize_eval_payload(cached, fallback, "Đánh giá nhịp chuyển biến")
        except Exception:
            pass

    return fallback


def generate_enhanced_drift_evaluation(drift_report, force_refresh=False):
    fallback = build_drift_evaluation(drift_report)
    if not drift_report:
        return fallback

    cfg = get_ai_config()
    if not cfg.is_enabled:
        return fallback

    unlocked = bool((drift_report.get("comparison") or {}).get("mutual_unlocked"))
    if cfg.require_mutual_reveal and not unlocked:
        return fallback

    sched_uid = drift_report.get("schedule_uid") or ""
    consent_lvl = "detailed" if unlocked else "summary"
    ref_key = f"drift:{sched_uid}:{consent_lvl}"

    system_prompt = (
        "Bạn là biên tập viên viết nhận xét nhịp chuyển biến góc nhìn theo thời gian giữa hai người bạn bằng tiếng Việt ấm áp, sâu sắc. "
        "QUY TẮC BẮT BUỘC: Tuyệt đối KHÔNG nhắc đến từ AI, trí tuệ nhân tạo, mô hình hay Groq. "
        "Trả về duy nhất JSON hợp lệ gồm: headline, summary, highlights (mảng 3 ý ngắn), suggestion (1 câu gợi ý kết nối)."
    )
    compact_data = {
        "nguoi_1": drift_report.get("my_name"),
        "nguoi_2": drift_report.get("partner_name"),
        "che_do": drift_report.get("retake_mode"),
        "lan_truoc": drift_report.get("prev_match_percent"),
        "lan_nay": drift_report.get("new_match_percent"),
        "bien_thien": drift_report.get("delta_match"),
        "ma_tran": drift_report.get("transition_summary"),
        "chu_de_tang_manh": (drift_report.get("radar") or {}).get("top_rising"),
        "chu_de_phan_hoa": (drift_report.get("radar") or {}).get("top_dropping"),
    }
    raw = call_groq_json(
        system_prompt=system_prompt,
        user_prompt=json.dumps(compact_data, ensure_ascii=False),
        eval_type="drift",
        ref_key=ref_key,
        consent_level=consent_lvl,
        force_refresh=force_refresh,
    )
    return _normalize_eval_payload(raw, fallback, "Đánh giá nhịp chuyển biến")
