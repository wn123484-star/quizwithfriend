import secrets
from datetime import datetime, timedelta, timezone
from sqlalchemy import desc
from app.extensions import db, socketio
from app.models.live import LiveRoom, LiveRoomDeck, LiveRoomMember
from app.models.quiz import QuizAttempt, ShareGroup
from app.services.notification_service import create_notification
from app.services.quiz_engine import (
    ALLOWED_COUNTS,
    _calculate_raw_metrics,
    create_share_group,
    get_or_create_quiz_room,
    get_room_questions,
    start_or_resume_attempt,
    utcnow,
)
from app.services.stats_service import build_share_group_stats

ROOM_ALPHA = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def _generate_room_code():
    for _ in range(30):
        code = "".join(ROOM_ALPHA[secrets.randbelow(len(ROOM_ALPHA))] for _ in range(6))
        if LiveRoom.query.filter_by(room_code=code).first() is None:
            return code
    return secrets.token_hex(3).upper()


def _is_member_match(member, user=None, guest=None):
    if user and member.user_id == user.id:
        return True
    if guest and not user and member.guest_session_id == guest.id:
        return True
    return False


def is_room_host(live_room, user=None, guest=None):
    if user and live_room.host_user_id == user.id:
        return True
    if guest and not user and live_room.host_guest_id == guest.id:
        return True
    return False


def find_member(live_room, user=None, guest=None):
    for m in live_room.members:
        if _is_member_match(m, user=user, guest=guest):
            return m
    return None


def create_live_room(title, display_name, user=None, guest=None):
    clean_title = str(title or "").strip()[:120] or "Phòng cùng làm"
    clean_name = str(display_name or "").strip()[:64] or (user.display_name if user else (guest.display_name if guest else "Chủ phòng"))

    live_room = LiveRoom(
        room_code=_generate_room_code(),
        title=clean_title,
        host_user_id=user.id if user else None,
        host_guest_id=guest.id if (guest and not user) else None,
        status="LOBBY",
        current_deck_order=0,
    )
    db.session.add(live_room)
    db.session.flush()

    member = LiveRoomMember(
        live_room_id=live_room.id,
        user_id=user.id if user else None,
        guest_session_id=guest.id if (guest and not user) else None,
        display_name=clean_name,
        is_online=True,
        is_ready=False,
    )
    db.session.add(member)
    db.session.commit()
    return live_room


def join_live_room(live_room, display_name, user=None, guest=None):
    clean_name = str(display_name or "").strip()[:64] or (user.display_name if user else (guest.display_name if guest else "Thành viên"))
    member = find_member(live_room, user=user, guest=guest)
    now = utcnow()
    if member is None:
        member = LiveRoomMember(
            live_room_id=live_room.id,
            user_id=user.id if user else None,
            guest_session_id=guest.id if (guest and not user) else None,
            display_name=clean_name,
            is_online=True,
            is_ready=False,
            joined_at=now,
            last_ping_at=now,
        )
        db.session.add(member)
    else:
        member.display_name = clean_name
        member.is_online = True
        member.last_ping_at = now
    live_room.updated_at = now
    db.session.commit()
    broadcast_live_room_update(live_room, event_name="member_joined", actor_name=clean_name)
    return member


def ping_member_presence(live_room, user=None, guest=None, is_online=True):
    member = find_member(live_room, user=user, guest=guest)
    if not member:
        return None
    changed = member.is_online != bool(is_online)
    member.is_online = bool(is_online)
    member.last_ping_at = utcnow()
    db.session.commit()
    if changed:
        broadcast_live_room_update(live_room, event_name="presence_changed", actor_name=member.display_name)
    return member


def add_deck_to_room(live_room, seed_code=None, question_count=20, user=None, guest=None, display_name=""):
    if live_room.status == "FINISHED":
        return None, "Phòng này đã tổng kết, không thể thêm bộ câu hỏi mới."
    member = find_member(live_room, user=user, guest=guest)
    if not member:
        return None, "Bạn cần tham gia phòng trước khi góp bộ câu hỏi."

    safe_count = int(question_count) if int(question_count or 20) in ALLOWED_COUNTS else 20
    quiz_room = get_or_create_quiz_room(
        seed_code=seed_code or None,
        question_count=safe_count,
        user=user,
        guest=guest,
    )
    if not quiz_room:
        return None, "Ngân hàng câu hỏi hiện đang trống."

    existing_seeds = {d.quiz_room.seed_code for d in live_room.decks if d.quiz_room}
    if quiz_room.seed_code in existing_seeds:
        return None, f"Mã bộ câu hỏi {quiz_room.seed_code} đã có trong danh sách vòng chơi của phòng."

    share_group = create_share_group(
        quiz_room,
        group_type="live_room",
        user=user,
        guest=guest,
        live_room_id=live_room.id,
    )

    next_order = max((d.deck_order for d in live_room.decks), default=0) + 1
    proposer = str(display_name or member.display_name or "Thành viên").strip()[:64]
    deck = LiveRoomDeck(
        live_room_id=live_room.id,
        deck_order=next_order,
        room_id=quiz_room.id,
        share_group_id=share_group.id,
        proposed_by_user_id=user.id if user else None,
        proposed_by_guest_id=guest.id if (guest and not user) else None,
        proposed_by_name=proposer,
        status="QUEUED",
    )
    db.session.add(deck)
    live_room.updated_at = utcnow()
    db.session.commit()
    broadcast_live_room_update(live_room, event_name="deck_added", actor_name=proposer)
    return deck, None


def remove_deck_from_room(live_room, deck_id, user=None, guest=None):
    deck = LiveRoomDeck.query.filter_by(id=deck_id, live_room_id=live_room.id).first()
    if not deck:
        return False, "Không tìm thấy bộ câu hỏi trong hàng đợi."
    if deck.status != "QUEUED":
        return False, "Chỉ có thể gỡ bộ câu hỏi đang chờ làm."
    allowed = is_room_host(live_room, user=user, guest=guest)
    if not allowed and user and deck.proposed_by_user_id == user.id:
        allowed = True
    if not allowed and guest and not user and deck.proposed_by_guest_id == guest.id:
        allowed = True
    if not allowed:
        return False, "Chỉ chủ phòng hoặc người đề xuất mới được gỡ mã này."
    db.session.delete(deck)
    live_room.updated_at = utcnow()
    db.session.commit()
    broadcast_live_room_update(live_room, event_name="deck_removed")
    return True, None


def kick_member_from_room(live_room, member_id, user=None, guest=None):
    if not is_room_host(live_room, user=user, guest=guest):
        return False, "Chỉ chủ phòng mới có quyền mời thành viên rời phòng."
    target = LiveRoomMember.query.filter_by(id=member_id, live_room_id=live_room.id).first()
    if not target:
        return False, "Không tìm thấy thành viên."
    if _is_member_match(target, user=user, guest=guest):
        return False, "Không thể tự xóa chủ phòng."
    removed_name = target.display_name
    db.session.delete(target)
    live_room.updated_at = utcnow()
    db.session.commit()
    _check_and_advance_if_all_ready(live_room)
    active_deck = get_active_deck(live_room)
    if active_deck:
        check_round_auto_complete(live_room, active_deck)
    broadcast_live_room_update(live_room, event_name="member_removed", actor_name=removed_name)
    return True, None


def get_active_deck(live_room):
    for d in live_room.decks:
        if d.status == "ACTIVE":
            return d
    return None


def get_next_queued_deck(live_room):
    queued = [d for d in live_room.decks if d.status == "QUEUED"]
    queued.sort(key=lambda item: item.deck_order)
    return queued[0] if queued else None


def get_last_completed_deck(live_room):
    done = [d for d in live_room.decks if d.status == "COMPLETED"]
    done.sort(key=lambda item: item.deck_order)
    return done[-1] if done else None


def _get_online_members(live_room):
    stale_cutoff = utcnow() - timedelta(minutes=15)
    online = []
    for m in live_room.members:
        if m.is_online and (m.last_ping_at is None or m.last_ping_at >= stale_cutoff):
            online.append(m)
    return online if online else list(live_room.members)


def _start_next_round(live_room):
    next_deck = get_next_queued_deck(live_room)
    if not next_deck:
        return None
    now = utcnow()
    next_deck.status = "ACTIVE"
    next_deck.started_at = now
    live_room.status = "IN_ROUND"
    live_room.current_deck_order = next_deck.deck_order
    live_room.updated_at = now
    for m in live_room.members:
        m.is_ready = False
    db.session.commit()
    broadcast_live_room_update(live_room, event_name="round_started")
    return next_deck


def _check_and_advance_if_all_ready(live_room):
    if live_room.status not in ("LOBBY", "INTERMISSION"):
        return False
    next_deck = get_next_queued_deck(live_room)
    if not next_deck:
        return False
    online_members = _get_online_members(live_room)
    if not online_members:
        return False
    if all(m.is_ready for m in online_members):
        _start_next_round(live_room)
        return True
    return False


def toggle_member_ready(live_room, is_ready, user=None, guest=None):
    if live_room.status not in ("LOBBY", "INTERMISSION"):
        return False, "Phòng hiện không ở trạng thái chờ sẵn sàng."
    member = find_member(live_room, user=user, guest=guest)
    if not member:
        return False, "Bạn chưa tham gia phòng này."
    if bool(is_ready) and get_next_queued_deck(live_room) is None:
        return False, "Hãy góp ít nhất 1 bộ câu hỏi vào hàng đợi trước khi bấm sẵn sàng."

    member.is_ready = bool(is_ready)
    member.is_online = True
    member.last_ping_at = utcnow()
    live_room.updated_at = utcnow()
    db.session.commit()

    started = _check_and_advance_if_all_ready(live_room)
    if not started:
        broadcast_live_room_update(live_room, event_name="ready_updated", actor_name=member.display_name)
    return True, None


def enter_active_round_attempt(live_room, user=None, guest=None, theme_id="sage"):
    if live_room.status != "IN_ROUND":
        return None, "Phòng chưa ở trạng thái làm bài."
    active_deck = get_active_deck(live_room)
    if not active_deck:
        return None, "Không tìm thấy vòng đang diễn ra."
    member = find_member(live_room, user=user, guest=guest)
    if not member:
        return None, "Bạn chưa tham gia phòng này."

    completed = _find_member_attempt_for_deck(active_deck, member, status="completed")
    if completed:
        return completed, None

    attempt = start_or_resume_attempt(
        room=active_deck.quiz_room,
        share_group=active_deck.share_group,
        player_name=member.display_name,
        user=user,
        guest=guest,
        theme_id=theme_id,
    )
    return attempt, None


def _find_member_attempt_for_deck(deck, member, status=None):
    if not deck or not deck.share_group_id:
        return None
    query = QuizAttempt.query.filter_by(share_group_id=deck.share_group_id)
    if status:
        query = query.filter_by(status=status)
    if member.user_id:
        query = query.filter_by(user_id=member.user_id)
    elif member.guest_session_id:
        query = query.filter_by(guest_session_id=member.guest_session_id)
    else:
        return None
    return query.order_by(desc(QuizAttempt.last_activity_at)).first()


def check_round_auto_complete(live_room, active_deck):
    if live_room.status != "IN_ROUND" or not active_deck or active_deck.status != "ACTIVE":
        return False
    online_members = _get_online_members(live_room)
    if not online_members:
        return False
    all_done = True
    for m in online_members:
        if _find_member_attempt_for_deck(active_deck, m, status="completed") is None:
            all_done = False
            break
    if all_done:
        now = utcnow()
        active_deck.status = "COMPLETED"
        active_deck.completed_at = now
        live_room.status = "INTERMISSION"
        live_room.updated_at = now
        for m in live_room.members:
            m.is_ready = False
        db.session.commit()
        for m in live_room.members:
            create_notification(
                title=f"Cả phòng đã hoàn tất vòng {active_deck.deck_order}",
                body=f"Phòng {live_room.room_code} đã chuyển sang quãng nghỉ đối chiếu. Vào xem kết quả và so sánh ngay.",
                notif_type="live_intermission",
                target_url=f"/live/{live_room.room_code}",
                user_id=m.user_id,
                guest_session_id=m.guest_session_id if not m.user_id else None,
            )
        broadcast_live_room_update(live_room, event_name="round_intermission")
        return True
    return False


def on_live_attempt_completed(attempt):
    if not attempt.share_group or attempt.share_group.group_type != "live_room" or not attempt.share_group.live_room_id:
        return
    live_room = db.session.get(LiveRoom, attempt.share_group.live_room_id)
    if not live_room:
        return
    active_deck = get_active_deck(live_room)
    if active_deck and active_deck.share_group_id == attempt.share_group_id:
        moved = check_round_auto_complete(live_room, active_deck)
        if not moved:
            broadcast_live_room_update(live_room, event_name="member_finished_round", actor_name=attempt.player_name_snapshot)


def host_force_intermission(live_room, user=None, guest=None):
    if not is_room_host(live_room, user=user, guest=guest):
        return False, "Chỉ chủ phòng mới có quyền chốt vòng."
    active_deck = get_active_deck(live_room)
    if not active_deck:
        return False, "Hiện không có vòng nào đang chạy."
    now = utcnow()
    active_deck.status = "COMPLETED"
    active_deck.completed_at = now
    live_room.status = "INTERMISSION"
    live_room.updated_at = now
    for m in live_room.members:
        m.is_ready = False
    db.session.commit()
    broadcast_live_room_update(live_room, event_name="round_intermission")
    return True, None


def host_finish_session(live_room, user=None, guest=None):
    if not is_room_host(live_room, user=user, guest=guest):
        return False, "Chỉ chủ phòng mới có quyền tổng kết buổi chơi."
    active_deck = get_active_deck(live_room)
    now = utcnow()
    if active_deck:
        active_deck.status = "COMPLETED"
        active_deck.completed_at = now
    live_room.status = "FINISHED"
    live_room.updated_at = now
    for m in live_room.members:
        m.is_ready = False
    db.session.commit()
    broadcast_live_room_update(live_room, event_name="session_finished")
    return True, None


def _build_session_grand_summary(live_room):
    completed_decks = [d for d in live_room.decks if d.status == "COMPLETED" and d.share_group_id]
    if not completed_decks:
        return None

    pair_totals = {}
    total_questions_played = 0
    rounds_summary = []

    for deck in completed_decks:
        room = deck.quiz_room
        total_questions_played += room.question_count
        room_qs = get_room_questions(room)
        atts = QuizAttempt.query.filter_by(share_group_id=deck.share_group_id, status="completed").all()
        ans_maps = {a.id: {x.question_id: x.option_index for x in a.answers} for a in atts}

        round_pairs = []
        for i in range(len(atts)):
            for j in range(i + 1, len(atts)):
                a1 = atts[i]
                a2 = atts[j]
                m = _calculate_raw_metrics(room_qs, ans_maps[a1.id], ans_maps[a2.id])
                id_1 = f"u:{a1.user_id}" if a1.user_id else f"g:{a1.guest_session_id or a1.id}"
                id_2 = f"u:{a2.user_id}" if a2.user_id else f"g:{a2.guest_session_id or a2.id}"
                if id_1 <= id_2:
                    key = (id_1, id_2)
                    n1, n2 = a1.player_name_snapshot, a2.player_name_snapshot
                else:
                    key = (id_2, id_1)
                    n1, n2 = a2.player_name_snapshot, a1.player_name_snapshot

                rec = pair_totals.setdefault(key, {"name_a": n1, "name_b": n2, "match_sum": 0, "overlap_sum": 0, "rounds": 0})
                rec["match_sum"] += m["match_count"]
                rec["overlap_sum"] += m["overlap_count"]
                rec["rounds"] += 1
                round_pairs.append(int(round(m["match_percent"])))

        avg_round_pct = round(sum(round_pairs) / len(round_pairs)) if round_pairs else 0
        rounds_summary.append(
            {
                "deck_order": deck.deck_order,
                "seed_code": room.seed_code,
                "proposed_by": deck.proposed_by_name,
                "question_count": room.question_count,
                "completed_players": len(atts),
                "avg_match_percent": avg_round_pct,
            }
        )

    leaderboard = []
    for rec in pair_totals.values():
        pct = round((rec["match_sum"] / rec["overlap_sum"]) * 100) if rec["overlap_sum"] else 0
        leaderboard.append(
            {
                "name_a": rec["name_a"],
                "name_b": rec["name_b"],
                "match_percent": pct,
                "match_count": rec["match_sum"],
                "overlap_count": rec["overlap_sum"],
                "rounds_together": rec["rounds"],
            }
        )
    leaderboard.sort(key=lambda x: (-x["match_percent"], -x["overlap_count"]))

    return {
        "completed_rounds": len(completed_decks),
        "total_questions_played": total_questions_played,
        "leaderboard": leaderboard,
        "rounds": rounds_summary,
    }


def build_live_room_state(live_room, viewer_user=None, viewer_guest=None):
    db.session.refresh(live_room)
    viewer_member = find_member(live_room, user=viewer_user, guest=viewer_guest)
    viewer_is_host = is_room_host(live_room, user=viewer_user, guest=viewer_guest)
    active_deck = get_active_deck(live_room)
    next_deck = get_next_queued_deck(live_room)
    last_completed = get_last_completed_deck(live_room)
    online_members = _get_online_members(live_room)
    online_ids = {m.id for m in online_members}

    members_payload = []
    completed_in_active = 0
    for m in live_room.members:
        is_host_m = (m.user_id and m.user_id == live_room.host_user_id) or (
            m.guest_session_id and not m.user_id and m.guest_session_id == live_room.host_guest_id
        )
        round_status = "waiting"
        if active_deck:
            att = _find_member_attempt_for_deck(active_deck, m)
            if att and att.status == "completed":
                round_status = "completed"
                completed_in_active += 1
            elif att:
                round_status = "in_progress"
        members_payload.append(
            {
                "id": m.id,
                "display_name": m.display_name,
                "is_online": m.id in online_ids,
                "is_ready": bool(m.is_ready),
                "is_host": bool(is_host_m),
                "is_me": bool(viewer_member and m.id == viewer_member.id),
                "round_status": round_status,
            }
        )

    decks_payload = []
    for d in live_room.decks:
        completed_cnt = (
            QuizAttempt.query.filter_by(share_group_id=d.share_group_id, status="completed").count()
            if d.share_group_id
            else 0
        )
        viewer_att = _find_member_attempt_for_deck(d, viewer_member) if viewer_member else None
        can_remove = d.status == "QUEUED" and (
            viewer_is_host
            or (viewer_user and d.proposed_by_user_id == viewer_user.id)
            or (viewer_guest and not viewer_user and d.proposed_by_guest_id == viewer_guest.id)
        )
        decks_payload.append(
            {
                "id": d.id,
                "deck_order": d.deck_order,
                "seed_code": d.quiz_room.seed_code if d.quiz_room else "",
                "question_count": d.quiz_room.question_count if d.quiz_room else 0,
                "proposed_by_name": d.proposed_by_name,
                "status": d.status,
                "group_code": d.share_group.group_code if d.share_group else "",
                "completed_count": completed_cnt,
                "viewer_attempt_uid": viewer_att.attempt_uid if viewer_att else "",
                "viewer_attempt_status": viewer_att.status if viewer_att else "",
                "can_remove": bool(can_remove),
            }
        )

    viewer_active_attempt = _find_member_attempt_for_deck(active_deck, viewer_member) if (active_deck and viewer_member) else None
    intermission_payload = None
    if last_completed and last_completed.share_group:
        viewer_last_att = _find_member_attempt_for_deck(last_completed, viewer_member, status="completed") if viewer_member else None
        g_stats = build_share_group_stats(last_completed.share_group, viewer_attempt=viewer_last_att)
        intermission_payload = {
            "deck_order": last_completed.deck_order,
            "seed_code": last_completed.quiz_room.seed_code if last_completed.quiz_room else "",
            "proposed_by_name": last_completed.proposed_by_name,
            "viewer_result_url": f"/result/{viewer_last_att.attempt_uid}" if viewer_last_att else "",
            "group_stats": g_stats,
        }

    ready_count = sum(1 for m in online_members if m.is_ready)

    return {
        "room_code": live_room.room_code,
        "title": live_room.title,
        "status": live_room.status,
        "current_deck_order": live_room.current_deck_order,
        "viewer_joined": viewer_member is not None,
        "viewer_is_host": viewer_is_host,
        "viewer_is_ready": bool(viewer_member.is_ready) if viewer_member else False,
        "online_count": len(online_members),
        "ready_count": ready_count,
        "members": members_payload,
        "decks": decks_payload,
        "active_round": {
            "deck_order": active_deck.deck_order,
            "seed_code": active_deck.quiz_room.seed_code,
            "question_count": active_deck.quiz_room.question_count,
            "proposed_by_name": active_deck.proposed_by_name,
            "completed_members": completed_in_active,
            "total_online": len(online_members),
            "viewer_status": viewer_active_attempt.status if viewer_active_attempt else "not_started",
            "viewer_attempt_uid": viewer_active_attempt.attempt_uid if viewer_active_attempt else "",
        }
        if active_deck
        else None,
        "next_queued_deck": {
            "deck_order": next_deck.deck_order,
            "seed_code": next_deck.quiz_room.seed_code,
            "question_count": next_deck.quiz_room.question_count,
            "proposed_by_name": next_deck.proposed_by_name,
        }
        if next_deck
        else None,
        "intermission": intermission_payload,
        "grand_summary": _build_session_grand_summary(live_room),
    }


def broadcast_live_room_update(live_room, event_name="state_changed", actor_name=""):
    socketio.emit(
        "live_room_event",
        {
            "room_code": live_room.room_code,
            "status": live_room.status,
            "event": event_name,
            "actor_name": actor_name,
        },
        to=f"live_room_{live_room.room_code}",
    )
