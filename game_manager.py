"""Shared game management service used by every cognitive activity.

This is deliberately **not** a new agent.  Existing agents remain the
intelligence layer (adaptive difficulty and per-game parameters); this module is
the shared management layer for question selection, repetition prevention and
persistence.  It is used by all four games so no per-game history system exists.
"""

import json
from datetime import datetime, timedelta
from typing import Dict, List, Tuple

import games
import question_bank as bank
from activity_i18n import localize_activity
from agents import AGENTS
from models import all, one, run


def _settings(pid: int) -> Dict:
    row = one('SELECT * FROM patient_content_settings WHERE patient_id=%s', (pid,))
    if row:
        return row
    run('INSERT IGNORE INTO patient_content_settings(patient_id) VALUES(%s)', (pid,))
    return one('SELECT * FROM patient_content_settings WHERE patient_id=%s', (pid,))


def set_settings(pid: int, data: Dict) -> Dict:
    cur = _settings(pid)
    reuse = bool(data.get('reuse_enabled', cur['reuse_enabled']))
    cooldown = max(1, min(365, int(data.get('cooldown_days', cur['cooldown_days']))))
    window = max(1, min(50, int(data.get('recent_window', cur['recent_window']))))
    categories = str(data.get('preferred_categories', cur['preferred_categories'] or '') or '')[:500]
    run('''UPDATE patient_content_settings SET reuse_enabled=%s,cooldown_days=%s,recent_window=%s,
           preferred_categories=%s WHERE patient_id=%s''',
        (int(reuse), cooldown, window, categories, pid))
    return _settings(pid)


def history(pid: int, limit: int = 200) -> List[Dict]:
    return all('''SELECT h.*,g.game_name FROM patient_question_history h
                  JOIN games g ON g.id=h.game_id WHERE h.patient_id=%s
                  ORDER BY h.presented_at DESC,h.id DESC LIMIT %s''', (pid, limit))


def _recent(pid: int, window: int) -> List[Dict]:
    return all('''SELECT question_id,fingerprint,pattern_id,game_id,presented_at,status
                  FROM patient_question_history WHERE patient_id=%s
                  ORDER BY presented_at DESC,id DESC LIMIT %s''', (pid, window * 8))


def _difficulty_of(q: Dict) -> str:
    return bank.difficulty_for(q['game_key'], len(q['item_ids']))


def _age_days(row: Dict) -> float:
    when = row.get('presented_at')
    if not when:
        return 9999
    return (datetime.utcnow() - when).total_seconds() / 86400.0


def select(pid: int, game_key: str, level: str, language: str) -> Tuple[Dict, int, bool]:
    """Choose a fresh question, record its presentation and build the payload.

    Returns ``(payload, history_id, needs_new_content)``.  The last flag tells
    the UI that the finite bank is exhausted and a different activity or new
    content is advisable — it is never silently ignored.
    """
    cfg = _settings(pid)
    window = int(cfg['recent_window'])
    recent = _recent(pid, window)
    recent_ids = {r['question_id'] for r in recent[:window]}
    recent_fps = {r['fingerprint'] for r in recent[:window] if r.get('fingerprint')}
    seen_ids = {r['question_id'] for r in recent}
    seen_fps = {r['fingerprint'] for r in recent if r.get('fingerprint')}

    # Pattern diversity: avoid repeating the same task shape back-to-back.
    game_patterns = []
    for r in recent:
        if r['game_id'] == _game_id(game_key) and r['pattern_id'] not in game_patterns:
            game_patterns.append(r['pattern_id'])
        if len(game_patterns) >= 2:
            break

    preferred = [x.strip() for x in (cfg.get('preferred_categories') or '').split(',') if x.strip()]
    eligible = bank.for_game(game_key)
    if not eligible:
        raise ValueError(f'No content available for activity: {game_key}')

    def rank(q):
        fp = bank.fingerprint(q)
        score = 0
        if q['category'] in preferred:
            score -= 2
        if abs({'Easy': 0, 'Medium': 1, 'Hard': 2}[_difficulty_of(q)] -
               {'Easy': 0, 'Medium': 1, 'Hard': 2}[level]) <= 1:
            score -= 1
        return score, fp

    fresh = [q for q in eligible
             if q['question_id'] not in seen_ids
             and bank.fingerprint(q) not in recent_fps]
    if fresh:
        # Prefer a new task pattern; fall back only if every pattern is used.
        novel = [q for q in fresh if q['pattern_id'] not in game_patterns]
        pool = novel or fresh
        pool.sort(key=lambda q: rank(q)[0])
        chosen = pool[0]
        needs_content = False
    else:
        # No fresh content.  Reuse is only allowed with caregiver consent and a
        # cooldown; otherwise pick the least recently shown item and flag it.
        reuse_ok = bool(cfg['reuse_enabled'])
        cooldown = int(cfg['cooldown_days'])
        allowed = []
        for q in eligible:
            fp = bank.fingerprint(q)
            rows = [r for r in recent if r['fingerprint'] == fp or r['question_id'] == q['question_id']]
            age = min((_age_days(r) for r in rows), default=9999)
            if reuse_ok and age >= cooldown and fp not in recent_fps:
                allowed.append((age, q))
        if allowed:
            allowed.sort(key=lambda x: -x[0])
            chosen = allowed[0][1]
            needs_content = False
        else:
            oldest = None
            for q in eligible:
                fp = bank.fingerprint(q)
                rows = [r for r in recent if r['fingerprint'] == fp]
                age = min((_age_days(r) for r in rows), default=9999)
                if oldest is None or age > oldest[0]:
                    oldest = (age, q)
            chosen = oldest[1]
            needs_content = True

    params = AGENTS[game_key].parameters(level)
    payload = games.make_from_question(chosen, params)
    payload = localize_activity(payload, language)
    payload['prompt'] = bank.prompt(chosen['pattern_id'], language)
    payload['question_id'] = chosen['question_id']
    payload['pattern_id'] = chosen['pattern_id']
    payload['category'] = chosen['category']
    payload['question_text'] = chosen['question_text']
    payload['difficulty'] = _difficulty_of(chosen)
    payload['needs_new_content'] = needs_content

    hid = run('''INSERT INTO patient_question_history
                 (patient_id,game_id,question_id,question_ref,image_ref,answer_options_json,
                  pattern_id,category,difficulty,fingerprint,status,presented_at)
                 VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,'presented',NOW())''',
              (pid, _game_id(game_key), chosen['question_id'], chosen['question_text'],
               chosen['image_ref'], json.dumps(chosen['answer_options']), chosen['pattern_id'],
               chosen['category'], _difficulty_of(chosen), bank.fingerprint(chosen)))
    return payload, hid, needs_content


def mark(pid: int, history_id: int, status: str, attempts: int = 0,
         completed: bool = False, session_id: int = 0) -> None:
    """Record completion or skipping of a presented question."""
    if status not in ('presented', 'completed', 'skipped'):
        raise ValueError('Invalid question status')
    run('''UPDATE patient_question_history SET status=%s,attempts=%s,completed=%s,session_id=%s
           WHERE id=%s AND patient_id=%s''',
        (status, max(0, int(attempts)), int(bool(completed)), max(0, int(session_id)), history_id, pid))


def mark_batch(pid: int, history_ids: List[int], status: str, session_id: int = 0) -> None:
    for hid in history_ids:
        mark(pid, hid, status, 0, status == 'completed', session_id)


def link_session(pid: int, session_id: int, history_ids: List[int]) -> None:
    for hid in history_ids:
        run('UPDATE patient_question_history SET session_id=%s WHERE id=%s AND patient_id=%s',
            (session_id, hid, pid))


def _game_id(game_key: str) -> int:
    row = one('SELECT id FROM games WHERE game_key=%s', (game_key,))
    if not row:
        raise ValueError(f'Unknown activity: {game_key}')
    return row['id']


def content_summary(pid: int) -> Dict:
    """Caregiver-facing, non-technical content overview."""
    cfg = _settings(pid)
    rows = history(pid, 200)
    totals: Dict[str, int] = {}
    categories: Dict[str, int] = {}
    levels: Dict[str, int] = {}
    for r in rows:
        totals[r['game_name']] = totals.get(r['game_name'], 0) + 1
        categories[r['category']] = categories.get(r['category'], 0) + 1
        levels[r['difficulty']] = levels.get(r['difficulty'], 0) + 1
    skipped = sum(1 for r in rows if r['status'] == 'skipped')
    completed = sum(1 for r in rows if r['status'] == 'completed')
    return {
        'recent_games': [{'game': k, 'count': v} for k, v in sorted(totals.items())],
        'recent_questions': [
            {
                'question_id': r['question_id'],
                'game': r['game_name'],
                'category': r['category'],
                'pattern_id': r['pattern_id'],
                'difficulty': r['difficulty'],
                'status': r['status'],
                'presented_at': r['presented_at'].isoformat(sep=' ', timespec='seconds') if r['presented_at'] else None,
            } for r in rows[:12]
        ],
        'categories_explored': [{'category': k, 'count': v} for k, v in sorted(categories.items())],
        'difficulty_levels': levels,
        'content_availability': bank.availability(),
        'repetition_prevention': {
            'enabled': True,
            'recent_window': int(cfg['recent_window']),
            'reuse_enabled': bool(cfg['reuse_enabled']),
            'cooldown_days': int(cfg['cooldown_days']),
            'tracked_presentations': len(rows),
            'completed': completed,
            'skipped': skipped,
            'unique_questions_seen': len({r['question_id'] for r in rows}),
        },
        'settings': {
            'reuse_enabled': bool(cfg['reuse_enabled']),
            'cooldown_days': int(cfg['cooldown_days']),
            'recent_window': int(cfg['recent_window']),
            'preferred_categories': cfg['preferred_categories'] or '',
        },
    }


def refresh_library() -> Dict:
    """Rebuild the persisted question registry from the local bank (caregiver control)."""
    for q in bank.QUESTIONS:
        gid = _game_id(q['game_key'])
        run('''INSERT INTO content_questions
               (question_id,game_id,game_key,category,question_type,pattern_id,cognitive_skill,
                hint,content_fingerprint,difficulty,active)
               VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,TRUE)
               ON DUPLICATE KEY UPDATE category=VALUES(category),pattern_id=VALUES(pattern_id),
                 cognitive_skill=VALUES(cognitive_skill),hint=VALUES(hint),
                 content_fingerprint=VALUES(content_fingerprint),difficulty=VALUES(difficulty),active=TRUE''',
            (q['question_id'], gid, q['game_key'], q['category'], q['question_type'],
             q['pattern_id'], q['cognitive_skill'], q['hint'], bank.fingerprint(q), _difficulty_of(q)))
    return bank.availability()
