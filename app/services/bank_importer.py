import hashlib
import json
from pathlib import Path
from app.extensions import db
from app.models.bank import Category, ImportBatch, Question, QuestionOption, Tag
from app.utils.crypto import normalize_question_text, sha256_text, slugify_vi

DEFAULT_TAG_WEIGHTS = {
    "sau-sac": 1.5,
    "tranh-luan": 1.5,
    "bat-nhip": 1.0,
    "pha-bang": 0.7,
}


def compute_file_sha256(file_path):
    hasher = hashlib.sha256()
    with open(file_path, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            hasher.update(chunk)
    return hasher.hexdigest()


def parse_json_pack(raw_data):
    records = []
    if isinstance(raw_data, dict) and isinstance(raw_data.get("items"), list) and isinstance(raw_data.get("cats"), list):
        cats = raw_data.get("cats", [])
        tags_dict = raw_data.get("tags", []) if isinstance(raw_data.get("tags"), list) else []
        for idx, row in enumerate(raw_data["items"]):
            if not isinstance(row, list) or len(row) < 5:
                continue
            raw_id, cat_idx, tag_idxs, q_text, opts_raw = row[0], row[1], row[2], row[3], row[4]
            question_text = str(q_text or "").strip()
            options = [str(o or "").strip() for o in (opts_raw or []) if str(o or "").strip()]
            if not question_text or len(options) < 2:
                continue
            category_name = "Tổng hợp"
            if isinstance(cat_idx, int) and 0 <= cat_idx < len(cats):
                category_name = str(cats[cat_idx] or "").strip() or "Tổng hợp"
            tag_names = []
            if isinstance(tag_idxs, list):
                for ti in tag_idxs:
                    if isinstance(ti, int) and 0 <= ti < len(tags_dict):
                        t_name = str(tags_dict[ti] or "").strip()
                        if t_name:
                            tag_names.append(t_name)
            source_id = str(raw_id).strip() if raw_id is not None and str(raw_id).strip() != "" else str(idx + 1)
            records.append(
                {
                    "source_id": source_id,
                    "category": category_name,
                    "tags": tag_names,
                    "question": question_text,
                    "options": options,
                }
            )
        return records

    items = []
    if isinstance(raw_data, list):
        items = raw_data
    elif isinstance(raw_data, dict) and isinstance(raw_data.get("questions"), list):
        items = raw_data["questions"]

    for idx, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        question_text = str(item.get("question") or item.get("q") or item.get("text") or "").strip()
        opts_raw = item.get("options") or item.get("o") or item.get("choices") or []
        options = [str(o or "").strip() for o in opts_raw if str(o or "").strip()]
        if not question_text or len(options) < 2:
            continue
        category_name = str(item.get("category") or item.get("c") or item.get("topic") or "Tổng hợp").strip() or "Tổng hợp"
        raw_tags = item.get("tags") or item.get("t") or []
        tag_names = [str(t or "").strip() for t in raw_tags if str(t or "").strip()] if isinstance(raw_tags, list) else []
        raw_id = item.get("id") if item.get("id") is not None else item.get("i")
        source_id = str(raw_id).strip() if raw_id is not None and str(raw_id).strip() != "" else str(idx + 1)
        records.append(
            {
                "source_id": source_id,
                "category": category_name,
                "tags": tag_names,
                "question": question_text,
                "options": options,
            }
        )
    return records


def _get_or_create_category(cat_cache, name):
    if name in cat_cache:
        return cat_cache[name]
    existing = Category.query.filter_by(name=name).first()
    if existing:
        cat_cache[name] = existing
        return existing
    base_slug = slugify_vi(name)
    slug = base_slug
    counter = 1
    while Category.query.filter_by(slug=slug).first() is not None:
        counter += 1
        slug = f"{base_slug}-{counter}"
    cat = Category(name=name, slug=slug, weight=1.0, display_order=len(cat_cache) + 1)
    db.session.add(cat)
    db.session.flush()
    cat_cache[name] = cat
    return cat


def _get_or_create_tag(tag_cache, name):
    if name in tag_cache:
        return tag_cache[name]
    existing = Tag.query.filter_by(name=name).first()
    if existing:
        tag_cache[name] = existing
        return existing
    base_slug = slugify_vi(name)
    slug = base_slug
    counter = 1
    while Tag.query.filter_by(slug=slug).first() is not None:
        counter += 1
        slug = f"{base_slug}-{counter}"
    weight = DEFAULT_TAG_WEIGHTS.get(base_slug, 1.0)
    tag = Tag(name=name, slug=slug, weight=weight)
    db.session.add(tag)
    db.session.flush()
    tag_cache[name] = tag
    return tag


def import_json_file(file_path, force=False):
    path = Path(file_path)
    pack_code = slugify_vi(path.stem)
    filename = path.name
    file_sha = compute_file_sha256(path)

    if not force:
        already = ImportBatch.query.filter_by(
            pack_code=pack_code,
            file_sha256=file_sha,
            status="success",
        ).first()
        if already:
            return {
                "pack_code": pack_code,
                "filename": filename,
                "skipped": True,
                "inserted": 0,
                "updated": 0,
                "deactivated": 0,
                "warnings": already.duplicate_text_warnings,
            }

    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            raw_data = json.load(f)
    except Exception as exc:
        batch = ImportBatch(
            pack_code=pack_code,
            filename=filename,
            file_sha256=file_sha,
            status="failed",
            error_message=str(exc),
        )
        db.session.add(batch)
        db.session.commit()
        return {
            "pack_code": pack_code,
            "filename": filename,
            "skipped": False,
            "error": str(exc),
        }

    records = parse_json_pack(raw_data)
    cat_cache = {c.name: c for c in Category.query.all()}
    tag_cache = {t.name: t for t in Tag.query.all()}

    existing_pack_questions = {
        q.external_uid: q
        for q in Question.query.filter_by(pack_code=pack_code).all()
    }
    other_pack_hashes = {
        row[0]: row[1]
        for row in db.session.query(Question.question_hash, Question.external_uid)
        .filter(Question.pack_code != pack_code, Question.is_active.is_(True))
        .all()
    }

    inserted = 0
    updated = 0
    seen_uids = set()
    warning_notes = []

    for rec in records:
        external_uid = f"{pack_code}:{rec['source_id']}"
        seen_uids.add(external_uid)
        q_hash = sha256_text(normalize_question_text(rec["question"]))

        if q_hash in other_pack_hashes and len(warning_notes) < 50:
            warning_notes.append(
                {
                    "external_uid": external_uid,
                    "matches_existing_uid": other_pack_hashes[q_hash],
                    "preview": rec["question"][:90],
                }
            )

        category = _get_or_create_category(cat_cache, rec["category"])
        tags = [_get_or_create_tag(tag_cache, t_name) for t_name in rec["tags"]]

        existing_q = existing_pack_questions.get(external_uid)
        if existing_q is None:
            q_obj = Question(
                pack_code=pack_code,
                source_id=rec["source_id"],
                external_uid=external_uid,
                category_id=category.id,
                question_text=rec["question"],
                question_hash=q_hash,
                is_active=True,
            )
            q_obj.tags = tags
            for opt_idx, opt_text in enumerate(rec["options"]):
                q_obj.options.append(QuestionOption(option_index=opt_idx, option_text=opt_text))
            db.session.add(q_obj)
            inserted += 1
        else:
            changed = False
            if existing_q.category_id != category.id:
                existing_q.category_id = category.id
                changed = True
            if existing_q.question_text != rec["question"]:
                existing_q.question_text = rec["question"]
                existing_q.question_hash = q_hash
                changed = True
            if not existing_q.is_active:
                existing_q.is_active = True
                changed = True
            current_opts = [o.option_text for o in existing_q.options]
            if current_opts != rec["options"]:
                existing_q.options.clear()
                db.session.flush()
                for opt_idx, opt_text in enumerate(rec["options"]):
                    existing_q.options.append(QuestionOption(option_index=opt_idx, option_text=opt_text))
                changed = True
            current_tag_ids = sorted(t.id for t in existing_q.tags)
            new_tag_ids = sorted(t.id for t in tags)
            if current_tag_ids != new_tag_ids:
                existing_q.tags = tags
                changed = True
            if changed:
                updated += 1

    deactivated = 0
    for uid, q_obj in existing_pack_questions.items():
        if uid not in seen_uids and q_obj.is_active:
            q_obj.is_active = False
            deactivated += 1

    batch = ImportBatch(
        pack_code=pack_code,
        filename=filename,
        file_sha256=file_sha,
        total_rows=len(records),
        inserted_count=inserted,
        updated_count=updated,
        deactivated_count=deactivated,
        duplicate_text_warnings=len(warning_notes),
        warning_notes_json=json.dumps(warning_notes, ensure_ascii=False) if warning_notes else None,
        status="success",
    )
    db.session.add(batch)
    db.session.commit()

    return {
        "pack_code": pack_code,
        "filename": filename,
        "skipped": False,
        "total": len(records),
        "inserted": inserted,
        "updated": updated,
        "deactivated": deactivated,
        "warnings": len(warning_notes),
    }


def sync_question_banks_dir(directory_path, force=False):
    base_dir = Path(directory_path)
    if not base_dir.exists():
        base_dir.mkdir(parents=True, exist_ok=True)
        return []
    json_files = sorted(
        [p for p in base_dir.iterdir() if p.is_file() and p.suffix.lower() == ".json"],
        key=lambda p: p.name.lower(),
    )
    results = []
    for jf in json_files:
        results.append(import_json_file(jf, force=force))
    return results
