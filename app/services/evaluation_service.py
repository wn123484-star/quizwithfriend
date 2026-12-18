import re
from app.services.groq_service import call_groq_json, get_ai_config, get_cached_evaluation

EVALUATION_CRITERIA = [
    {
        "key": "overall_vs_core",
        "label": "Đồng điệu tổng thể & giá trị cốt lõi",
        "description": "Đọc vị mức độ ăn ý giữa thói quen thường ngày và quan điểm cốt lõi.",
    },
    {
        "key": "strongest_harmony",
        "label": "Điểm chạm mạnh nhất",
        "description": "Nhận xét nhóm chủ đề hai người hợp gu nhất mà không lặp lại số liệu biểu đồ.",
    },
    {
        "key": "complementary_diff",
        "label": "Khác biệt bổ trợ",
        "description": "Diễn giải góc nhìn đa chiều theo hướng tích cực, tôn trọng cá tính riêng.",
    },
    {
        "key": "drift_trajectory",
        "label": "Nhịp chuyển biến theo thời gian",
        "description": "Nhận xét xu hướng hội tụ, ổn định hay mở rộng trải nghiệm qua các lần hẹn.",
    },
    {
        "key": "conversation_prompt",
        "label": "Gợi ý mở lời đời thường",
        "description": "Đưa ra gợi ý trò chuyện tự nhiên, gần gũi để hai người kết nối sâu hơn.",
    },
    {
        "key": "privacy_guard",
        "label": "Tôn trọng quyền riêng tư",
        "description": "Chỉ đọc ngữ cảnh câu hỏi cụ thể khi cả hai đã bật mở khóa chi tiết hai chiều.",
    },
]

_FORBIDDEN_WORDS_RE = re.compile(r"\b(ai|groq|trí tuệ nhân tạo|mô hình ngôn ngữ)\b", re.IGNORECASE)
_CODE_ARTIFACT_RE = re.compile(r"(\{|\}|'category'|\"category\"|'match'|\"match\"|'percent'|\"percent\")")


def _is_corrupted_line(val):
    if isinstance(val, (dict, list)):
        return True
    s = str(val or "").strip()
    if len(s) < 12:
        return True
    if _CODE_ARTIFACT_RE.search(s):
        return True
    return False


def _sanitize_text(text):
    cleaned = _FORBIDDEN_WORDS_RE.sub("", str(text or "")).strip()
    cleaned = re.sub(r"\s{2,}", " ", cleaned)
    return cleaned.strip(" -·:")


def _is_payload_clean(raw):
    if not isinstance(raw, dict):
        return False
    if _is_corrupted_line(raw.get("headline")) or _is_corrupted_line(raw.get("summary")):
        return False
    hl = raw.get("highlights")
    if not isinstance(hl, list) or len(hl) < 2:
        return False
    valid_hl = [x for x in hl if not _is_corrupted_line(x)]
    if len(valid_hl) < 2:
        return False
    return True


def _normalize_eval_payload(raw, fallback, title_default):
    if not _is_payload_clean(raw):
        return fallback
    headline = _sanitize_text(raw.get("headline") or fallback["headline"])
    summary = _sanitize_text(raw.get("summary") or fallback["summary"])
    highlights = [_sanitize_text(x) for x in raw.get("highlights", []) if not _is_corrupted_line(x)][:4]
    if len(highlights) < 2:
        highlights = fallback["highlights"]
    suggestion = _sanitize_text(raw.get("suggestion") or fallback["suggestion"])
    if _is_corrupted_line(suggestion):
        suggestion = fallback["suggestion"]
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
    ref_key = f"pair_v2:{low_uid}:{high_uid}:{consent_lvl}"

    my_name = comparison.get("my_name") or "Bạn"
    partner_name = comparison.get("partner_name") or "bạn bè"
    match_pct = int(comparison.get("match_percent") or 0)
    weighted_pct = int(comparison.get("weighted_percent") or match_pct)
    by_category = comparison.get("by_category") or []
    unlocked = bool(comparison.get("mutual_unlocked"))

    if match_pct >= 80:
        headline = "Cùng chung tần số rất tự nhiên và dễ đồng cảm"
        tone_note = (
            f"{my_name} và {partner_name} có cách cảm nhận tình huống đời thường rất gần nhau. "
            f"Hai bạn dễ bắt nhịp ngay từ những chi tiết nhỏ mà không cần giải thích quá nhiều."
        )
    elif match_pct >= 60:
        headline = "Ăn ý ở nhiều điểm chung, vẫn giữ nét cá tính riêng"
        tone_note = (
            f"{my_name} và {partner_name} có nền tảng đồng điệu khá vững để trò chuyện thoải mái, "
            f"đồng thời vẫn giữ những khoảng khác biệt thú vị giúp cuộc đối thoại luôn mới mẻ."
        )
    elif match_pct >= 40:
        headline = "Cân bằng giữa điểm chạm quen thuộc và góc nhìn mới"
        tone_note = (
            f"Hai bạn gặp nhau ở nhiều thói quen gần gũi nhưng cũng có những lựa chọn riêng rất rõ nét. "
            f"Đây là kiểu kết nối dễ tạo ra những buổi trò chuyện sâu và nhiều góc nhìn bất ngờ."
        )
    else:
        headline = "Hai thế giới đa chiều, càng trò chuyện càng thú vị"
        tone_note = (
            f"{my_name} và {partner_name} mang hai lăng kính khá khác biệt khi đối diện cùng một tình huống. "
            f"Chính sự đa dạng này giúp mỗi người mở rộng thêm cách nhìn mới khi lắng nghe nhau."
        )

    core_delta = weighted_pct - match_pct
    if core_delta >= 5:
        core_line = "Điểm sáng nổi bật là hai bạn đặc biệt hợp nhau ở các quan điểm nền tảng và giá trị cốt lõi."
    elif core_delta <= -5:
        core_line = "Hai bạn rất dễ hòa nhịp ở thói quen hằng ngày, còn ở những lựa chọn sâu hơn lại có cá tính riêng đáng lắng nghe."
    else:
        core_line = "Nhịp ăn ý giữa thói quen thường ngày và quan điểm sống cốt lõi của hai bạn khá cân bằng, ổn định."

    highlights = [core_line]

    if by_category:
        top_cat = by_category[0]
        if top_cat.get("percent", 0) >= 60:
            highlights.append(
                f"Điểm chạm mạnh nhất nằm ở chủ đề {top_cat['category']} — đây là vùng an toàn giúp hai bạn dễ chia sẻ và đồng cảm."
            )
        low_cat = by_category[-1]
        if len(by_category) > 1 and low_cat["category"] != top_cat["category"] and low_cat.get("percent", 100) < 60:
            highlights.append(
                f"Ở chủ đề {low_cat['category']}, mỗi người lại có một góc nhìn bổ trợ thú vị thay vì trùng lặp hoàn toàn."
            )
    highlights.append("Cách phản hồi cho thấy cả hai đều có gu lựa chọn rõ ràng, dễ mở ra nhiều câu chuyện đời thường gần gũi.")

    if by_category:
        focus_topic = by_category[-1]["category"] if len(by_category) > 1 else by_category[0]["category"]
        if unlocked:
            suggestion = f"Thử mở phần đối chiếu chi tiết bên dưới và hỏi nhau về một câu thuộc chủ đề {focus_topic} để nghe câu chuyện đằng sau lựa chọn đó."
        else:
            suggestion = f"Hai bạn có thể tán gẫu thêm xoay quanh chủ đề {focus_topic}, hoặc cùng gạt công tắc mở khóa để khám phá chi tiết từng câu."
    else:
        suggestion = "Hãy thử thêm một bộ câu hỏi mới hoặc đặt lịch hẹn làm lại sau một thời gian để xem góc nhìn có thay đổi không."

    fallback = {
        "title": "Đánh giá độ đồng điệu",
        "headline": headline,
        "summary": tone_note,
        "highlights": highlights[:4],
        "suggestion": suggestion,
        "criteria": [c["label"] for c in EVALUATION_CRITERIA[:3]],
        "source": "rule_based",
    }

    if my_uid and p_uid:
        try:
            cached = get_cached_evaluation(ref_key)
            if cached and _is_payload_clean(cached):
                return _normalize_eval_payload(cached, fallback, "Đánh giá độ đồng điệu")
        except Exception:
            pass

    return fallback


def _build_pair_prompt_text(comparison):
    my_name = comparison.get("my_name") or "Người 1"
    partner_name = comparison.get("partner_name") or "Người 2"
    match_pct = int(comparison.get("match_percent") or 0)
    weighted_pct = int(comparison.get("weighted_percent") or match_pct)
    by_category = comparison.get("by_category") or []
    unlocked = bool(comparison.get("mutual_unlocked"))

    if match_pct >= 80:
        level = "Rất đồng điệu"
    elif match_pct >= 60:
        level = "Khá ăn ý"
    elif match_pct >= 40:
        level = "Cân bằng thú vị"
    else:
        level = "Góc nhìn đa chiều"

    core_delta = weighted_pct - match_pct
    if core_delta >= 5:
        core_rel = "Hợp sâu hơn ở các giá trị cốt lõi so với thói quen bề nổi."
    elif core_delta <= -5:
        core_rel = "Hợp ở thói quen đời thường, còn quan điểm cốt lõi có cá tính riêng."
    else:
        core_rel = "Đồng đều giữa thói quen đời thường và quan điểm cốt lõi."

    strong_cats = [c["category"] for c in by_category if c.get("percent", 0) >= 65][:2]
    diff_cats = [c["category"] for c in reversed(by_category) if c.get("percent", 100) < 55][:2]

    lines = [
        f"Hai người tham gia: {my_name} và {partner_name}.",
        f"Mức độ ăn ý tổng quan: {level}.",
        f"Tương quan thói quen & cốt lõi: {core_rel}",
        f"Chủ đề hợp gu nhất: {', '.join(strong_cats) if strong_cats else 'Trải đều nhiều chủ đề'}.",
        f"Chủ đề có góc nhìn khác biệt nhất: {', '.join(diff_cats) if diff_cats else 'Không có chênh lệch lớn'}.",
    ]

    if unlocked:
        details = comparison.get("details") or []
        matches = [d for d in details if d.get("status") == "match"][:2]
        diffs = [d for d in details if d.get("status") == "diff"][:2]
        if matches:
            lines.append("Một số câu hai người chọn giống nhau:")
            for d in matches:
                lines.append(f"- ({d['category']}) {d['question_text']} -> Cùng chọn: {d['my_text']}")
        if diffs:
            lines.append("Một số câu hai người chọn khác nhau:")
            for d in diffs:
                lines.append(
                    f"- ({d['category']}) {d['question_text']} -> {my_name}: {d['my_text']} | {partner_name}: {d['partner_text']}"
                )

    return "\n".join(lines)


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
    ref_key = f"pair_v2:{low_uid}:{high_uid}:{consent_lvl}"

    system_prompt = (
        "Bạn là biên tập viên tiếng Việt tinh tế, ấm áp, viết nhận xét kết quả đối chiếu góc nhìn giữa hai người bạn. "
        "QUY TẮC BẮT BUỘC:\n"
        "1. KHÔNG lặp lại con số phần trăm (%) hay tỷ số câu vì biểu đồ ngay phía trên đã hiển thị.\n"
        "2. KHÔNG nhắc đến từ AI, Groq, mô hình hay hệ thống.\n"
        "3. Giữ nguyên chính xác tên có dấu của hai người và tên các chủ đề được cung cấp, KHÔNG tự bịa tên chủ đề mới.\n"
        "4. Trả về duy nhất JSON hợp lệ gồm 4 khóa: "
        "headline (1 câu ngắn dưới 14 từ), "
        "summary (2 câu văn xuôi tiếng Việt tự nhiên), "
        "highlights (mảng đúng 4 câu văn xuôi tiếng Việt hoàn chỉnh, tuyệt đối KHÔNG trả về object hay dictionary), "
        "suggestion (1 câu gợi ý trò chuyện đời thường cụ thể)."
    )
    user_prompt = _build_pair_prompt_text(comparison)
    raw = call_groq_json(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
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
    ref_key = f"drift_v2:{sched_uid}:{consent_lvl}"

    my_name = drift_report.get("my_name") or "Bạn"
    partner_name = drift_report.get("partner_name") or "bạn bè"
    prev_pct = drift_report.get("prev_match_percent")
    delta = int(drift_report.get("delta_match") or 0)
    retake_mode = drift_report.get("retake_mode") or "same_deck"
    ts = drift_report.get("transition_summary") or {}
    radar = drift_report.get("radar") or {}

    if prev_pct is None:
        headline = "Cột mốc đầu tiên trên hành trình đồng điệu"
        summary = f"{my_name} và {partner_name} đã hoàn tất cột mốc hẹn đầu tiên để làm nền đối chiếu cho những lần sau."
    elif delta >= 5:
        headline = "Hai bạn đang xích lại gần nhau hơn qua thời gian"
        summary = f"Góc nhìn giữa {my_name} và {partner_name} có xu hướng hội tụ rõ rệt hơn so với lần trước, cho thấy sự thấu hiểu ngày càng tự nhiên."
    elif delta <= -5:
        headline = "Góc nhìn mở rộng thêm nhiều sắc thái mới"
        summary = f"So với cột mốc trước, mỗi người đều có những trải nghiệm và ưu tiên mới đáng để ngồi lại chia sẻ cùng nhau."
    else:
        headline = "Giữ vững nhịp đồng điệu bền bỉ theo thời gian"
        summary = f"Dù thời gian trôi qua, cách {my_name} và {partner_name} nhìn nhận cuộc sống vẫn duy trì được sự ăn ý ổn định."

    highlights = []
    if retake_mode == "same_deck":
        if int(ts.get("anchored_match") or 0) > 0:
            highlights.append("Hai bạn vẫn giữ nguyên nhiều điểm đồng điệu bền vững như lần đầu.")
        if int(ts.get("convergence") or 0) + int(ts.get("co_evolution") or 0) > 0:
            highlights.append("Có những câu hỏi hai người đã dịch chuyển về chung một lựa chọn hoặc cùng đổi sang hướng mới.")
        if int(ts.get("divergence") or 0) > 0 or int(ts.get("swap_count") or 0) > 0:
            highlights.append("Một vài tình huống ghi nhận sự phân tách hoặc hoán đổi vị trí rất thú vị giữa hai lần trả lời.")

    top_rising = radar.get("top_rising")
    top_dropping = radar.get("top_dropping")
    if top_rising:
        highlights.append(f"Chủ đề {top_rising['category']} là nơi hai bạn tăng nhịp ăn ý rõ rệt nhất.")
    if top_dropping:
        highlights.append(f"Chủ đề {top_dropping['category']} có nhiều thay đổi góc nhìn mới mẻ nhất.")

    if not highlights:
        highlights.append("Hành trình qua các lần hẹn giúp hai bạn nhìn thấy rõ hơn sự trưởng thành trong cách suy nghĩ của nhau.")

    suggestion = (
        "Hãy dành vài phút hỏi nhau điều gì đã khiến một trong hai bạn đổi lựa chọn so với lần trước."
        if retake_mode == "same_deck"
        else "Đặt thêm một lịch hẹn mới sau 1–3 tháng để tiếp tục theo dõi biểu đồ hành trình của hai bạn."
    )

    fallback = {
        "title": "Đánh giá nhịp chuyển biến",
        "headline": headline,
        "summary": summary,
        "highlights": highlights[:4],
        "suggestion": suggestion,
        "criteria": [c["label"] for c in EVALUATION_CRITERIA[:4]],
        "source": "rule_based",
    }

    if sched_uid:
        try:
            cached = get_cached_evaluation(ref_key)
            if cached and _is_payload_clean(cached):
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
    ref_key = f"drift_v2:{sched_uid}:{consent_lvl}"

    radar = drift_report.get("radar") or {}
    lines = [
        f"Hai người tham gia: {drift_report.get('my_name')} và {drift_report.get('partner_name')}.",
        f"Xu hướng chuyển biến: {drift_report.get('trend_label')}.",
        f"Chủ đề tăng ăn ý mạnh nhất: {(radar.get('top_rising') or {}).get('category', 'Ổn định')}.",
        f"Chủ đề thay đổi nhiều nhất: {(radar.get('top_dropping') or {}).get('category', 'Không đáng kể')}.",
    ]

    system_prompt = (
        "Bạn là biên tập viên tiếng Việt ấm áp, viết nhận xét nhịp chuyển biến góc nhìn theo thời gian giữa hai người bạn. "
        "KHÔNG lặp lại con số phần trăm (%), KHÔNG nhắc đến AI hay Groq, giữ nguyên tên có dấu. "
        "Trả về duy nhất JSON gồm: headline, summary (2 câu), highlights (mảng 3 câu văn xuôi hoàn chỉnh), suggestion (1 câu)."
    )
    raw = call_groq_json(
        system_prompt=system_prompt,
        user_prompt="\n".join(lines),
        eval_type="drift",
        ref_key=ref_key,
        consent_level=consent_lvl,
        force_refresh=force_refresh,
    )
    return _normalize_eval_payload(raw, fallback, "Đánh giá nhịp chuyển biến")
