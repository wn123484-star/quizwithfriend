from flask import Blueprint, g, jsonify, request
from app.models.quiz import QuizAttempt
from app.models.schedule import RetakeSchedule
from app.services.drift_engine import compute_schedule_drift_report
from app.services.evaluation_service import (
    generate_enhanced_drift_evaluation,
    generate_enhanced_pair_evaluation,
)
from app.services.quiz_engine import build_pair_comparison_payload, is_attempt_owner
from app.utils.decorators import login_required

evaluations_bp = Blueprint("evaluations", __name__)


@evaluations_bp.route("/api/evaluations/pair/<attempt_uid>/<partner_uid>", methods=["POST"])
def api_evaluate_pair(attempt_uid, partner_uid):
    my_att = QuizAttempt.query.filter_by(attempt_uid=attempt_uid).first()
    partner_att = QuizAttempt.query.filter_by(attempt_uid=partner_uid).first()
    if not my_att or not partner_att:
        return jsonify({"ok": False, "error": "Không tìm thấy cặp đối chiếu."}), 404
    if not is_attempt_owner(my_att, user=g.current_user, guest=g.current_guest):
        return jsonify({"ok": False, "error": "Không có quyền truy cập."}), 403

    comparison = build_pair_comparison_payload(my_att, partner_att)
    if not comparison:
        return jsonify({"ok": False, "error": "Cả hai cần hoàn tất bài trước khi đánh giá."}), 400

    data = request.get_json(silent=True) or {}
    is_guest = g.current_user is None
    evaluation = generate_enhanced_pair_evaluation(
        comparison,
        is_guest=is_guest,
        force_refresh=bool(data.get("force_refresh", False)),
    )
    return jsonify({"ok": True, "evaluation": evaluation})


@evaluations_bp.route("/api/evaluations/drift/<schedule_uid>", methods=["POST"])
@login_required
def api_evaluate_drift(schedule_uid):
    schedule = RetakeSchedule.query.filter_by(schedule_uid=schedule_uid).first()
    if not schedule:
        return jsonify({"ok": False, "error": "Không tìm thấy lịch hẹn."}), 404
    if g.current_user.id not in (schedule.user_a_id, schedule.user_b_id):
        return jsonify({"ok": False, "error": "Không có quyền truy cập."}), 403

    report = compute_schedule_drift_report(schedule, g.current_user)
    if not report:
        return jsonify({"ok": False, "error": "Lịch hẹn chưa đủ dữ liệu đánh giá."}), 400

    data = request.get_json(silent=True) or {}
    evaluation = generate_enhanced_drift_evaluation(
        report,
        force_refresh=bool(data.get("force_refresh", False)),
    )
    return jsonify({"ok": True, "evaluation": evaluation})
