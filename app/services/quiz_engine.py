import json
import random
import re
import secrets
import uuid
from datetime import datetime, timezone
from sqlalchemy import desc
from app.extensions import db, socketio
from app.models.bank import Category, Question
from app.models.quiz import AttemptAnswer, ComparisonConsent, QuizAttempt, QuizRoom, ShareGroup
from app.services.evaluation_service import build_pair_evaluation
from app.services.notification_service import create_notification
from app.utils.themes import format_vn_time

SEED_ALPHA = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
ALLOWED_COUNTS = (10, 20, 30, 50)
MAX_OVERLAP_RATIO = 0.07
LETTERS = ("A", "B", "C", "D", "E", "F")


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _deterministic_shuffle(items, seed_str):
    copy = list(items)
    rng = random.Random(str(seed_str))
    rng.shuffle(copy)
    return copy


def _build_stratified_sequence(questions, epoch_seed):
    buckets = {}
    for q in questions:
        cat_name = q.category.name if q.category else "Tổng hợp"
        buckets.setdefault(cat_name, []).append(q)

    sorted_cats = sorted(buckets.keys())
    shuffled_cats = _deterministic_shuffle(sorted_cats, f"{epoch_seed}::cats")

    queues = {}
    for cat in shuffled_cats:
        items = sorted(buckets[cat], key=lambda item: item.id)
        queues[cat] = _deterministic_shuffle(items, f"{epoch_seed}::cat::{cat}")

    ordered = []
    progress = True
    while progress:
        progress = False
        for cat in shuffled_cats:
            q_list = queues.get(cat)
            if q_list:
                ordered.append(q_list.pop(0))
                progress = True
    return ordered


def format_structured_seed(epoch, slot, salt_char=None):
    e_char = SEED_ALPHA[epoch % 32]
    safe_slot = slot % 1024
    s1 = SEED_ALPHA[safe_slot // 32]
    s2 = SEED_ALPHA[safe_slot % 32]
    salt = salt_char or SEED_ALPHA[secrets.randbelow(32)]
    return f"DD-{e_char}{s1}{s2}{salt}"


def parse_structured_seed(seed_code):
    clean = str(seed_code or "").strip().upper()
    m = re.match(r"^(?:[A-Z]{2}-)?([A-Z0-9]{4})$", clean)
    if not m:
        return None
    code = m.group(1)
    idxs = [SEED_ALPHA.find(ch) for ch in code]
    if any(i < 0 for i in idxs):
        return None
    return {"epoch": idxs[0], "slot": idxs[1] * 32 + idxs[2], "salt": code[3]}


def normalize_seed_code(raw_seed):
    cleaned = re.sub(r"[^A-Z0-9-]", "", str(raw_seed or "").strip().upper())[:24]
    return cleaned


def select_questions_by_seed(active_questions, count, seed_code):
    if not active_questions:
        return []
    actual_count = min(int(count), len(active_questions))
    if len(active_questions) <= actual_count:
        return _deterministic_shuffle(active_questions, f"{seed_code}::all")

    parsed = parse_structured_seed(seed_code)
    if parsed:
        num_slots = max(1, len(active_questions) // actual_count)
        effective_epoch = parsed["epoch"] + (parsed["slot"] // num_slots)
        effective_slot = parsed["slot"] % num_slots
        epoch_seed = f"EP{effective_epoch}::all-balanced"
        ordered = _build_stratified_sequence(active_questions, epoch_seed)
        perm = _deterministic_shuffle(list(range(num_slots)), f"{epoch_seed}::slots")
        actual_slot = perm[effective_slot]
        picked = ordered[actual_slot * actual_count : (actual_slot + 1) * actual_count]
        return _deterministic_shuffle(picked, f"{seed_code}::ord")

    fallback = _build_stratified_sequence(active_questions, f"{seed_code}::all-balanced")
    return _deterministic_shuffle(fallback[:actual_count], f"{seed_code}::ord")


def _recent_played_question_sets(user=None, guest=None, limit=20):
    query = QuizAttempt.query
    if user:
        query = query.filter_by(user_id=user.id)
    elif guest:
        query = query.filter_by(guest_session_id=guest.id)
    else:
        return []
    attempts = query.order_by(desc(QuizAttempt.started_at)).limit(limit).all()
    sets = []
    for att in attempts:
        if att.room and att.room.question_ids_json:
            try:
                ids = json.loads(att.room.question_ids_json)
                sets.append(set(int(i) for i in ids))
            except Exception:
                continue
    return sets


def generate_low_overlap_seed(count=20, user=None, guest=None):
    active_questions = Question.query.filter_by(is_active=True).order_by(Question.id.asc()).all()
    if not active_questions:
        return format_structured_seed(0, secrets.randbelow(64))

    actual_count = min(int(count), len(active_questions))
    num_slots = max(1, len(active_questions) // actual_count)
    max_allowed = int(actual_count * MAX_OVERLAP_RATIO)
    history_sets = _recent_played_question_sets(user=user, guest=guest)

    existing_seeds = {r[0] for r in db.session.query(QuizRoom.seed_code).all()}
    best_seed = None
    best_overlap = 10**9

    for _ in range(32):
        epoch = secrets.randbelow(32)
        slot = secrets.randbelow(num_slots)
        cand = format_structured_seed(epoch, slot)
        if cand in existing_seeds:
            continue
        picked_ids = [q.id for q in select_questions_by_seed(active_questions, actual_count, cand)]
        worst = 0
        for ref in history_sets:
            ov = sum(1 for qid in picked_ids if qid in ref)
            if ov > worst:
                worst = ov
        if worst <= max_allowed:
            return cand
        if worst < best_overlap:
            best_overlap = worst
            best_seed = cand

    return best_seed or format_structured_seed(secrets.randbelow(32), secrets.randbelow(num_slots))


def get_or_create_quiz_room(seed_code=None, question_count=20, user=None, guest=None, title=None):
    safe_count = int(question_count) if int(question_count or 20) in ALLOWED_COUNTS else 20
    clean_seed = normalize_seed_code(seed_code) if seed_code else ""
    if clean_seed:
        existing = QuizRoom.query.filter_by(seed_code=clean_seed).first()
        if existing:
            return existing
    else:
        clean_seed = generate_low_overlap_seed(count=safe_count, user=user, guest=guest)

    active_questions = Question.query.filter_by(is_active=True).order_by(Question.id.asc()).all()
    if not active_questions:
        return None

    picked = select_questions_by_seed(active_questions, safe_count, clean_seed)
    q_ids = [q.id for q in picked]

    room = QuizRoom(
        seed_code=clean_seed,
        title=(str(title).strip()[:160] if title else None),
        creator_user_id=user.id if user else None,
        creator_guest_id=guest.id if (guest and not user) else None,
        question_count=len(q_ids),
        question_ids_json=json.dumps(q_ids),
    )
    db.session.add(room)
    db.session.commit()
    return room


def _generate_group_code():
    for _ in range(20):
        body = "".join(SEED_ALPHA[secrets.randbelow(len(SEED_ALPHA))] for _ in range(6))
        code = f"G-{body}"
        if ShareGroup.query.filter_by(group_code=code).first() is None:
            return code
    return f"G-{secrets.token_hex(4).upper()}"


def create_share_group(room, group_type="quick_share", user=None, guest=None, live_room_id=None, retake_schedule_id=None):
    group = ShareGroup(
        group_code=_generate_group_code(),
        room_id=room.id,
        group_type=group_type,
        live_room_id=live_room_id,
        retake_schedule_id=retake_schedule_id,
        creator_user_id=user.id if user else None,
        creator_guest_id=guest.id if (guest and not user) else None,
    )
    db.session.add(group)
    db.session.commit()
    return group


def get_room_questions(room):
    try:
        q_ids = [int(x) for x in json.loads(room.question_ids_json or "[]")]
    except Exception:
        q_ids = []
    if not q_ids:
        return []
    rows = Question.query.filter(Question.id.in_(q_ids)).all()
    q_map = {q.id: q for q in rows}
    return [q_map[qid] for qid in q_ids if qid in q_map]


def is_attempt_owner(attempt, user=None, guest=None):
    if user and attempt.user_id == user.id:
        return True
    if guest and attempt.guest_session_id == guest.id:
        return True
    return False


def start_or_resume_attempt(room, share_group, player_name, user=None, guest=None, theme_id="sage", auto_advance=False, schedule_id=None):
    query = QuizAttempt.query.filter_by(room_id=room.id, status="in_progress")
    if schedule_id:
        query = query.filter_by(schedule_id=schedule_id)
    elif share_group:
        query = query.filter_by(share_group_id=share_group.id)
    if user:
        query = query.filter_by(user_id=user.id)
    elif guest:
        query = query.filter_by(guest_session_id=guest.id)
    else:
        query = None

    if query is not None:
        existing = query.order_by(desc(QuizAttempt.last_activity_at)).first()
        if existing:
            return existing

    clean_name = str(player_name or "").strip()[:64]
    if not clean_name:
        if user:
            clean_name = user.display_name
        elif guest:
            clean_name = guest.display_name
        else:
            clean_name = "Người tham gia"

    attempt = QuizAttempt(
        attempt_uid=str(uuid.uuid4()),
        room_id=room.id,
        share_group_id=share_group.id if share_group else None,
        schedule_id=schedule_id,
        user_id=user.id if user else None,
        guest_session_id=guest.id if guest else None,
        player_name_snapshot=clean_name,
        status="in_progress",
        current_index=0,
        default_reveal_public=False,
        used_tts=False,
        used_auto_advance=bool(auto_advance),
        theme_used=theme_id or "sage",
    )
    db.session.add(attempt)
    db.session.commit()
    return attempt


def save_attempt_answer(attempt, question_id, option_index, current_index=None, used_tts=None, used_auto_advance=None):
    q_ids = set(int(x) for x in json.loads(attempt.room.question_ids_json or "[]"))
    qid = int(question_id)
    if qid not in q_ids:
        return False, "Câu hỏi không thuộc bộ đề này."

    opt_idx = int(option_index)
    if opt_idx < 0 or opt_idx > 5:
        return False, "Lựa chọn không hợp lệ."

    ans = AttemptAnswer.query.filter_by(attempt_id=attempt.id, question_id=qid).first()
    if ans is None:
        ans = AttemptAnswer(attempt_id=attempt.id, question_id=qid, option_index=opt_idx)
        db.session.add(ans)
    else:
        ans.option_index = opt_idx
        ans.answered_at = utcnow()

    if current_index is not None:
        attempt.current_index = max(0, min(int(current_index), max(0, len(q_ids) - 1)))
    if used_tts is not None and bool(used_tts):
        attempt.used_tts = True
    if used_auto_advance is not None:
        attempt.used_auto_advance = bool(used_auto_advance)
    attempt.last_activity_at = utcnow()
    db.session.commit()
    return True, None


def _question_weight(question):
    if not question.tags:
        return 1.0
    return max((float(t.weight or 1.0) for t in question.tags), default=1.0)


def get_match_insight(percent):
    if percent >= 85:
        return {"icon": "bi-stars", "text": "Rất đồng điệu", "tone": "high"}
    if percent >= 65:
        return {"icon": "bi-check2-circle", "text": "Khá ăn ý", "tone": "good"}
    if percent >= 45:
        return {"icon": "bi-compass", "text": "Cân bằng thú vị", "tone": "mid"}
    return {"icon": "bi-shuffle", "text": "Góc nhìn đa chiều", "tone": "diverse"}


def _ordered_pair(att1, att2):
    if att1.id < att2.id:
        return att1, att2, True
    return att2, att1, False


def _calculate_raw_metrics(room_questions, map_a, map_b):
    overlap = 0
    matched = 0
    w_total = 0.0
    w_matched = 0.0
    cat_stats = {}

    for q in room_questions:
        if q.id in map_a and q.id in map_b:
            overlap += 1
            w = _question_weight(q)
            w_total += w
            cat_name = q.category.name if q.category else "Tổng hợp"
            st = cat_stats.setdefault(cat_name, {"total": 0, "match": 0})
            st["total"] += 1
            if map_a[q.id] == map_b[q.id]:
                matched += 1
                w_matched += w
                st["match"] += 1

    match_pct = round((matched / overlap) * 100, 1) if overlap else 0.0
    weighted_pct = round((w_matched / w_total) * 100, 1) if w_total > 0 else match_pct
    by_category = []
    for cat_name, st in cat_stats.items():
        pct = round((st["match"] / st["total"]) * 100) if st["total"] else 0
        by_category.append(
            {
                "category": cat_name,
                "total": st["total"],
                "match": st["match"],
                "percent": pct,
            }
        )
    by_category.sort(key=lambda item: (-item["percent"], -item["total"], item["category"]))
    return {
        "overlap_count": overlap,
        "match_count": matched,
        "match_percent": match_pct,
        "weighted_percent": weighted_pct,
        "by_category": by_category,
    }


def get_or_create_comparison_record(att1, att2):
    low, high, _ = _ordered_pair(att1, att2)
    rec = ComparisonConsent.query.filter_by(attempt_a_id=low.id, attempt_b_id=high.id).first()
    room_questions = get_room_questions(low.room)
    map_a = {a.question_id: a.option_index for a in low.answers}
    map_b = {a.question_id: a.option_index for a in high.answers}
    metrics = _calculate_raw_metrics(room_questions, map_a, map_b)

    if rec is None:
        rec = ComparisonConsent(
            room_id=low.room_id,
            share_group_id=low.share_group_id or high.share_group_id,
            attempt_a_id=low.id,
            attempt_b_id=high.id,
            a_consent=bool(low.default_reveal_public),
            b_consent=bool(high.default_reveal_public),
            match_percent=metrics["match_percent"],
            weighted_percent=metrics["weighted_percent"],
            overlap_count=metrics["overlap_count"],
            match_count=metrics["match_count"],
        )
        db.session.add(rec)
        db.session.commit()
    else:
        rec.match_percent = metrics["match_percent"]
        rec.weighted_percent = metrics["weighted_percent"]
        rec.overlap_count = metrics["overlap_count"]
        rec.match_count = metrics["match_count"]
        db.session.commit()
    return rec, metrics


def complete_attempt(attempt):
    room_questions = get_room_questions(attempt.room)
    ans_map = {a.question_id: a.option_index for a in attempt.answers}
    missing = [idx + 1 for idx, q in enumerate(room_questions) if q.id not in ans_map]
    if missing:
        return False, f"Bạn còn câu {missing[0]} chưa chọn phương án.", missing[0] - 1

    now = utcnow()
    attempt.status = "completed"
    attempt.completed_at = now
    attempt.last_activity_at = now
    if attempt.started_at:
        attempt.duration_sec = max(1, int((now - attempt.started_at).total_seconds()))
    db.session.commit()

    if attempt.schedule_id:
        from app.services.schedule_service import on_schedule_attempt_completed
        on_schedule_attempt_completed(attempt)
    elif attempt.share_group_id:
        peers = (
            QuizAttempt.query.filter(
                QuizAttempt.share_group_id == attempt.share_group_id,
                QuizAttempt.status == "completed",
                QuizAttempt.id != attempt.id,
            )
            .all()
        )
        for peer in peers:
            rec, metrics = get_or_create_comparison_record(attempt, peer)
            pct_int = int(round(metrics["match_percent"]))
            if attempt.share_group.group_type != "live_room":
                create_notification(
                    title=f"{attempt.player_name_snapshot} vừa hoàn tất bộ câu hỏi",
                    body=f"Mã bộ {attempt.room.seed_code} · Mức độ đồng điệu giữa hai bạn đạt {pct_int}%.",
                    notif_type="comparison",
                    target_url=f"/result/{peer.attempt_uid}?partner={attempt.attempt_uid}",
                    user_id=peer.user_id,
                    guest_session_id=peer.guest_session_id if not peer.user_id else None,
                )
        socketio.emit(
            "group_updated",
            {
                "group_code": attempt.share_group.group_code,
                "seed_code": attempt.room.seed_code,
                "attempt_uid": attempt.attempt_uid,
                "player_name": attempt.player_name_snapshot,
                "event": "attempt_completed",
            },
            to=f"share_group_{attempt.share_group.group_code}",
        )

        if attempt.share_group.group_type == "live_room" and attempt.share_group.live_room_id:
            from app.services.live_room_service import on_live_attempt_completed
            on_live_attempt_completed(attempt)

    return True, None, None


def build_pair_comparison_payload(my_attempt, partner_attempt):
    if my_attempt.status != "completed" or partner_attempt.status != "completed":
        return None
    if my_attempt.room_id != partner_attempt.room_id:
        return None

    rec, metrics = get_or_create_comparison_record(my_attempt, partner_attempt)
    _, _, my_is_a = _ordered_pair(my_attempt, partner_attempt)

    my_consent = bool(rec.a_consent if my_is_a else rec.b_consent)
    partner_consent = bool(rec.b_consent if my_is_a else rec.a_consent)
    mutual_unlocked = bool(my_consent and partner_consent)

    if mutual_unlocked:
        consent_state = "MUTUAL_UNLOCKED"
    elif my_consent and not partner_consent:
        consent_state = "ME_ONLY"
    elif not my_consent and partner_consent:
        consent_state = "PARTNER_ONLY"
    else:
        consent_state = "NONE"

    room_questions = get_room_questions(my_attempt.room)
    my_map = {a.question_id: a.option_index for a in my_attempt.answers}
    partner_map = {a.question_id: a.option_index for a in partner_attempt.answers}

    details = []
    for idx, q in enumerate(room_questions):
        opts = [o.option_text for o in q.options]
        my_idx = my_map.get(q.id)
        p_idx = partner_map.get(q.id)
        row = {
            "index": idx + 1,
            "question_id": q.id,
            "category": q.category.name if q.category else "Tổng hợp",
            "question_text": q.question_text,
            "my_choice": my_idx,
            "my_letter": LETTERS[my_idx] if my_idx is not None and my_idx < len(LETTERS) else "",
            "my_text": opts[my_idx] if my_idx is not None and my_idx < len(opts) else "",
        }
        if mutual_unlocked and p_idx is not None:
            row["partner_choice"] = p_idx
            row["partner_letter"] = LETTERS[p_idx] if p_idx < len(LETTERS) else ""
            row["partner_text"] = opts[p_idx] if p_idx < len(opts) else ""
            row["status"] = "match" if my_idx == p_idx else "diff"
        else:
            row["partner_choice"] = None
            row["partner_letter"] = None
            row["partner_text"] = None
            row["status"] = "locked"
        details.append(row)

    suggested_topics = [c["category"] for c in metrics["by_category"][-2:]] if metrics["by_category"] else []
    insight = get_match_insight(metrics["match_percent"])

    payload = {
        "my_attempt_uid": my_attempt.attempt_uid,
        "my_name": my_attempt.player_name_snapshot,
        "partner_attempt_uid": partner_attempt.attempt_uid,
        "partner_name": partner_attempt.player_name_snapshot,
        "partner_user_id": partner_attempt.user_id,
        "seed_code": my_attempt.room.seed_code,
        "match_percent": int(round(metrics["match_percent"])),
        "weighted_percent": int(round(metrics["weighted_percent"])),
        "match_count": metrics["match_count"],
        "overlap_count": metrics["overlap_count"],
        "diff_count": metrics["overlap_count"] - metrics["match_count"],
        "insight": insight,
        "by_category": metrics["by_category"],
        "suggested_topics": suggested_topics,
        "my_consent": my_consent,
        "partner_consent": partner_consent,
        "mutual_unlocked": mutual_unlocked,
        "consent_state": consent_state,
        "updated_at": format_vn_time(rec.updated_at, "%H:%M:%S %d/%m/%Y"),
        "details": details,
    }
    payload["evaluation"] = build_pair_evaluation(payload)
    return payload


def toggle_pair_consent(my_attempt, partner_attempt, allow_detail):
    rec, _ = get_or_create_comparison_record(my_attempt, partner_attempt)
    _, _, my_is_a = _ordered_pair(my_attempt, partner_attempt)
    new_val = bool(allow_detail)
    prev_mutual = rec.is_mutual_unlocked

    if my_is_a:
        rec.a_consent = new_val
    else:
        rec.b_consent = new_val
    rec.updated_at = utcnow()
    db.session.commit()

    now_mutual = rec.is_mutual_unlocked
    payload_for_partner = build_pair_comparison_payload(partner_attempt, my_attempt)

    socketio.emit(
        "consent_updated",
        {
            "attempt_uid": partner_attempt.attempt_uid,
            "partner_uid": my_attempt.attempt_uid,
            "mutual_unlocked": now_mutual,
            "consent_state": payload_for_partner["consent_state"] if payload_for_partner else "NONE",
            "actor_name": my_attempt.player_name_snapshot,
        },
        to=f"attempt_{partner_attempt.attempt_uid}",
    )

    if new_val:
        if now_mutual and not prev_mutual:
            create_notification(
                title=f"Đã mở khóa góc nhìn chi tiết với {my_attempt.player_name_snapshot}",
                body=f"Cả hai bạn đã đồng ý công khai chi tiết cho mã bộ {my_attempt.room.seed_code}.",
                notif_type="consent_unlocked",
                target_url=f"/result/{partner_attempt.attempt_uid}?partner={my_attempt.attempt_uid}",
                user_id=partner_attempt.user_id,
                guest_session_id=partner_attempt.guest_session_id if not partner_attempt.user_id else None,
            )
        elif not now_mutual:
            create_notification(
                title=f"{my_attempt.player_name_snapshot} muốn mở khóa góc nhìn chi tiết",
                body=f"Bạn ấy đã gạt công tắc đồng ý cho mã bộ {my_attempt.room.seed_code}.",
                notif_type="consent_request",
                target_url=f"/result/{partner_attempt.attempt_uid}?partner={my_attempt.attempt_uid}",
                user_id=partner_attempt.user_id,
                guest_session_id=partner_attempt.guest_session_id if not partner_attempt.user_id else None,
            )

    return build_pair_comparison_payload(my_attempt, partner_attempt)


def set_attempt_reveal_all(my_attempt, reveal_all):
    val = bool(reveal_all)
    my_attempt.default_reveal_public = val
    db.session.commit()
    if not my_attempt.share_group_id:
        return 0
    peers = (
        QuizAttempt.query.filter(
            QuizAttempt.share_group_id == my_attempt.share_group_id,
            QuizAttempt.status == "completed",
            QuizAttempt.id != my_attempt.id,
        )
        .all()
    )
    for peer in peers:
        toggle_pair_consent(my_attempt, peer, val)
    return len(peers)
