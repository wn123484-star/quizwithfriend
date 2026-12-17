from app.models.quiz import AttemptAnswer, QuizAttempt
from app.models.system import SystemSetting
from app.services.quiz_engine import LETTERS, _calculate_raw_metrics, get_room_questions


def get_community_min_sample():
    row = SystemSetting.query.filter_by(setting_key="community_min_sample_size").first()
    try:
        return max(1, int(row.setting_value)) if row and row.setting_value else 5
    except ValueError:
        return 5


def build_share_group_stats(share_group, viewer_attempt=None):
    if not share_group:
        return None
    room = share_group.room
    room_questions = get_room_questions(room)

    all_attempts = (
        QuizAttempt.query.filter_by(share_group_id=share_group.id)
        .order_by(QuizAttempt.completed_at.desc(), QuizAttempt.started_at.desc())
        .all()
    )
    completed = [a for a in all_attempts if a.status == "completed"]
    in_progress_count = len(all_attempts) - len(completed)

    viewer_completed = bool(viewer_attempt and viewer_attempt.status == "completed")

    participants = []
    answer_maps = {}
    for att in completed:
        amap = {a.question_id: a.option_index for a in att.answers}
        answer_maps[att.id] = amap
        participants.append(
            {
                "attempt_uid": att.attempt_uid,
                "name": att.player_name_snapshot,
                "is_guest": att.user_id is None,
                "is_me": bool(viewer_attempt and att.id == viewer_attempt.id),
                "duration_sec": att.duration_sec or 0,
                "completed_at": att.completed_at.strftime("%H:%M %d/%m") if att.completed_at else "",
            }
        )

    avg_duration = round(sum((a.duration_sec or 0) for a in completed) / len(completed)) if completed else 0

    pairwise = []
    if viewer_completed and len(completed) >= 2:
        for i in range(len(completed)):
            for j in range(i + 1, len(completed)):
                a1 = completed[i]
                a2 = completed[j]
                m = _calculate_raw_metrics(room_questions, answer_maps[a1.id], answer_maps[a2.id])
                pairwise.append(
                    {
                        "name_a": a1.player_name_snapshot,
                        "name_b": a2.player_name_snapshot,
                        "uid_a": a1.attempt_uid,
                        "uid_b": a2.attempt_uid,
                        "match_percent": int(round(m["match_percent"])),
                        "weighted_percent": int(round(m["weighted_percent"])),
                        "match_count": m["match_count"],
                        "overlap_count": m["overlap_count"],
                    }
                )
        pairwise.sort(key=lambda x: -x["match_percent"])

    consensus_questions = []
    debate_questions = []
    if viewer_completed and len(completed) >= 2:
        q_scores = []
        for idx, q in enumerate(room_questions):
            counts = {}
            total_ans = 0
            for att in completed:
                choice = answer_maps[att.id].get(q.id)
                if choice is not None:
                    counts[choice] = counts.get(choice, 0) + 1
                    total_ans += 1
            if total_ans < 2:
                continue
            top_count = max(counts.values())
            agreement_pct = round((top_count / total_ans) * 100)
            distinct_choices = len(counts)
            q_scores.append(
                {
                    "index": idx + 1,
                    "category": q.category.name if q.category else "Tổng hợp",
                    "question_text": q.question_text,
                    "agreement_pct": agreement_pct,
                    "distinct_choices": distinct_choices,
                    "total_answers": total_ans,
                }
            )
        consensus_questions = sorted(q_scores, key=lambda x: (-x["agreement_pct"], x["index"]))[:3]
        debate_questions = sorted(q_scores, key=lambda x: (x["agreement_pct"], -x["distinct_choices"], x["index"]))[:3]

    return {
        "group_code": share_group.group_code,
        "seed_code": room.seed_code,
        "question_count": room.question_count,
        "total_started": len(all_attempts),
        "completed_count": len(completed),
        "in_progress_count": in_progress_count,
        "avg_duration_sec": avg_duration,
        "participants": participants,
        "pairwise": pairwise,
        "consensus_questions": consensus_questions,
        "debate_questions": debate_questions,
        "viewer_completed": viewer_completed,
    }


def build_community_stats(room, my_attempt=None):
    min_sample = get_community_min_sample()
    all_room_attempts = QuizAttempt.query.filter_by(room_id=room.id).all()
    completed_room = [a for a in all_room_attempts if a.status == "completed"]
    total_started = len(all_room_attempts)
    total_completed = len(completed_room)
    completion_rate = round((total_completed / total_started) * 100) if total_started else 0
    avg_duration = round(sum((a.duration_sec or 0) for a in completed_room) / total_completed) if total_completed else 0

    room_questions = get_room_questions(room)
    q_ids = [q.id for q in room_questions]
    my_map = {a.question_id: a.option_index for a in my_attempt.answers} if (my_attempt and my_attempt.status == "completed") else {}

    all_completed_attempt_ids = [
        r[0]
        for r in QuizAttempt.query.with_entities(QuizAttempt.id)
        .filter_by(status="completed")
        .all()
    ]

    counts_by_q = {qid: {} for qid in q_ids}
    if all_completed_attempt_ids and q_ids:
        rows = (
            AttemptAnswer.query.with_entities(AttemptAnswer.question_id, AttemptAnswer.option_index)
            .filter(
                AttemptAnswer.question_id.in_(q_ids),
                AttemptAnswer.attempt_id.in_(all_completed_attempt_ids),
            )
            .all()
        )
        for qid, opt_idx in rows:
            bucket = counts_by_q.setdefault(qid, {})
            bucket[opt_idx] = bucket.get(opt_idx, 0) + 1

    question_distributions = []
    unlocked_questions_count = 0

    for idx, q in enumerate(room_questions):
        bucket = counts_by_q.get(q.id, {})
        total_votes = sum(bucket.values())
        is_enough = total_votes >= min_sample
        if is_enough:
            unlocked_questions_count += 1
        opts = [o.option_text for o in q.options]
        my_choice = my_map.get(q.id)

        opt_bars = []
        top_opt_idx = None
        top_votes = -1
        for opt_idx, opt_text in enumerate(opts):
            votes = bucket.get(opt_idx, 0)
            if votes > top_votes:
                top_votes = votes
                top_opt_idx = opt_idx
            pct = round((votes / total_votes) * 100) if (is_enough and total_votes > 0) else 0
            opt_bars.append(
                {
                    "letter": LETTERS[opt_idx] if opt_idx < len(LETTERS) else str(opt_idx + 1),
                    "text": opt_text,
                    "percent": pct,
                    "is_my_choice": my_choice == opt_idx,
                }
            )

        stance_label = ""
        if is_enough and my_choice is not None:
            my_pct = round((bucket.get(my_choice, 0) / total_votes) * 100)
            if my_choice == top_opt_idx:
                stance_label = f"Số đông đồng tình ({my_pct}%)"
            elif my_pct <= 20:
                stance_label = f"Góc nhìn độc đáo ({my_pct}%)"
            else:
                stance_label = f"Nhóm quan điểm phổ biến ({my_pct}%)"

        question_distributions.append(
            {
                "index": idx + 1,
                "question_id": q.id,
                "category": q.category.name if q.category else "Tổng hợp",
                "question_text": q.question_text,
                "total_votes": total_votes,
                "is_unlocked": is_enough,
                "stance_label": stance_label,
                "options": opt_bars if is_enough else [],
            }
        )

    return {
        "seed_code": room.seed_code,
        "min_sample_size": min_sample,
        "room_total_started": total_started,
        "room_total_completed": total_completed,
        "room_completion_rate": completion_rate,
        "room_avg_duration_sec": avg_duration,
        "unlocked_questions_count": unlocked_questions_count,
        "total_questions": len(room_questions),
        "questions": question_distributions,
    }
