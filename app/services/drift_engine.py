from app.models.quiz import QuizAttempt
from app.models.schedule import RetakeSchedule
from app.services.evaluation_service import build_drift_evaluation
from app.services.quiz_engine import (
    LETTERS,
    _calculate_raw_metrics,
    build_pair_comparison_payload,
    get_or_create_comparison_record,
    get_room_questions,
)


def _find_attempt_pair_for_schedule(schedule):
    att_a = (
        QuizAttempt.query.filter_by(schedule_id=schedule.id, user_id=schedule.user_a_id, status="completed")
        .order_by(QuizAttempt.completed_at.desc())
        .first()
    )
    att_b = (
        QuizAttempt.query.filter_by(schedule_id=schedule.id, user_id=schedule.user_b_id, status="completed")
        .order_by(QuizAttempt.completed_at.desc())
        .first()
    )
    return att_a, att_b


def _resolve_previous_pair(schedule):
    prev_a = QuizAttempt.query.get(schedule.parent_attempt_a_id) if schedule.parent_attempt_a_id else None
    prev_b = QuizAttempt.query.get(schedule.parent_attempt_b_id) if schedule.parent_attempt_b_id else None

    if prev_a and prev_b and prev_a.status == "completed" and prev_b.status == "completed":
        return prev_a, prev_b

    prev_a = (
        QuizAttempt.query.filter(
            QuizAttempt.room_id == schedule.origin_room_id,
            QuizAttempt.user_id == schedule.user_a_id,
            QuizAttempt.status == "completed",
            (QuizAttempt.schedule_id.is_(None)) | (QuizAttempt.schedule_id != schedule.id),
        )
        .order_by(QuizAttempt.completed_at.desc())
        .first()
    )
    prev_b = (
        QuizAttempt.query.filter(
            QuizAttempt.room_id == schedule.origin_room_id,
            QuizAttempt.user_id == schedule.user_b_id,
            QuizAttempt.status == "completed",
            (QuizAttempt.schedule_id.is_(None)) | (QuizAttempt.schedule_id != schedule.id),
        )
        .order_by(QuizAttempt.completed_at.desc())
        .first()
    )
    if prev_a and prev_b:
        return prev_a, prev_b
    return None, None


def _compute_category_radar(prev_cats, new_cats):
    prev_map = {c["category"]: c["percent"] for c in (prev_cats or [])}
    new_map = {c["category"]: c["percent"] for c in (new_cats or [])}
    all_names = sorted(set(prev_map.keys()) | set(new_map.keys()))

    labels = []
    prev_scores = []
    new_scores = []
    shifts = []
    for name in all_names:
        p_val = prev_map.get(name)
        n_val = new_map.get(name)
        if p_val is not None and n_val is not None:
            labels.append(name)
            prev_scores.append(p_val)
            new_scores.append(n_val)
            shifts.append({"category": name, "prev": p_val, "current": n_val, "delta": n_val - p_val})

    if not labels and new_cats:
        for c in new_cats:
            labels.append(c["category"])
            prev_scores.append(prev_map.get(c["category"], 0))
            new_scores.append(c["percent"])

    shifts.sort(key=lambda x: -x["delta"])
    top_rising = shifts[0] if shifts and shifts[0]["delta"] > 0 else None
    top_dropping = shifts[-1] if shifts and shifts[-1]["delta"] < 0 else None

    return {
        "labels": labels,
        "prev_scores": prev_scores,
        "new_scores": new_scores,
        "shifts": shifts,
        "top_rising": top_rising,
        "top_dropping": top_dropping,
    }


def build_pair_timeline(user_a_id, user_b_id, origin_room_id=None):
    points = []
    seen_pairs = set()

    if origin_room_id:
        base_a = (
            QuizAttempt.query.filter_by(room_id=origin_room_id, user_id=user_a_id, status="completed", schedule_id=None)
            .order_by(QuizAttempt.completed_at.asc())
            .first()
        )
        base_b = (
            QuizAttempt.query.filter_by(room_id=origin_room_id, user_id=user_b_id, status="completed", schedule_id=None)
            .order_by(QuizAttempt.completed_at.asc())
            .first()
        )
        if base_a and base_b:
            _, metrics = get_or_create_comparison_record(base_a, base_b)
            pair_key = (min(base_a.id, base_b.id), max(base_a.id, base_b.id))
            seen_pairs.add(pair_key)
            ts = max(d for d in (base_a.completed_at, base_b.completed_at) if d is not None)
            points.append(
                {
                    "label": f"Lần 1 · {ts.strftime('%d/%m')}",
                    "date_full": ts.strftime("%d/%m/%Y"),
                    "round_number": 1,
                    "seed_code": base_a.room.seed_code,
                    "retake_mode": "origin",
                    "match_percent": int(round(metrics["match_percent"])),
                    "weighted_percent": int(round(metrics["weighted_percent"])),
                }
            )

    completed_schedules = (
        RetakeSchedule.query.filter(
            (
                (RetakeSchedule.user_a_id == user_a_id) & (RetakeSchedule.user_b_id == user_b_id)
            )
            | (
                (RetakeSchedule.user_a_id == user_b_id) & (RetakeSchedule.user_b_id == user_a_id)
            ),
            RetakeSchedule.status == "completed",
        )
        .order_by(RetakeSchedule.scheduled_for.asc(), RetakeSchedule.id.asc())
        .all()
    )

    for sc in completed_schedules:
        att_a, att_b = _find_attempt_pair_for_schedule(sc)
        if not att_a or not att_b:
            continue
        pair_key = (min(att_a.id, att_b.id), max(att_a.id, att_b.id))
        if pair_key in seen_pairs:
            continue
        seen_pairs.add(pair_key)
        _, metrics = get_or_create_comparison_record(att_a, att_b)
        ts = max(d for d in (att_a.completed_at, att_b.completed_at) if d is not None)
        points.append(
            {
                "label": f"Lần {sc.round_number} · {ts.strftime('%d/%m')}",
                "date_full": ts.strftime("%d/%m/%Y"),
                "round_number": sc.round_number,
                "seed_code": att_a.room.seed_code,
                "retake_mode": sc.retake_mode,
                "match_percent": int(round(metrics["match_percent"])),
                "weighted_percent": int(round(metrics["weighted_percent"])),
            }
        )

    return points


def compute_schedule_drift_report(schedule, viewer_user):
    new_att_a, new_att_b = _find_attempt_pair_for_schedule(schedule)
    if not new_att_a or not new_att_b:
        return None

    viewer_is_a = viewer_user.id == schedule.user_a_id
    my_new = new_att_a if viewer_is_a else new_att_b
    partner_new = new_att_b if viewer_is_a else new_att_a

    comparison = build_pair_comparison_payload(my_new, partner_new)
    if not comparison:
        return None

    prev_att_a, prev_att_b = _resolve_previous_pair(schedule)
    my_prev = None
    partner_prev = None
    prev_metrics = None

    if prev_att_a and prev_att_b:
        my_prev = prev_att_a if viewer_is_a else prev_att_b
        partner_prev = prev_att_b if viewer_is_a else prev_att_a
        prev_questions = get_room_questions(my_prev.room)
        prev_map_my = {a.question_id: a.option_index for a in my_prev.answers}
        prev_map_partner = {a.question_id: a.option_index for a in partner_prev.answers}
        prev_metrics = _calculate_raw_metrics(prev_questions, prev_map_my, prev_map_partner)

    new_match = comparison["match_percent"]
    new_weighted = comparison["weighted_percent"]
    prev_match = int(round(prev_metrics["match_percent"])) if prev_metrics else None
    prev_weighted = int(round(prev_metrics["weighted_percent"])) if prev_metrics else None

    delta_match = (new_match - prev_match) if prev_match is not None else 0
    delta_weighted = (new_weighted - prev_weighted) if prev_weighted is not None else 0

    if prev_match is None:
        trend_label = "Cột mốc đầu tiên"
        trend_tone = "mid"
    elif delta_match >= 5:
        trend_label = "Xích lại gần nhau hơn"
        trend_tone = "high"
    elif delta_match <= -5:
        trend_label = "Góc nhìn phân hóa thú vị"
        trend_tone = "diverse"
    else:
        trend_label = "Giữ vững nhịp đồng điệu"
        trend_tone = "good"

    radar = _compute_category_radar(
        prev_metrics["by_category"] if prev_metrics else [],
        comparison["by_category"],
    )

    transition_summary = {
        "anchored_match": 0,
        "co_evolution": 0,
        "convergence": 0,
        "divergence": 0,
        "persistent_diff": 0,
        "swap_count": 0,
        "me_moved_to_partner": 0,
        "partner_moved_to_me": 0,
    }
    self_consistency_me = None
    self_consistency_partner = None
    transition_items = []

    if schedule.retake_mode == "same_deck" and my_prev and partner_prev and my_prev.room_id == my_new.room_id:
        room_qs = get_room_questions(my_new.room)
        map_m1 = {a.question_id: a.option_index for a in my_prev.answers}
        map_p1 = {a.question_id: a.option_index for a in partner_prev.answers}
        map_m2 = {a.question_id: a.option_index for a in my_new.answers}
        map_p2 = {a.question_id: a.option_index for a in partner_new.answers}

        total_tracked = 0
        kept_me = 0
        kept_partner = 0
        unlocked = bool(comparison["mutual_unlocked"])

        for idx, q in enumerate(room_qs):
            if q.id not in map_m1 or q.id not in map_p1 or q.id not in map_m2 or q.id not in map_p2:
                continue
            total_tracked += 1
            m1, p1, m2, p2 = map_m1[q.id], map_p1[q.id], map_m2[q.id], map_p2[q.id]
            if m2 == m1:
                kept_me += 1
            if p2 == p1:
                kept_partner += 1

            is_swap = False
            direction = ""
            if m1 == p1 and m2 == p2 and m2 == m1:
                state_key = "anchored_match"
                state_label = "Đồng điệu bền vững"
            elif m2 == p2 and m2 != m1 and p2 != p1:
                state_key = "co_evolution"
                state_label = "Cùng nhịp chuyển hóa"
            elif m1 != p1 and m2 == p2:
                state_key = "convergence"
                state_label = "Hội tụ góc nhìn"
                if m2 == p1 and p2 == p1:
                    direction = "me_to_partner"
                    transition_summary["me_moved_to_partner"] += 1
                elif p2 == m1 and m2 == m1:
                    direction = "partner_to_me"
                    transition_summary["partner_moved_to_me"] += 1
            elif m1 == p1 and m2 != p2:
                state_key = "divergence"
                state_label = "Phân tách góc nhìn"
            else:
                state_key = "persistent_diff"
                state_label = "Khác biệt bền vững"
                if m2 == p1 and p2 == m1:
                    is_swap = True
                    state_label = "Hoán đổi vị trí"
                    transition_summary["swap_count"] += 1

            transition_summary[state_key] += 1
            opts = [o.option_text for o in q.options]
            item = {
                "index": idx + 1,
                "question_id": q.id,
                "category": q.category.name if q.category else "Tổng hợp",
                "question_text": q.question_text,
                "state": state_key,
                "state_label": state_label,
                "is_swap": is_swap,
                "direction": direction,
                "me_changed": m2 != m1,
                "my_prev_letter": LETTERS[m1] if m1 < len(LETTERS) else "",
                "my_prev_text": opts[m1] if m1 < len(opts) else "",
                "my_new_letter": LETTERS[m2] if m2 < len(LETTERS) else "",
                "my_new_text": opts[m2] if m2 < len(opts) else "",
            }
            if unlocked:
                item["partner_prev_letter"] = LETTERS[p1] if p1 < len(LETTERS) else ""
                item["partner_prev_text"] = opts[p1] if p1 < len(opts) else ""
                item["partner_new_letter"] = LETTERS[p2] if p2 < len(LETTERS) else ""
                item["partner_new_text"] = opts[p2] if p2 < len(opts) else ""
            else:
                item["partner_prev_letter"] = None
                item["partner_prev_text"] = None
                item["partner_new_letter"] = None
                item["partner_new_text"] = None
            transition_items.append(item)

        if total_tracked > 0:
            self_consistency_me = round((kept_me / total_tracked) * 100)
            self_consistency_partner = round((kept_partner / total_tracked) * 100)

    timeline = build_pair_timeline(schedule.user_a_id, schedule.user_b_id, origin_room_id=schedule.origin_room_id)

    report = {
        "schedule_uid": schedule.schedule_uid,
        "retake_mode": schedule.retake_mode,
        "round_number": schedule.round_number,
        "my_name": my_new.player_name_snapshot,
        "partner_name": partner_new.player_name_snapshot,
        "my_attempt_uid": my_new.attempt_uid,
        "partner_attempt_uid": partner_new.attempt_uid,
        "seed_code": my_new.room.seed_code,
        "has_previous": prev_metrics is not None,
        "prev_match_percent": prev_match,
        "new_match_percent": new_match,
        "delta_match": delta_match,
        "prev_weighted_percent": prev_weighted,
        "new_weighted_percent": new_weighted,
        "delta_weighted": delta_weighted,
        "trend_label": trend_label,
        "trend_tone": trend_tone,
        "self_consistency_me": self_consistency_me,
        "self_consistency_partner": self_consistency_partner,
        "transition_summary": transition_summary,
        "transition_items": transition_items,
        "radar": radar,
        "timeline": timeline,
        "comparison": comparison,
    }
    report["evaluation"] = build_drift_evaluation(report)
    return report
