"""Deterministic, fully local two-person annual statistics and chat portraits."""
from __future__ import annotations

from collections import Counter
from datetime import datetime
from itertools import combinations
import re
from statistics import median
import time

from ..ingest.napcat import NativeParser
from .history import TZ

SUMMARY_VERSION = 2
REPLY_WINDOW_SECONDS = 30 * 60
NEW_CONVERSATION_SECONDS = 6 * 3600
NIGHT_HOURS = frozenset(range(6))
WEEKDAY_NAMES = ('周一', '周二', '周三', '周四', '周五', '周六', '周日')
TOPIC_RULES = (
    ('games', '游戏与娱乐', ('游戏', '原神', '崩铁', '星穹', '抽卡', '保底', '副本', '深渊', '王者', '排位', '皮肤', '关卡', '大佬', '授权', '联机', '抽')),
    ('daily', '生活与日常', ('今天', '昨天', '明天', '生活', '回家', '宿舍', '上班', '下班', '睡觉', '起床', '晚安', '早安', '出门', '聊天', '朋友')),
    ('feelings', '心情与感受', ('喜欢', '开心', '难过', '焦虑', '烦', '累', '感觉', '心情', '希望', '谢谢', '抱歉', '笑死', '哈哈', '想要', '想你')),
    ('work', '学习与工作', ('学习', '作业', '考试', '课程', '上课', '老师', '工作', '项目', '加班', '会议', '论文', '复习', '面试', '代码', 'bug')),
    ('culture', '动漫影视与音乐', ('动漫', '动画', '漫画', '电影', '电视', '综艺', '小说', '追番', '角色', '音乐', '歌曲', '视频', 'b站', '哔哩', '剧情')),
    ('food', '美食与饮品', ('吃饭', '火锅', '奶茶', '咖啡', '外卖', '零食', '水果', '好吃', '饿', '餐厅', '早餐', '午饭', '晚饭', '吃')),
    ('travel', '出行与计划', ('出门', '旅游', '旅行', '车票', '火车', '飞机', '地铁', '公交', '打车', '见面', '约会', '计划', '周末', '去哪')),
    ('tech', '科技与数码', ('手机', '电脑', '平板', '软件', '系统', '网络', '屏幕', '键盘', '鼠标', 'AI', '模型', '更新', '下载', '程序')),
)


def _dt(message):
    return datetime.fromtimestamp(message.timestamp_ms / 1000, TZ)


def _date(message):
    return _dt(message).date()


def _moment(message, self_uin, self_name, friend_name):
    kind = message.kind.value
    labels = {'image': '[图片]', 'sticker': '[表情]', 'face': '[表情]', 'video': '[视频]',
              'audio': '[语音]', 'file': '[文件]', 'forward': '[聊天记录]', 'card': message.card_title or '[卡片]'}
    text = message.text.strip() or labels.get(kind, '[消息]')
    return {
        'messageId': message.message_id,
        'timestamp': message.timestamp_ms // 1000,
        'date': _date(message).isoformat(),
        'time': _dt(message).strftime('%H:%M'),
        'text': text[:300],
        'charCount': message.char_count,
        'sender': 'self' if message.sender.uin == self_uin else 'friend',
        'senderName': self_name if message.sender.uin == self_uin else friend_name,
    }


def _longest_streak(days):
    longest = current = 0
    previous = None
    best_end = start = end = None
    current_start = None
    for day in sorted(days):
        if previous is not None and (day - previous).days == 1:
            current += 1
        else:
            current = 1
            current_start = day
        if current > longest:
            longest, start, end = current, current_start, day
        previous = day
    return {'days': longest, 'start': start.isoformat() if start else None, 'end': end.isoformat() if end else None}


def _words(messages, word_cutter):
    from ..measure.toolkit.segment import is_emoji_char, is_junk_token
    words = Counter()
    emojis = Counter()
    for message in messages:
        text = message.text.strip()
        if not text:
            continue
        emojis.update(char for char in text if is_emoji_char(char))
        for token in word_cutter(text):
            token = token.strip()
            if len(token) >= 2 and not is_junk_token(token) and not re.fullmatch(r'\d+', token):
                words[token] += 1
    return words, emojis


def _is_question(text):
    stripped = text.strip()
    return bool(re.search(r'[?？]|^(?:为什么|怎么|什么|哪|谁|吗|呢)|(?:吗|呢|么|什么|怎么|怎么办|好不好|行不行)$', stripped))


def _reply_stats(messages, self_uin):
    turns = 0
    replies = 0
    previous = None
    for message in messages:
        if previous is not None and previous.sender.uin != message.sender.uin:
            turns += 1
            elapsed = (message.timestamp_ms - previous.timestamp_ms) // 1000
            if 0 <= elapsed <= REPLY_WINDOW_SECONDS:
                replies += 1
        previous = message
    return turns, replies


def _word_rows(messages, self_messages, friend_messages, self_uin, self_name, friend_name, cutter):
    words, emojis = _words(messages, cutter)
    self_words, self_emojis = _words(self_messages, cutter)
    friend_words, friend_emojis = _words(friend_messages, cutter)
    top = words.most_common(36)
    samples = {word: [] for word, _ in top}
    for message in messages:
        text = message.text.strip()
        if not text:
            continue
        for word, _ in top:
            found = samples[word]
            if not found and word.casefold() in text.casefold():
                found.append(_moment(message, self_uin, self_name, friend_name))
    rows = [{'text': word, 'count': count, 'self': self_words[word], 'friend': friend_words[word],
             'samples': samples[word]} for word, count in top]
    return rows, emojis, self_words, friend_words, self_emojis, friend_emojis


def _personality(who, rows, all_messages, self_uin):
    own = [m for m in all_messages if ('self' if m.sender.uin == self_uin else 'friend') == who]
    other_initiations = rows[1 - ('self', 'friend').index(who)]['initiations']
    person = next(row for row in rows if row['id'] == who)
    lengths = [m.char_count for m in own if m.text.strip()]
    average = sum(lengths) / len(lengths) if lengths else 0
    questions = sum(1 for m in own if _is_question(m.text))
    expressive = sum(1 for m in own if (m.faces or m.market_faces or m.sticker_count
                                       or re.search(r'哈哈|笑死|！|!|～|~', m.text)))
    night_share = person['nightMessages'] / len(own) * 100 if own else 0
    question_rate = questions / len(own) * 100 if own else 0
    expressive_rate = expressive / len(own) * 100 if own else 0
    if person['initiations'] >= max(3, other_initiations * 1.2):
        social = '主动开场者'
        social_text = '更常把一段新对话打开，让聊天有下一次开始。'
    elif person['replies'] >= 8 and person['medianReplySeconds'] is not None:
        social = '认真接话者'
        social_text = '在一来一往里留下了持续回应，对话很少只是单向输出。'
    else:
        social = '自然往来型'
        social_text = '开场和接话没有明显偏向，更像顺着当下的话题自然交流。'
    if average >= 28:
        style, style_text = '细节叙述派', '较长消息占比更突出，倾向于把事情和想法说完整。'
    elif average and average <= 9:
        style, style_text = '轻量短句派', '常用短句推进对话，表达直接，节奏轻快。'
    else:
        style, style_text = '长短自如派', '短句与完整叙述交替出现，表达长度比较灵活。'
    if night_share >= 22:
        rhythm, rhythm_text = '深夜聊天搭子', '深夜消息形成了明显存在感。'
    elif night_share <= 6:
        rhythm, rhythm_text = '日间在线派', '聊天主要集中在非深夜时段。'
    else:
        rhythm, rhythm_text = '昼夜都有回应', '白天和深夜都留下过互动。'
    expression = '情绪外显派' if expressive_rate >= 24 else '文字克制派'
    expression_text = '表情、语气符号或笑声让情绪更容易被看见。' if expressive_rate >= 24 else '更多依靠文字本身传达意思，外在语气符号相对少。'
    curiosity = '好奇提问派' if question_rate >= 9 else '分享陈述派'
    curiosity_text = '提问是推进话题的重要方式。' if question_rate >= 9 else '更多用分享和陈述推进话题，提问相对少。'
    traits = [
        {'label': social, 'text': social_text, 'evidence': f'发起新对话 {person["initiations"]} 次 · 30 分钟内接话 {person["replies"]} 次'},
        {'label': style, 'text': style_text, 'evidence': f'有文本消息平均 {average:.1f} 字 · 50 字以上 {sum(n >= 50 for n in lengths)} 条'},
        {'label': rhythm, 'text': rhythm_text, 'evidence': f'00:00–05:59 消息 {person["nightMessages"]} 条 · 占本人 {night_share:.1f}%'},
        {'label': expression, 'text': expression_text, 'evidence': f'表情或明显语气消息约 {expressive} 条 · 占本人 {expressive_rate:.1f}%'},
        {'label': curiosity, 'text': curiosity_text, 'evidence': f'疑问表达 {questions} 条 · 占本人 {question_rate:.1f}%'},
    ]
    return {
        'id': who, 'name': person['name'], 'headline': f'{social} · {style}',
        'summary': f'从本年度的消息长度、开场、接话、作息和表达方式，看见{person["name"]}在聊天里的五个侧面。',
        'traits': traits,
        'metrics': {'averageLength': round(average, 1), 'longMessages': sum(n >= 50 for n in lengths),
                    'shortMessageShare': round(sum(n <= 5 for n in lengths) / len(lengths) * 100, 1) if lengths else 0,
                    'questionRate': round(question_rate, 1), 'expressiveRate': round(expressive_rate, 1),
                    'nightShare': round(night_share, 1)},
    }


def _stages(messages, self_uin, cutter):
    months = sorted({m.month for m in map(_dt, messages)})
    if not months:
        return []
    count = min(4, len(months))
    base, extra = divmod(len(months), count)
    groups = []
    cursor = 0
    for index in range(count):
        size = base + (1 if index < extra else 0)
        groups.append(months[cursor:cursor + size])
        cursor += size
    result = []
    previous_average = None
    for index, group in enumerate(groups):
        own = [m for m in messages if _dt(m).month in group]
        turns, replies = _reply_stats(own, self_uin)
        words, _ = _words(own, cutter)
        average = len(own) / len(group)
        if index == 0:
            trend = '记录起点'
        elif previous_average and average >= previous_average * 1.18:
            trend = '互动升温'
        elif previous_average and average <= previous_average * .78:
            trend = '节奏放缓'
        elif average >= 100:
            trend = '高频往来'
        else:
            trend = '平稳相处'
        label = f'{group[0]} 月' if len(group) == 1 else f'{group[0]}–{group[-1]} 月'
        top_words = [word for word, _ in words.most_common(3)]
        result.append({'index': index + 1, 'label': label, 'months': group, 'messages': len(own),
                       'chatDays': len({_date(m) for m in own}), 'turns': turns, 'replies': replies,
                       'replyRate': round(replies / turns * 100, 1) if turns else 0,
                       'trend': trend, 'topWords': top_words,
                       'text': f'{label}留下 {len(own):,} 条消息、{len({_date(m) for m in own})} 个聊天日；这一阶段的互动状态为“{trend}”。'})
        previous_average = average
    return result


def _topics(messages, self_uin, self_name, friend_name, top_words):
    buckets = {key: [] for key, _, _ in TOPIC_RULES}
    buckets['sharing'] = []
    for message in messages:
        text = message.text.casefold()
        for key, _, keywords in TOPIC_RULES:
            if any(word.casefold() in text for word in keywords):
                buckets[key].append(message)
        if message.has_link or message.kind.value in ('card', 'forward'):
            buckets['sharing'].append(message)
    rules = (*TOPIC_RULES, ('sharing', '链接与内容分享', ('链接', '分享', '视频')))
    total = len(messages)
    rows = []
    for key, name, keywords in rules:
        own = buckets[key]
        if not own:
            continue
        monthly = Counter(_dt(m).month for m in own)
        keyword_counts = [{'text': word, 'count': sum(1 for m in own if word.casefold() in m.text.casefold())}
                          for word in keywords]
        keyword_counts = sorted((row for row in keyword_counts if row['count']), key=lambda row: (-row['count'], row['text']))[:5]
        candidates = sorted((m for m in own if m.text.strip()), key=lambda m: (-m.char_count, m.timestamp_ms))
        samples = []
        seen = set()
        for message in candidates:
            if message.text in seen:
                continue
            seen.add(message.text)
            samples.append(_moment(message, self_uin, self_name, friend_name))
            if len(samples) == 2:
                break
        rows.append({'id': key, 'name': name, 'count': len(own), 'share': round(len(own) / total * 100, 1) if total else 0,
                     'self': sum(m.sender.uin == self_uin for m in own), 'friend': sum(m.sender.uin != self_uin for m in own),
                     'months': len(monthly), 'peakMonth': max(monthly, key=monthly.get), 'peakCount': max(monthly.values()),
                     'monthly': [{'month': month, 'count': monthly[month]} for month in range(1, 13)],
                     'keywords': keyword_counts, 'samples': samples})
    rows.sort(key=lambda row: (-row['count'], row['name']))
    if len(rows) < 3:
        existing = {word['text'] for row in rows for word in row['keywords']}
        for word in top_words:
            if len(rows) >= 3 or word['text'] in existing or not word['samples']:
                continue
            rows.append({'id': f'word-{word["text"]}', 'name': f'「{word["text"]}」相关内容', 'count': word['count'],
                         'share': round(word['count'] / total * 100, 1) if total else 0,
                         'self': word['self'], 'friend': word['friend'], 'months': 1, 'peakMonth': _dt(next(m for m in messages if m.message_id == word['samples'][0]['messageId'])).month,
                         'peakCount': word['count'], 'monthly': [], 'keywords': [{'text': word['text'], 'count': word['count']}],
                         'samples': word['samples']})
    timeline = []
    for month in range(1, 13):
        candidates = [(row['name'], next((x['count'] for x in row['monthly'] if x['month'] == month), 0)) for row in rows]
        name, count = max(candidates, key=lambda item: item[1], default=('暂无', 0))
        timeline.append({'month': month, 'name': name if count else '没有已归类话题', 'count': count})
    return rows, timeline


def _sessions(messages, self_uin, self_name, friend_name):
    groups = []
    current = []
    previous = None
    for message in messages:
        if previous is not None and message.timestamp_ms - previous.timestamp_ms > NEW_CONVERSATION_SECONDS * 1000:
            groups.append(current)
            current = []
        current.append(message)
        previous = message
    if current:
        groups.append(current)
    if not groups:
        return None
    longest = max(groups, key=lambda rows: (len(rows), rows[-1].timestamp_ms - rows[0].timestamp_ms))
    turns, replies = _reply_stats(longest, self_uin)
    samples = [_moment(m, self_uin, self_name, friend_name) for m in longest if m.text.strip()][:4]
    return {'start': _dt(longest[0]).isoformat(), 'end': _dt(longest[-1]).isoformat(),
            'date': _date(longest[0]).isoformat(), 'messages': len(longest),
            'durationMinutes': round((longest[-1].timestamp_ms - longest[0].timestamp_ms) / 60000),
            'turns': turns, 'replies': replies, 'samples': samples}


def _nudges(normalized, state, self_uin, self_name, friend_name):
    friend_uid = state.get('friend_uid')
    events = []
    counts = Counter()
    verbs = Counter()
    for message in normalized:
        action = message.interact
        if not action:
            continue
        if action.from_uid == friend_uid:
            who = 'friend'
        elif action.to_uid == friend_uid:
            who = 'self'
        elif action.from_name == friend_name:
            who = 'friend'
        else:
            who = 'self'
        counts[who] += 1
        verbs[action.verb] += 1
        events.append({'date': _date(message).isoformat(), 'timestamp': message.timestamp_ms // 1000,
                       'sender': who, 'senderName': self_name if who == 'self' else friend_name,
                       'targetName': friend_name if who == 'self' else self_name,
                       'verb': action.verb, 'tail': action.tail})
    events.sort(key=lambda row: row['timestamp'])
    return {'total': len(events), 'self': counts['self'], 'friend': counts['friend'],
            'verbs': [{'text': verb, 'count': count} for verb, count in verbs.most_common(8)],
            'events': events[-8:]}


def build_summary(raws, state, *, word_cutter=None):
    """Build a JSON-safe report with local evidence and no real-world diagnosis."""
    parser = NativeParser(raws)
    normalized = [parser.normalize(raw, index) for index, raw in enumerate(raws)]
    messages = [message for message in normalized if not message.is_system]
    system_count = len(normalized) - len(messages)
    self_uin = str(state['account'])
    self_name = state.get('self_name') or '我'
    friend_name = state.get('friend_name') or state.get('friend_uin') or '好友'
    names = {'self': self_name, 'friend': friend_name}
    self_messages = [m for m in messages if m.sender.uin == self_uin]
    friend_messages = [m for m in messages if m.sender.uin != self_uin]
    if word_cutter is None:
        from ..measure.toolkit.segment import Segmenter, load_stopwords
        word_cutter = Segmenter(stopwords=set(load_stopwords())).cut_filtered

    counts = Counter({'self': len(self_messages), 'friend': len(friend_messages)})
    monthly = [Counter() for _ in range(12)]
    hourly = [Counter() for _ in range(24)]
    weekdays = [Counter() for _ in range(7)]
    weekday_dates = [set() for _ in range(7)]
    days = Counter()
    day_participants = {}
    replies = Counter()
    response_times = {'self': [], 'friend': []}
    turns = 0
    initiations = Counter()
    previous = None
    repeated = Counter()
    faces = {'self': Counter(), 'friend': Counter()}
    market_faces = {'self': Counter(), 'friend': Counter()}
    types = Counter()
    person_types = {'self': Counter(), 'friend': Counter()}
    links = 0

    for message in messages:
        who = 'self' if message.sender.uin == self_uin else 'friend'
        dt = _dt(message)
        day = dt.date()
        monthly[dt.month - 1][who] += 1
        hourly[dt.hour][who] += 1
        weekdays[dt.weekday()][who] += 1
        weekday_dates[dt.weekday()].add(day)
        days[day] += 1
        day_participants.setdefault(day, set()).add(who)
        types[message.kind.value] += 1
        person_types[who][message.kind.value] += 1
        links += bool(message.has_link)
        if message.text.strip():
            repeated[message.text.strip()] += 1
        faces[who].update(face.name or f'表情 #{face.face_id}' for face in message.faces)
        market_faces[who].update(face.name or '商城表情' for face in message.market_faces)
        if previous is None or message.timestamp_ms - previous.timestamp_ms > NEW_CONVERSATION_SECONDS * 1000:
            initiations[who] += 1
        if previous is not None and previous.sender.uin != message.sender.uin:
            turns += 1
            elapsed = (message.timestamp_ms - previous.timestamp_ms) // 1000
            if 0 <= elapsed <= REPLY_WINDOW_SECONDS:
                replies[who] += 1
                response_times[who].append(elapsed)
        previous = message

    total = len(messages)
    streak = _longest_streak(days)
    night = sum(hourly[hour]['self'] + hourly[hour]['friend'] for hour in NIGHT_HOURS)
    participant_rows = []
    for who in ('self', 'friend'):
        own = counts[who]
        times = response_times[who]
        participant_rows.append({
            'id': who, 'name': names[who], 'messages': own,
            'share': round(own / total * 100, 1) if total else 0,
            'activeDays': sum(1 for day in days if who in day_participants[day]),
            'nightMessages': sum(hourly[hour][who] for hour in NIGHT_HOURS),
            'replies': replies[who], 'medianReplySeconds': median(times) if times else None,
            'initiations': initiations[who], 'typeCounts': dict(person_types[who].most_common()),
        })

    word_rows, emojis, self_words, friend_words, self_emojis, friend_emojis = _word_rows(
        messages, self_messages, friend_messages, self_uin, self_name, friend_name, word_cutter)
    top_repeated = [{'text': text[:300], 'count': count, 'self': sum(1 for m in self_messages if m.text.strip() == text),
                     'friend': sum(1 for m in friend_messages if m.text.strip() == text)}
                    for text, count in repeated.most_common() if count >= 2 and len(text) >= 2][:10]
    top_repeated.sort(key=lambda row: -row['count'])
    quotes = []
    seen_quotes = set()
    candidates = [m for m in messages if 4 <= len(m.text.strip()) <= 120 and not m.has_link]
    candidates.sort(key=lambda m: (-repeated[m.text.strip()], -len(m.text.strip()), m.timestamp_ms))
    for message in candidates:
        text = message.text.strip()
        if text in seen_quotes:
            continue
        seen_quotes.add(text)
        quotes.append(_moment(message, self_uin, self_name, friend_name))
        if len(quotes) == 8:
            break

    peak_day = max(days, key=days.get) if days else None
    peak_hour = max(range(24), key=lambda hour: hourly[hour]['self'] + hourly[hour]['friend']) if total else None
    both_days = sum(1 for day in days if len(day_participants[day]) == 2)
    balance = min(counts.values()) / max(counts.values()) if max(counts.values()) else 0
    reply_rate = sum(replies.values()) / turns if turns else 0
    initiation_balance = min(initiations.values()) / max(initiations.values()) if initiations and max(initiations.values()) else 0
    common_hour_text = f'{peak_hour:02d}:00–{peak_hour + 1:02d}:00' if peak_hour is not None else '暂无'
    relationship_points = [
        f'发言占比：{self_name} {participant_rows[0]["share"]:.1f}%，{friend_name} {participant_rows[1]["share"]:.1f}%。',
        f'双方在同一天都发言的日期有 {both_days} 天；最长连续聊天为 {streak["days"]} 天。',
        f'相邻消息由一方切换到另一方共 {turns} 次，其中 {sum(replies.values())} 次发生在 30 分钟内（{reply_rate * 100:.1f}%）。',
        f'双方合计消息最多的共同活跃时段是 {common_hour_text}。',
    ]
    relationship_text = (
        f'{state["year"]} 年，{self_name}与{friend_name}在 {len(days)} 个日期留下了 {total:,} 条非系统消息。'
        f'发言量平衡度为 {balance * 100:.1f}%，30 分钟内双向接话占发言切换的 {reply_rate * 100:.1f}%。'
        '这些数字描述本机记录中的互动节奏，不代替两个人对现实关系的定义。'
    )
    sorted_days = sorted(days)
    gaps = [(later - earlier).days - 1 for earlier, later in zip(sorted_days, sorted_days[1:])]
    longest_gap = {'days': 0, 'start': None, 'end': None}
    if gaps:
        index = max(range(len(gaps)), key=gaps.__getitem__)
        longest_gap = {'days': gaps[index], 'start': sorted_days[index].isoformat(), 'end': sorted_days[index + 1].isoformat()}
    shared_words = [{'text': row['text'], 'count': row['count'], 'self': row['self'], 'friend': row['friend']}
                    for row in word_rows if row['self'] and row['friend']]
    shared_words.sort(key=lambda row: (-min(row['self'], row['friend']), -row['count']))
    distinctive = {}
    for who, own, other in (('self', self_words, friend_words), ('friend', friend_words, self_words)):
        candidates = [(word, count) for word, count in own.items() if count >= 2]
        candidates.sort(key=lambda item: (-(item[1] / (other[item[0]] + 1)), -item[1], item[0]))
        distinctive[who] = [{'text': word, 'count': count, 'other': other[word]} for word, count in candidates[:10]]

    word_pairs = Counter()
    pair_words = [row['text'] for row in word_rows[:20]]
    for message in messages:
        text = message.text.casefold()
        present = [word for word in pair_words if word.casefold() in text]
        for left, right in combinations(present, 2):
            word_pairs[(left, right)] += 1
    pair_rows = [{'left': left, 'right': right, 'count': count}
                 for (left, right), count in word_pairs.most_common(12) if count >= 2]
    topics, topic_timeline = _topics(messages, self_uin, self_name, friend_name, word_rows)

    peak_messages = [m for m in messages if peak_day and _date(m) == peak_day]
    peak_samples = sorted((m for m in peak_messages if m.text.strip()), key=lambda m: (-m.char_count, m.timestamp_ms))[:4]
    night_messages = [m for m in messages if _dt(m).hour in NIGHT_HOURS]
    longest_message = max(messages, key=lambda m: m.char_count) if messages else None
    earliest_daily = min(messages, key=lambda m: (_dt(m).hour, _dt(m).minute, _dt(m).second, m.timestamp_ms)) if messages else None
    latest_daily = max(messages, key=lambda m: (_dt(m).hour, _dt(m).minute, _dt(m).second, m.timestamp_ms)) if messages else None
    longest_session = _sessions(messages, self_uin, self_name, friend_name)
    month_totals = [row['self'] + row['friend'] for row in monthly]
    peak_month = max(range(12), key=month_totals.__getitem__) + 1 if total else None
    special_days = []
    if messages:
        special_days.append({'date': _date(messages[0]).isoformat(), 'title': '故事的开头', 'reason': '本年度保存记录中的第一条消息', 'count': 1})
    if peak_day:
        special_days.append({'date': peak_day.isoformat(), 'title': '最热闹的一天', 'reason': '双方合计消息达到年度单日峰值', 'count': days[peak_day]})
    if streak['start']:
        special_days.append({'date': streak['start'], 'title': '连续聊天的起点', 'reason': f'从这里开始连续互动 {streak["days"]} 天', 'count': streak['days']})
    if longest_session:
        special_days.append({'date': longest_session['date'], 'title': '聊得最长的一场', 'reason': f'同一段对话共有 {longest_session["messages"]} 条消息', 'count': longest_session['messages']})
    if night_messages:
        latest_night = max(night_messages, key=lambda m: m.timestamp_ms)
        special_days.append({'date': _date(latest_night).isoformat(), 'title': '最晚的一次晚安之前', 'reason': f'深夜 { _dt(latest_night).strftime("%H:%M") } 仍有消息', 'count': 1})
    if longest_gap['days'] > 0:
        special_days.append({'date': longest_gap['end'], 'title': '重新回来聊天', 'reason': f'与上一个聊天日相隔 {longest_gap["days"]} 天', 'count': longest_gap['days']})
    if messages:
        special_days.append({'date': _date(messages[-1]).isoformat(), 'title': '年度记录收尾', 'reason': '本年度保存记录中的最后一条消息', 'count': 1})

    return {
        'summaryVersion': SUMMARY_VERSION,
        'generatedAt': int(time.time()),
        'year': state['year'],
        'title': f'{self_name} × {friend_name} · {state["year"]}',
        'selfName': self_name, 'friendName': friend_name,
        'overview': {
            'messages': total, 'systemMessages': system_count, 'chatDays': len(days),
            'bothActiveDays': both_days, 'monthlyAverage': round(total / 12, 1),
            'dailyAverage': round(total / len(days), 1) if days else 0,
            'nightMessages': night, 'nightShare': round(night / total * 100, 1) if total else 0,
            'longestStreak': streak, 'totalChars': sum(m.char_count for m in messages),
            'firstDate': _date(messages[0]).isoformat() if messages else None,
            'lastDate': _date(messages[-1]).isoformat() if messages else None,
        },
        'participants': participant_rows,
        'monthly': [{'month': index + 1, 'self': row['self'], 'friend': row['friend'],
                     'total': row['self'] + row['friend']} for index, row in enumerate(monthly)],
        'hourly': [{'hour': index, 'self': row['self'], 'friend': row['friend'],
                    'total': row['self'] + row['friend']} for index, row in enumerate(hourly)],
        'weekdays': [{'weekday': index, 'name': WEEKDAY_NAMES[index], 'self': row['self'], 'friend': row['friend'],
                      'total': row['self'] + row['friend'], 'activeDays': len(weekday_dates[index])}
                     for index, row in enumerate(weekdays)],
        'calendar': [{'date': day.isoformat(), 'count': count} for day, count in sorted(days.items())],
        'interaction': {
            'turns': turns, 'replies': sum(replies.values()), 'replyRate': round(reply_rate * 100, 1),
            'replyWindowSeconds': REPLY_WINDOW_SECONDS, 'newConversationSeconds': NEW_CONVERSATION_SECONDS,
            'sharedPeakHour': peak_hour, 'initiationBalance': round(initiation_balance * 100, 1),
        },
        'personality': [_personality('self', participant_rows, messages, self_uin),
                        _personality('friend', participant_rows, messages, self_uin)],
        'content': {
            'types': dict(types.most_common()),
            'words': word_rows,
            'emojis': [{'text': emoji, 'count': count} for emoji, count in emojis.most_common(12)],
            'qqFaces': [{'text': face, 'count': count} for face, count in (faces['self'] + faces['friend'] + market_faces['self'] + market_faces['friend']).most_common(12)],
            'personEmojis': {
                'self': [{'text': emoji, 'count': count} for emoji, count in self_emojis.most_common(8)],
                'friend': [{'text': emoji, 'count': count} for emoji, count in friend_emojis.most_common(8)],
            },
            'personFaces': {who: [{'text': face, 'count': count} for face, count in (faces[who] + market_faces[who]).most_common(8)]
                            for who in ('self', 'friend')},
            'repeated': top_repeated, 'wordPairs': pair_rows,
            'media': {'links': links, 'images': sum(m.image_count for m in messages),
                      'stickers': sum(m.sticker_count for m in messages), 'videos': sum(m.has_video for m in messages),
                      'audio': sum(m.has_audio for m in messages), 'files': sum(m.has_file for m in messages)},
        },
        'topics': topics, 'topicTimeline': topic_timeline,
        'moments': {
            'first': _moment(messages[0], self_uin, self_name, friend_name) if messages else None,
            'last': _moment(messages[-1], self_uin, self_name, friend_name) if messages else None,
            'peakDay': {'date': peak_day.isoformat(), 'count': days[peak_day]} if peak_day else None,
            'peakDaySamples': [_moment(m, self_uin, self_name, friend_name) for m in peak_samples],
            'peakMonth': {'month': peak_month, 'count': month_totals[peak_month - 1]} if peak_month else None,
            'quotes': quotes,
            'longestMessage': _moment(longest_message, self_uin, self_name, friend_name) if longest_message else None,
            'latestNight': _moment(max(night_messages, key=lambda m: m.timestamp_ms), self_uin, self_name, friend_name) if night_messages else None,
            'earliestDaily': _moment(earliest_daily, self_uin, self_name, friend_name) if earliest_daily else None,
            'latestDaily': _moment(latest_daily, self_uin, self_name, friend_name) if latest_daily else None,
            'longestSession': longest_session,
            'specialDays': special_days[:8],
        },
        'nudges': _nudges(normalized, state, self_uin, self_name, friend_name),
        'relationship': {
            'balance': round(balance * 100, 1), 'text': relationship_text, 'points': relationship_points,
            'bothActiveShare': round(both_days / len(days) * 100, 1) if days else 0,
            'initiationBalance': round(initiation_balance * 100, 1),
            'longestGap': longest_gap, 'stages': _stages(messages, self_uin, word_cutter),
            'sharedWords': shared_words[:16], 'distinctive': distinctive,
            'disclaimer': '性格与关系页仅是聊天行为画像，不是心理诊断，也不代表现实关系判断。',
        },
        'dataQuality': {
            'scope': 'QQ 当前可提供的本机历史', 'note': state.get('note') or '仅统计已保存的私聊记录。',
            'timezone': 'Asia/Shanghai', 'wordSource': '本地分词与可解释规则统计，未调用 AI；话题按关键词归类，一条消息可属于多个话题',
        },
    }
