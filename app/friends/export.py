"""Standalone long-form HTML export for a two-person annual report."""
from __future__ import annotations

import calendar as calendar_module
from html import escape
import math
from urllib.parse import quote


PAGE_TITLES = (
    '封面', '目录', '年度总览', '年度日历', '月度节奏', '星期偏好', '一天时刻', '深夜时刻',
    '双方互动', '开场与接话', '性格侧写·我', '性格侧写·好友', '表达对比', '关系轮廓',
    '关系阶段·上', '关系阶段·下', '共同词汇', '戳拍互动', '高频词云', '用词差异',
    '主要话题', '话题详情·上', '话题详情·下', '话题迁移', '表情语言', '图片与分享',
    '口头禅与复读', '消息最多的一天', '最长连续聊天', '最长一场对话', '第一条与最后一条',
    '值得纪念', '年度原句', '年度终章',
)


def _e(value):
    return escape(str(value if value is not None else ''), quote=True)


def _metric(value, label, suffix=''):
    return f'<article class="metric"><strong>{_e(value)}<small>{_e(suffix)}</small></strong><span>{_e(label)}</span></article>'


def _metrics(rows, compact=False):
    return f'<div class="metrics{" compact" if compact else ""}">' + ''.join(_metric(*row) for row in rows) + '</div>'


def _page(index, heading, body, classes=''):
    title = PAGE_TITLES[index]
    return (f'<section class="page {classes}" data-title="{_e(title)}" aria-label="{_e(title)}">'
            f'<p class="eyebrow">TWO OF US · {_e(title)}</p><h2>{heading}</h2>{body}</section>')


def _empty(text):
    return f'<p class="empty">{_e(text)}</p>'


def _moment(title, moment, include_quotes, compact=False):
    if not moment:
        return '<article class="memory"><small>年度片段</small><p>这一年暂无可展示的消息。</p></article>'
    text = moment.get('text') if include_quotes else '聊天原句未包含在此导出中'
    return (f'<article class="memory{" compact-memory" if compact else ""}"><small>{_e(title)} · {_e(moment.get("date"))} {_e(moment.get("time", ""))}</small>'
            f'<p>{_e(text)}</p><footer>{_e(moment.get("senderName"))} · {_e(moment.get("charCount", 0))} 字</footer></article>')


def _bars(rows, maximum=None, stacked=False):
    maximum = maximum or max((row.get('total', row.get('count', 0)) for row in rows), default=0) or 1
    output = ['<div class="bar-list">']
    for row in rows:
        label = row.get('label') or row.get('name') or row.get('month') or row.get('hour')
        if 'month' in row and 'label' not in row and 'name' not in row:
            label = f'{row["month"]} 月'
        if 'hour' in row and 'label' not in row:
            label = f'{row["hour"]:02d}:00'
        total = row.get('total', row.get('count', 0))
        if stacked:
            left = row.get('self', 0) / maximum * 100
            right = row.get('friend', 0) / maximum * 100
            bar = f'<div class="bar-track stacked"><i class="self" style="width:{left:.2f}%"></i><i class="friend" style="width:{right:.2f}%"></i></div>'
        else:
            bar = f'<div class="bar-track"><i style="width:{total / maximum * 100:.2f}%"></i></div>'
        detail = row.get('detail', f'{total:,}')
        output.append(f'<div class="bar-row"><span>{_e(label)}</span>{bar}<b>{_e(detail)}</b></div>')
    output.append('</div>')
    return ''.join(output)


def _calendar(summary):
    counts = {row['date']: row['count'] for row in summary.get('calendar', [])}
    maximum = max(counts.values(), default=0) or 1
    months = []
    for month in range(1, 13):
        cells = ['<span class="weekday">一</span><span class="weekday">二</span><span class="weekday">三</span><span class="weekday">四</span><span class="weekday">五</span><span class="weekday">六</span><span class="weekday">日</span>']
        for week in calendar_module.Calendar(firstweekday=0).monthdayscalendar(summary['year'], month):
            for day in week:
                if not day:
                    cells.append('<span class="day blank"></span>')
                    continue
                key = f'{summary["year"]:04d}-{month:02d}-{day:02d}'
                count = counts.get(key, 0)
                level = min(4, math.ceil(count / maximum * 4)) if count else 0
                cells.append(f'<span class="day level-{level}" title="{key}：{count} 条">{day}</span>')
        total = sum(counts.get(f'{summary["year"]:04d}-{month:02d}-{day:02d}', 0) for day in range(1, 32))
        months.append(f'<article class="month-calendar"><h3>{month} 月<small>{total} 条</small></h3><div class="calendar-grid">{"".join(cells)}</div></article>')
    return '<div class="year-calendar">' + ''.join(months) + '</div><p class="note">颜色越深，代表当天消息越多；空白日期没有已保存的非系统消息。</p>'


def _personality(person):
    traits = ''.join(f'<article class="trait"><span>{_e(row["label"])}</span><p>{_e(row["text"])}</p><small>{_e(row["evidence"])}</small></article>'
                     for row in person['traits'])
    return (f'<div class="personality-lead"><span>聊天版性格侧写</span><strong>{_e(person["headline"])}</strong><p>{_e(person["summary"])}</p></div>'
            f'<div class="traits">{traits}</div><p class="disclaimer">这些标签只概括聊天记录里的表达方式，不是对现实性格或心理状态的判断。</p>')


def _stages(stages):
    if not stages:
        return _empty('没有足够的活跃月份划分聊天阶段。')
    cards = []
    for stage in stages:
        words = '、'.join(stage['topWords']) or '文本样本较少'
        cards.append(f'''<article class="stage-card"><small>阶段 {stage['index']} · {_e(stage['label'])}</small><h3>{_e(stage['trend'])}</h3>
            <strong>{stage['messages']:,}<span> 条消息</span></strong><p>{_e(stage['text'])}</p>
            <div class="stage-facts"><span>{stage['chatDays']} 个聊天日</span><span>快速接话 {stage['replyRate']}%</span></div>
            <p class="stage-words">阶段高频词：{_e(words)}</p></article>''')
    return '<div class="stages">' + ''.join(cards) + '</div>'


def _topic_cards(topics, include_quotes):
    if not topics:
        return _empty('可归类的话题样本不足。高频词页仍保留了这一年的用词记录。')
    cards = []
    for topic in topics:
        keywords = '、'.join(f'{row["text"]} {row["count"]} 次' for row in topic['keywords']) or '未提取到分类关键词'
        samples = ''.join(_moment('话题片段', row, include_quotes, compact=True) for row in topic['samples'][:1])
        cards.append(f'''<article class="topic-card"><div class="topic-title"><h3>{_e(topic['name'])}</h3><strong>{topic['count']}<small> 条</small></strong></div>
            <p>覆盖 {topic['months']} 个月 · 高峰在 {topic['peakMonth']} 月（{topic['peakCount']} 条） · 双方 {topic['self']} / {topic['friend']} 条</p>
            <p class="topic-keywords">{_e(keywords)}</p>{samples}</article>''')
    return '<div class="topic-cards">' + ''.join(cards) + '</div>'


def _word_cloud(words, include_quotes):
    if not words:
        return _empty('文本不足，未生成高频词。')
    maximum = max(row['count'] for row in words) or 1
    buttons = []
    for row in words[:30]:
        size = 17 + math.sqrt(row['count'] / maximum) * 36
        sample = row['samples'][0] if include_quotes and row.get('samples') else None
        sample_text = f'{sample["date"]} · {sample["senderName"]}：{sample["text"]}' if sample else ''
        buttons.append(f'<button class="cloud-word" style="font-size:{size:.1f}px" data-word="{_e(row["text"])}" data-count="{row["count"]}" data-self="{row.get("self", 0)}" data-friend="{row.get("friend", 0)}" data-sample="{_e(sample_text)}">{_e(row["text"])}</button>')
    return ('<div class="word-cloud" aria-label="可点击的年度高频词">' + ''.join(buttons) + '</div>'
            '<div class="word-readout" aria-live="polite"><strong>点一个词，看看它的使用次数</strong><p>字号表示词频，点击后可查看双方使用拆分。</p></div>')


def _people(summary):
    cards = []
    for person in summary['participants']:
        cards.append(f'''<article class="person"><div class="person-top"><span class="avatar">{_e(person['name'][:1])}</span><div><h3>{_e(person['name'])}</h3><small>{person['activeDays']} 个活跃日</small></div></div>
            <strong>{person['messages']:,}<small> 条</small></strong><div class="share"><i style="width:{person['share']}%"></i></div>
            <p>发言占比 {person['share']}% · 深夜 {person['nightMessages']} 条</p><p>发起 {person['initiations']} 次 · 接话 {person['replies']} 次</p></article>''')
    return '<div class="people">' + ''.join(cards) + '</div>'


def _duration(seconds):
    if seconds is None:
        return '暂无样本'
    return f'{round(seconds)} 秒' if seconds < 60 else f'{round(seconds / 60)} 分钟'


def render_html(summary, *, include_quotes=False):
    o = summary['overview']
    p = summary['participants']
    interaction = summary['interaction']
    relationship = summary['relationship']
    content = summary['content']
    moments = summary['moments']
    streak = o['longestStreak']
    peak = moments['peakDay']
    monthly_max = max((row['total'] for row in summary['monthly']), default=0) or 1
    hourly_max = max((row['total'] for row in summary['hourly']), default=0) or 1
    weekday_max = max((row['total'] for row in summary.get('weekdays', [])), default=0) or 1
    stages = relationship.get('stages', [])
    topics = summary.get('topics', [])
    session = moments.get('longestSession')
    nudges = summary.get('nudges', {'total': 0, 'self': 0, 'friend': 0, 'verbs': [], 'events': []})
    hidden_texts = set()
    if not include_quotes:
        hidden_texts = {row.get('text') for row in (
            moments.get('first'), moments.get('last'), *moments.get('quotes', []), *content.get('repeated', []),
        ) if row and row.get('text')}
    visible_words = [row for row in content['words'] if row['text'] not in hidden_texts]
    visible_topics = [row for row in topics if include_quotes or not row['id'].startswith('word-')]
    visible_shared = [row for row in relationship.get('sharedWords', []) if row['text'] not in hidden_texts]
    visible_stages = [{**stage, 'topWords': [word for word in stage.get('topWords', []) if word not in hidden_texts]}
                      for stage in stages]

    contents = [
        ('开场', '从消息总量到完整年度日历', 2), ('时间', '月份、星期、时刻与深夜', 4),
        ('我们', '双方性格、表达与关系阶段', 8), ('话题', '高频词、共同词与主要话题', 16),
        ('纪念', '互动纪录、重要日期和年度原句', 24), ('终章', '回看这一年的两个人', 33),
    ]
    contents_html = ''.join(f'<button class="contents-row" data-goto="{index}"><span>{_e(name)}</span><p>{_e(detail)}</p><b>第 {index + 1} 页</b></button>'
                            for name, detail, index in contents)
    relation_metrics = _metrics([
        (f'{relationship["balance"]}%', '发言量平衡度'),
        (f'{relationship.get("bothActiveShare", 0)}%', '同日双向活跃占比'),
        (f'{interaction["replyRate"]}%', '快速接话占比'),
        (f'{relationship.get("initiationBalance", 0)}%', '开场次数平衡度'),
    ])
    shared = ''.join(f'<span class="word-pill"><b>{_e(row["text"])}</b><small>{row["self"]} / {row["friend"]} 次</small></span>'
                     for row in visible_shared[:12]) or _empty('还没有双方都在使用的高频词。')
    gap = relationship.get('longestGap', {})
    gap_html = (f'<div class="wide-card"><span>最长聊天间隔</span><strong>{gap.get("days", 0)} 天</strong><p>{_e(gap.get("start") or "—")} 至 {_e(gap.get("end") or "—")}</p></div>')
    nudge_verbs = ''.join(f'<span class="word-pill"><b>{_e(row["text"])}</b><small>{row["count"]} 次</small></span>' for row in nudges['verbs']) or _empty('没有识别到戳一戳、拍一拍等结构化互动动作。')
    nudge_events = ''.join(f'<li><span>{_e(row["date"])} · {_e(row["senderName"])} {_e(row["verb"])} {_e(row["targetName"])}</span><small>{_e(row["tail"] if include_quotes else "")}</small></li>' for row in reversed(nudges['events']))
    if nudge_events:
        nudge_events = f'<ul class="event-list">{nudge_events}</ul>'
    distinctive = []
    for who, title in (('self', summary['selfName']), ('friend', summary['friendName'])):
        rows = [row for row in relationship.get('distinctive', {}).get(who, []) if row['text'] not in hidden_texts]
        words = ''.join(f'<li><span>{_e(row["text"])}</span><b>{row["count"]} 次</b><small>对方 {row["other"]} 次</small></li>' for row in rows[:8]) or '<li>样本不足</li>'
        distinctive.append(f'<article class="wide-card"><h3>{_e(title)}更常说的词</h3><ul class="word-list">{words}</ul></article>')
    topics_overview = _bars([{'name': row['name'], 'count': row['count'], 'detail': f'{row["count"]} 条 · {row["share"]}%'} for row in visible_topics]) if visible_topics else _empty('没有足够的可归类话题。')
    timeline = ''.join(f'<div class="timeline-row"><span>{row["month"]} 月</span><strong>{_e(row["name"] if include_quotes or not row["name"].startswith("「") else "原句相关话题已隐藏")}</strong><b>{row["count"]} 条</b></div>' for row in summary.get('topicTimeline', []))
    emoji_columns = []
    for who, name in (('self', summary['selfName']), ('friend', summary['friendName'])):
        emojis = content.get('personEmojis', {}).get(who, []) + content.get('personFaces', {}).get(who, [])
        wall = ''.join(f'<span class="emoji"><b>{_e(row["text"])}</b><small>{row["count"]}</small></span>' for row in emojis[:10]) or '<p class="note">没有统计到常用表情。</p>'
        emoji_columns.append(f'<article class="wide-card"><h3>{_e(name)}的表情语言</h3><div class="emojis">{wall}</div></article>')
    media = content.get('media', {})
    repeated = ''.join(f'<li><span>{_e(row["text"]) if include_quotes else "一条复读文本（原句已隐藏）"}</span><b>{row["count"]} 次</b><small>双方 {row.get("self", 0)} / {row.get("friend", 0)}</small></li>'
                       for row in content['repeated']) or _empty('没有重复出现的长文本。')
    peak_samples = ''.join(_moment('那一天的片段', row, include_quotes, compact=True) for row in moments.get('peakDaySamples', [])[:3])
    session_stats = _metrics([(session['messages'], '同段对话消息', ' 条'), (session['durationMinutes'], '首尾相隔', ' 分钟'),
                              (session['turns'], '发言切换', ' 次'), (session['replies'], '快速接话', ' 次')]) if session else _empty('暂无可划分的对话片段。')
    session_samples = ''.join(_moment('对话片段', row, include_quotes, compact=True) for row in (session or {}).get('samples', [])[:3])
    special = ''.join(f'<article class="special-day"><small>{_e(row["date"])}</small><h3>{_e(row["title"])}</h3><p>{_e(row["reason"])}</p></article>'
                      for row in moments.get('specialDays', [])) or _empty('暂无足够的年度纪念节点。')
    quotes = ''.join(_moment('年度原句', row, include_quotes) for row in moments.get('quotes', [])[:6]) or _empty('没有可展示的代表性原句。')
    end_words = '、'.join(row['text'] for row in visible_words[:6]) or '那些平凡而具体的消息'
    comparison_rows = []
    metrics = [('messages', '消息数', ' 条'), ('activeDays', '活跃日期', ' 天'), ('nightMessages', '深夜消息', ' 条'),
               ('initiations', '发起新对话', ' 次'), ('replies', '快速接话', ' 次')]
    for key, label, suffix in metrics:
        comparison_rows.append(f'<div class="compare-row"><strong>{p[0][key]:,}{suffix}</strong><span>{label}</span><strong>{p[1][key]:,}{suffix}</strong></div>')
    for key, label in [('medianReplySeconds', '接话间隔中位数')]:
        comparison_rows.append(f'<div class="compare-row"><strong>{_duration(p[0][key])}</strong><span>{label}</span><strong>{_duration(p[1][key])}</strong></div>')
    for key, label, suffix in [('averageLength', '平均文本长度', ' 字'), ('questionRate', '疑问表达占比', '%'),
                               ('expressiveRate', '表情或明显语气占比', '%'), ('nightShare', '本人深夜消息占比', '%')]:
        left = summary['personality'][0]['metrics'][key]
        right = summary['personality'][1]['metrics'][key]
        comparison_rows.append(f'<div class="compare-row"><strong>{left}{suffix}</strong><span>{label}</span><strong>{right}{suffix}</strong></div>')

    pages = [
        f'''<section class="page cover active" data-title="封面"><div class="cover-orbit" aria-hidden="true"></div><p class="eyebrow">TWO OF US · ANNUAL RECAP</p>
          <div class="cover-year">{summary['year']}</div><h1>{_e(summary['selfName'])}<span>与</span>{_e(summary['friendName'])}</h1>
          <p class="cover-sub">把这一年的消息，翻成只属于两个人的完整年度读本。</p>
          <div class="cover-stats"><span><b>{o['messages']:,}</b> 条消息</span><span><b>{o['chatDays']}</b> 个聊天日</span><span><b>{streak['days']}</b> 天连续互动</span></div>
          <p class="cover-range">{_e(o.get('firstDate') or '—')} 至 {_e(o.get('lastDate') or '—')}</p><p class="local">本地生成 · 未调用 AI · 不上传聊天原文</p></section>''',
        _page(1, '这不是几组数字，是这一年的完整目录', f'<div class="contents">{contents_html}</div><p class="note">可以点击章节直接跳转，也可以使用底部翻页或键盘左右方向键。</p>'),
        _page(2, '这一年，我们的聊天有迹可循', _metrics([(f'{o["messages"]:,}', '非系统消息', ' 条'), (o['chatDays'], '一起聊过的日期', ' 天'),
              (o['bothActiveDays'], '双方都发言', ' 天'), (o['dailyAverage'], '聊天日均消息', ' 条'), (o['monthlyAverage'], '月均消息', ' 条'),
              (o['nightMessages'], '深夜消息', ' 条'), (o['totalChars'], '文本总字数', ' 字'), (o['systemMessages'], '未计入的系统消息', ' 条')]) +
              f'<div class="wide-card"><span>记录范围</span><strong class="medium">{_e(o.get("firstDate") or "—")}</strong><p>至 {_e(o.get("lastDate") or "—")} · 深夜占比 {o["nightShare"]}%</p></div>'),
        _page(3, '每一个聊过天的日子，都亮着', _calendar(summary), 'wide-page'),
        _page(4, '十二个月，聊出自己的起伏', _bars(summary['monthly'], monthly_max, stacked=True) +
              f'<p class="note">蓝色为{_e(summary["selfName"])}，橙色为{_e(summary["friendName"])}。消息最多的是 {(moments.get("peakMonth") or {}).get("month", "—")} 月。</p>'),
        _page(5, '星期几，最容易找到彼此', _bars(summary.get('weekdays', []), weekday_max, stacked=True) +
              '<p class="note">右侧为消息数；同一天有多条消息只计一个活跃日，活跃日明细保留在年度日历中。</p>'),
        _page(6, '时间知道，我们何时最常说话', _bars(summary['hourly'], hourly_max, stacked=True) +
              f'<div class="wide-card"><span>共同活跃高峰</span><strong>{interaction["sharedPeakHour"] if interaction["sharedPeakHour"] is not None else "—"} 点</strong><p>按双方合计消息计算，不把单方面在线等同于陪伴。</p></div>'),
        _page(7, '那些还没有睡的时刻', _metrics([(o['nightMessages'], '00:00–05:59 消息', ' 条'), (f'{o["nightShare"]}%', '深夜消息占比'),
              (p[0]['nightMessages'], f'{summary["selfName"]}的深夜消息', ' 条'), (p[1]['nightMessages'], f'{summary["friendName"]}的深夜消息', ' 条')]) +
              _moment('最晚的一次深夜消息', moments.get('latestNight'), include_quotes) + _moment('全年最靠前的清晨消息', moments.get('earliestDaily'), include_quotes)),
        _page(8, '一来一往，组成我们的对话', _people(summary) + _metrics([(interaction['turns'], '发言切换', ' 次'), (interaction['replies'], '快速接话', ' 次'), (f'{interaction["replyRate"]}%', '快速接话占比')], compact=True)),
        _page(9, '谁打开话题，谁又接住了话', _metrics([(p[0]['initiations'], f'{summary["selfName"]}发起对话', ' 次'), (p[1]['initiations'], f'{summary["friendName"]}发起对话', ' 次'),
              (f'{interaction["initiationBalance"]}%', '开场平衡度')], compact=True) +
              ''.join(f'<article class="wide-card"><h3>{_e(row["name"])}</h3><p>接话间隔中位数：{_duration(row["medianReplySeconds"])}</p><p>30 分钟内接话 {row["replies"]} 次，发起新对话 {row["initiations"]} 次。</p></article>' for row in p) +
              '<p class="note">相隔 6 小时后的首条消息计为一次新对话；接话只按相邻消息和 30 分钟窗口计算，不等同于语义上的回答。</p>'),
        _page(10, f'{_e(summary["selfName"])}，在聊天里是什么样子', _personality(summary['personality'][0])),
        _page(11, f'{_e(summary["friendName"])}，在聊天里是什么样子', _personality(summary['personality'][1])),
        _page(12, '相似的对话，不同的表达习惯', '<div class="compare-table"><div class="compare-row head"><strong>' + _e(summary['selfName']) + '</strong><span>行为指标</span><strong>' + _e(summary['friendName']) + '</strong></div>' + ''.join(comparison_rows) + '</div>'),
        _page(13, '只从聊天行为，看见关系轮廓', relation_metrics + f'<p class="relation-text">{_e(relationship["text"])}</p>' +
              ''.join(f'<div class="wide-card"><p>{_e(point)}</p></div>' for point in relationship['points']) + f'<p class="disclaimer">{_e(relationship["disclaimer"])}</p>'),
        _page(14, '关系不是定格，它有自己的阶段', _stages(visible_stages[:2])),
        _page(15, '继续往后，聊天的节奏也在变化', _stages(visible_stages[2:4]) + '<p class="note">阶段按活跃月份等分，升温与放缓只比较消息频率，不推断感情变化。</p>'),
        _page(16, '这些词，是我们共同的语言', f'<div class="wide-card"><h3>双方共同高频词</h3><div class="word-pills">{shared}</div><p class="note">次数依次为 {_e(summary["selfName"])} / {_e(summary["friendName"])}。</p></div>{gap_html}'),
        _page(17, '戳一下，拍一下，也算一种打招呼', _metrics([(nudges['total'], '结构化戳拍互动', ' 次'), (nudges['self'], f'{summary["selfName"]}发起', ' 次'),
              (nudges['friend'], f'{summary["friendName"]}发起', ' 次')], compact=True) + f'<div class="wide-card"><h3>互动动作</h3><div class="word-pills">{nudge_verbs}</div></div>{nudge_events}' +
              '<p class="note">只统计 QQ 灰条里能明确识别双方和动作的结构化事件，不用正文关键词猜测。</p>'),
        _page(18, '这一年，我们都在说什么', _word_cloud(visible_words, include_quotes)),
        _page(19, '同一本年度词典，不同的偏爱', '<div class="two-columns">' + ''.join(distinctive) + '</div><p class="note">按本人使用次数与双方相对差异排序，只描述用词偏好。</p>'),
        _page(20, '聊天主要关于哪些事', topics_overview + '<p class="note">话题由本地关键词规则归类，一条消息可属于多个话题，因此占比不相加为 100%。</p>'),
        _page(21, '那些反复出现的话题，值得展开看', _topic_cards(visible_topics[:3], include_quotes)),
        _page(22, '除了高频日常，还有这些内容', _topic_cards(visible_topics[3:6], include_quotes)),
        _page(23, '月份在走，话题也在迁移', '<div class="topic-timeline">' + timeline + '</div><p class="note">每月展示命中消息最多的已归类主题；“没有已归类话题”不代表没有聊天。</p>'),
        _page(24, '有些话，用表情说更合适', '<div class="two-columns">' + ''.join(emoji_columns) + '</div>'),
        _page(25, '图片、语音和分享，补上了文字之外的部分', _metrics([(media.get('images', 0), '普通图片', ' 张'), (media.get('stickers', 0), '图片表情', ' 个'),
              (media.get('videos', 0), '视频消息', ' 条'), (media.get('audio', 0), '语音消息', ' 条'), (media.get('files', 0), '文件', ' 个'),
              (media.get('links', 0), '含链接消息', ' 条')], compact=True) +
              ''.join(f'<article class="wide-card"><h3>{_e(row["name"])}</h3><p>' + ' · '.join(f'{_e(kind)} {count}' for kind, count in row.get('typeCounts', {}).items()) + '</p></article>' for row in p)),
        _page(26, '说着说着，就成了我们的口头禅', '<ul class="repeated">' + repeated + '</ul><p class="note">完全相同的文本出现至少两次才计入；次数按消息条数统计。</p>'),
        _page(27, '消息最多的一天，发生了什么', (f'<div class="record-hero"><span>{_e(peak["date"] if peak else "—")}</span><strong>{peak["count"] if peak else 0}<small> 条消息</small></strong><p>这是双方合计消息的年度单日峰值。</p></div><div class="memories">{peak_samples}</div>')),
        _page(28, '最长的一段连续聊天，没有断签', f'<div class="record-hero"><span>{_e(streak["start"] or "—")} 至 {_e(streak["end"] or "—")}</span><strong>{streak["days"]}<small> 天连续互动</small></strong><p>连续日期中每天至少有一条非系统消息。</p></div>' +
              _moment('连续记录的起点', moments.get('first'), include_quotes) + _moment('年度记录的收尾', moments.get('last'), include_quotes)),
        _page(29, '最长的一场对话，值得一页留住', session_stats + (f'<div class="wide-card"><span>{_e(session["date"])}</span><p>{_e(session["start"])} 至 {_e(session["end"])}</p></div>' if session else '') + f'<div class="memories">{session_samples}</div><p class="note">相隔 6 小时划分为新对话；“最长”优先比较同段消息数，再比较首尾时长。</p>'),
        _page(30, '从第一条，到最后一条', '<div class="memories">' + _moment('年内第一条', moments.get('first'), include_quotes) + _moment('年内最后一条', moments.get('last'), include_quotes) + '</div>' +
              _moment('年度最长的一条消息', moments.get('longestMessage'), include_quotes)),
        _page(31, '这些日期，值得单独记住', '<div class="special-days">' + special + '</div><p class="note">纪念节点都来自可核对的时间纪录，不用规则猜测情绪或事件意义。</p>'),
        _page(32, '一些原句，替这一年保留语气', '<div class="memories quote-grid">' + quotes + '</div><p class="note">导出时可以选择隐藏全部聊天原句；本地预览始终只在你的电脑上打开。</p>'),
        f'''<section class="page finale" data-title="年度终章"><p class="eyebrow">TWO OF US · FINALE</p><div class="finale-year">{summary['year']}</div>
          <h2>这一年，感谢有来有往</h2><p class="finale-copy">{o['messages']:,} 条消息，{o['chatDays']} 个聊天日。我们在{_e(end_words)}这些词里，留下了只属于两个人的年度语气。</p>
          <div class="finale-names">{_e(summary['selfName'])}<span>与</span>{_e(summary['friendName'])}</div>
          <p class="disclaimer">性格、关系与话题均为本地规则生成的聊天画像，不是心理诊断或现实关系定论。</p><p class="data-note">{_e(summary['dataQuality']['note'])} {_e(summary['dataQuality']['wordSource'])}。</p>
          <button class="text-button" data-goto="0">回到封面，再翻一次</button></section>''',
    ]
    options = ''.join(f'<option value="{index}">{index + 1:02d} · {_e(title)}</option>' for index, title in enumerate(PAGE_TITLES))
    html = f'''<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{_e(summary['title'])} · 双人年度报告</title><style>
:root{{--ink:#202231;--muted:#696b7c;--paper:#f5f6fa;--card:#fdfdff;--accent:#4d5ec9;--soft:#e9ecfb;--peach:#d9855b;--line:#dfe2eb;--night:#252840}}*{{box-sizing:border-box}}html,body{{margin:0;height:100%;background:#dcdfe8;color:var(--ink);font-family:"Microsoft YaHei","PingFang SC","Noto Sans CJK SC",sans-serif}}body{{display:grid;place-items:center}}button,select{{font:inherit}}button{{cursor:pointer}}button:focus-visible,select:focus-visible{{outline:3px solid #8b96ef;outline-offset:3px}}.report{{width:min(100%,1040px);height:min(100dvh,900px);position:relative;overflow:hidden;background:var(--paper);box-shadow:0 24px 90px #30334635}}.page{{position:absolute;inset:0;padding:52px 60px 96px;overflow-y:auto;overflow-x:hidden;opacity:0;visibility:hidden;transform:translateY(10px);transition:opacity .22s ease,transform .22s ease;background:var(--paper);scrollbar-width:thin}}.page.active{{opacity:1;visibility:visible;transform:none}}.eyebrow{{font-size:12px;letter-spacing:.16em;color:var(--accent);font-weight:700;margin:0 0 14px}}h1,h2,h3,p{{margin-top:0}}h2{{font-size:clamp(27px,3.7vw,40px);line-height:1.3;max-width:820px;margin:0 0 30px;letter-spacing:-.035em}}h3{{font-size:17px}}.cover{{display:flex;flex-direction:column;justify-content:center;background:#eef0fa;isolation:isolate}}.cover-orbit{{position:absolute;width:430px;height:430px;border:1px solid #a8b0df80;border-radius:50%;right:-130px;top:-80px;z-index:-1;box-shadow:0 0 0 55px #c9cfee35,0 0 0 110px #c9cfee20}}.cover-year,.finale-year{{font-size:clamp(82px,16vw,150px);font-weight:800;letter-spacing:-.08em;line-height:.9;margin:20px 0;color:var(--accent)}}.cover h1{{font-size:clamp(30px,5vw,54px);display:flex;gap:18px;align-items:center;flex-wrap:wrap;margin-bottom:20px}}.cover h1 span,.finale-names span{{font-size:.45em;color:var(--peach);font-weight:500}}.cover-sub{{color:var(--muted);font-size:17px;line-height:1.8}}.cover-stats{{display:flex;gap:28px;flex-wrap:wrap;margin:34px 0 20px}}.cover-stats span{{display:grid;font-size:13px;color:var(--muted)}}.cover-stats b{{font-size:27px;color:var(--ink)}}.cover-range{{color:var(--muted)}}.local,.note,.data-note{{font-size:12px;line-height:1.8;color:var(--muted)}}.metrics{{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:12px}}.metrics.compact{{grid-template-columns:repeat(3,minmax(0,1fr))}}.metric{{padding:20px 18px;background:var(--card);border:1px solid var(--line);border-radius:14px;display:grid;gap:7px;min-width:0}}.metric strong{{font-size:28px;letter-spacing:-.04em;overflow-wrap:anywhere}}.metric strong small{{font-size:13px}}.metric span{{font-size:12px;color:var(--muted)}}.wide-card,.memory,.person,.trait,.stage-card,.topic-card,.special-day{{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:20px;margin-top:16px}}.wide-card>strong{{font-size:40px;display:block;margin:10px 0}}.wide-card>strong.medium{{font-size:27px}}.wide-card>p{{color:var(--muted);line-height:1.8;margin-bottom:0}}.contents{{display:grid;grid-template-columns:1fr 1fr;border-top:1px solid var(--line)}}.contents-row{{display:grid;grid-template-columns:70px 1fr auto;align-items:center;gap:12px;text-align:left;padding:22px 16px;border:0;border-bottom:1px solid var(--line);background:transparent;color:var(--ink);min-height:90px}}.contents-row:hover{{background:var(--soft)}}.contents-row>span{{font-size:22px;font-weight:700;color:var(--accent)}}.contents-row p{{margin:0;color:var(--muted)}}.contents-row b{{font-size:11px;font-weight:500;color:var(--muted)}}.year-calendar{{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:14px}}.month-calendar{{background:var(--card);border:1px solid var(--line);padding:14px;border-radius:12px}}.month-calendar h3{{display:flex;justify-content:space-between;margin:0 0 10px}}.month-calendar h3 small{{font-size:11px;color:var(--muted)}}.calendar-grid{{display:grid;grid-template-columns:repeat(7,1fr);gap:3px}}.calendar-grid .day,.calendar-grid .weekday{{aspect-ratio:1;display:grid;place-items:center;font-size:10px;border-radius:3px}}.calendar-grid .weekday{{color:var(--muted);aspect-ratio:auto}}.day.level-1{{background:#e9ecfa}}.day.level-2{{background:#c7cfef}}.day.level-3{{background:#929fdd}}.day.level-4{{background:#4d5ec9;color:#fff}}.bar-list{{display:grid;gap:9px}}.bar-row{{display:grid;grid-template-columns:74px minmax(0,1fr) 110px;gap:12px;align-items:center;font-size:12px}}.bar-row>b{{text-align:right;font-weight:500;white-space:nowrap}}.bar-track{{height:10px;background:#e6e8f0;border-radius:8px;overflow:hidden}}.bar-track>i{{display:block;height:100%;background:var(--accent);border-radius:8px}}.bar-track.stacked{{display:flex}}.bar-track.stacked>i{{border-radius:0}}.bar-track .self{{background:var(--accent)}}.bar-track .friend{{background:var(--peach)}}.people{{display:grid;grid-template-columns:1fr 1fr;gap:16px}}.person-top{{display:flex;gap:12px;align-items:center}}.avatar{{width:45px;height:45px;border-radius:12px;display:grid;place-items:center;background:var(--soft);color:var(--accent);font-weight:700}}.person h3,.person small{{margin:0}}.person>strong{{display:block;font-size:35px;margin:22px 0 10px}}.person>strong small{{font-size:13px}}.person p{{font-size:12px;color:var(--muted);line-height:1.7}}.share{{height:7px;background:#e9eaf1;border-radius:8px;overflow:hidden}}.share i{{height:100%;display:block;background:var(--accent)}}.personality-lead{{padding:26px;background:var(--night);color:#f2f3fb;border-radius:16px}}.personality-lead>span{{font-size:12px;color:#bfc7ef}}.personality-lead>strong{{display:block;font-size:32px;margin:12px 0}}.personality-lead>p{{line-height:1.8;margin:0;color:#e0e3f4}}.traits{{display:grid;grid-template-columns:1fr 1fr;gap:12px}}.trait{{margin-top:12px}}.trait>span{{font-size:19px;font-weight:700;color:var(--accent)}}.trait p{{line-height:1.75;margin:10px 0}}.trait small{{color:var(--muted);line-height:1.6}}.disclaimer{{padding:14px 16px;background:#e9ecf7;border-radius:10px;font-size:12px;line-height:1.8;color:#53586e;margin-top:16px}}.compare-table{{border-top:1px solid var(--line)}}.compare-row{{display:grid;grid-template-columns:1fr 160px 1fr;gap:16px;align-items:center;padding:18px 8px;border-bottom:1px solid var(--line);text-align:center}}.compare-row strong:last-child{{color:var(--peach)}}.compare-row strong:first-child{{color:var(--accent)}}.compare-row span{{font-size:12px;color:var(--muted)}}.compare-row.head strong{{color:var(--ink)}}.relation-text{{font-size:17px;line-height:1.9;margin:26px 0}}.stages{{display:grid;grid-template-columns:1fr 1fr;gap:16px}}.stage-card>small{{color:var(--accent)}}.stage-card h3{{font-size:26px;margin:12px 0}}.stage-card>strong{{font-size:40px}}.stage-card>strong span{{font-size:13px}}.stage-card p{{line-height:1.8;color:var(--muted)}}.stage-facts{{display:flex;gap:12px;flex-wrap:wrap;font-size:12px}}.stage-words{{border-top:1px solid var(--line);padding-top:12px}}.word-pills{{display:flex;flex-wrap:wrap;gap:10px}}.word-pill{{display:inline-flex;align-items:center;gap:8px;background:var(--soft);padding:9px 12px;border-radius:8px}}.word-pill small{{color:var(--muted)}}.event-list,.word-list,.repeated{{list-style:none;padding:0;margin:16px 0 0}}.event-list li,.word-list li,.repeated li{{display:flex;justify-content:space-between;align-items:center;gap:14px;padding:13px 0;border-bottom:1px solid var(--line);line-height:1.6}}.event-list small,.word-list small,.repeated small{{color:var(--muted)}}.repeated span{{overflow-wrap:anywhere;white-space:pre-wrap}}.word-cloud{{display:flex;flex-wrap:wrap;align-items:baseline;gap:10px 16px;padding:28px 0;border-top:1px solid var(--line);border-bottom:1px solid var(--line)}}.cloud-word{{border:0;background:transparent;padding:4px;color:var(--ink);line-height:1.2;min-height:44px;max-width:100%;overflow-wrap:anywhere}}.cloud-word:nth-child(4n+1){{color:var(--accent)}}.cloud-word:nth-child(4n){{color:#8a8e9d}}.cloud-word:hover{{background:var(--soft)}}.word-readout{{margin-top:20px;padding:20px;background:var(--card);border:1px solid var(--line);border-radius:12px;min-height:110px}}.word-readout strong{{font-size:20px}}.word-readout p{{margin:10px 0 0;line-height:1.8;color:var(--muted);white-space:pre-wrap}}.two-columns{{display:grid;grid-template-columns:1fr 1fr;gap:16px}}.topic-title{{display:flex;justify-content:space-between;align-items:start;gap:16px}}.topic-title>strong{{font-size:30px;color:var(--accent)}}.topic-title>strong small{{font-size:12px}}.topic-card>p{{color:var(--muted);line-height:1.8}}.topic-keywords{{color:var(--accent)!important}}.topic-timeline{{border-top:1px solid var(--line)}}.timeline-row{{display:grid;grid-template-columns:70px 1fr 70px;gap:16px;padding:15px 4px;border-bottom:1px solid var(--line)}}.timeline-row strong{{color:var(--accent)}}.timeline-row b{{text-align:right}}.emojis{{display:flex;flex-wrap:wrap;gap:10px}}.emoji{{display:flex;align-items:center;gap:7px;background:var(--soft);padding:9px 12px;border-radius:8px}}.emoji small{{color:var(--muted)}}.record-hero{{background:var(--night);color:#f4f5fb;padding:30px;border-radius:16px;margin-bottom:16px}}.record-hero>span{{color:#c6cdec}}.record-hero>strong{{display:block;font-size:52px;margin:14px 0;color:#f4f5fb}}.record-hero>strong small{{font-size:16px}}.record-hero>p{{margin:0;color:#d4d8eb}}.memories{{display:grid;grid-template-columns:1fr 1fr;gap:14px}}.memory{{min-width:0}}.memory small{{color:var(--accent)}}.memory p{{margin:14px 0;line-height:1.8;overflow-wrap:anywhere;white-space:pre-wrap}}.memory footer{{font-size:12px;color:var(--muted)}}.compact-memory{{padding:15px}}.compact-memory p{{font-size:13px}}.special-days{{display:grid;grid-template-columns:1fr 1fr;gap:12px}}.special-day{{margin-top:0}}.special-day small{{color:var(--accent)}}.special-day h3{{margin:10px 0}}.special-day p{{margin:0;color:var(--muted);line-height:1.7}}.quote-grid{{grid-template-columns:1fr 1fr}}.finale{{background:#eef0fa;display:flex;flex-direction:column;justify-content:center}}.finale-copy{{font-size:18px;line-height:2;max-width:760px}}.finale-names{{font-size:30px;font-weight:700;display:flex;gap:18px;align-items:center;margin:20px 0}}.text-button{{align-self:flex-start;border:0;background:var(--accent);color:#fff;padding:12px 18px;border-radius:9px;min-height:44px;margin-top:14px}}.empty{{padding:24px;background:var(--card);border:1px dashed var(--line);border-radius:12px;color:var(--muted);line-height:1.8}}.nav{{position:absolute;left:0;right:0;bottom:0;height:72px;display:grid;grid-template-columns:auto minmax(160px,1fr) auto auto;gap:12px;align-items:center;padding:0 26px;background:#f5f6faed;backdrop-filter:blur(12px);border-top:1px solid var(--line);z-index:10}}.nav button{{border:1px solid var(--line);background:var(--card);color:var(--ink);border-radius:9px;padding:10px 16px;min-height:44px}}.nav button:disabled{{opacity:.35;cursor:default}}.chapter-select{{min-width:0;width:100%;height:44px;border:1px solid var(--line);border-radius:9px;background:var(--card);color:var(--ink);padding:0 12px}}.counter{{font-size:12px;color:var(--muted);min-width:54px;text-align:right}}@media(max-width:760px){{.report{{height:100dvh}}.page{{padding:42px 22px 92px}}.metrics,.metrics.compact{{grid-template-columns:1fr 1fr}}.people,.traits,.stages,.two-columns,.memories,.special-days,.year-calendar{{grid-template-columns:1fr}}.contents{{grid-template-columns:1fr}}.contents-row{{grid-template-columns:54px 1fr auto;padding:16px 8px}}.year-calendar{{grid-template-columns:repeat(2,minmax(0,1fr))}}.nav{{grid-template-columns:auto minmax(100px,1fr) auto;padding:0 12px;gap:8px}}.nav .counter{{display:none}}.nav button{{padding:8px 10px}}.bar-row{{grid-template-columns:62px minmax(0,1fr) 82px;gap:8px;font-size:11px}}.compare-row{{grid-template-columns:1fr 110px 1fr;gap:8px;font-size:12px}}.cover-stats{{gap:18px}}h2{{margin-bottom:22px}}}}@media(max-width:390px){{.year-calendar{{grid-template-columns:1fr}}.metrics,.metrics.compact{{grid-template-columns:1fr 1fr}}.metric{{padding:15px 12px}}.metric strong{{font-size:23px}}}}@media(prefers-reduced-motion:reduce){{.page{{transition:none}}}}@media print{{body{{display:block;background:white}}.report{{width:100%;height:auto;box-shadow:none;overflow:visible}}.page{{position:relative;inset:auto;opacity:1;visibility:visible;transform:none;min-height:95vh;page-break-after:always}}.nav{{display:none}}}}
</style></head><body><main class="report" aria-label="双人年度报告">{''.join(pages)}<nav class="nav" aria-label="报告翻页"><button class="prev">上一页</button><select class="chapter-select" aria-label="跳转报告页面">{options}</select><span class="counter"></span><button class="next">下一页</button></nav></main><script>
(()=>{{const pages=[...document.querySelectorAll('.page')],select=document.querySelector('.chapter-select'),prev=document.querySelector('.prev'),next=document.querySelector('.next'),counter=document.querySelector('.counter');let current=0;function show(index){{current=Math.max(0,Math.min(pages.length-1,index));pages.forEach((page,i)=>page.classList.toggle('active',i===current));select.value=String(current);prev.disabled=current===0;next.disabled=current===pages.length-1;counter.textContent=String(current+1).padStart(2,'0')+' / '+String(pages.length).padStart(2,'0');document.title=pages[current].dataset.title+' · 双人年度报告';pages[current].scrollTop=0}}prev.addEventListener('click',()=>show(current-1));next.addEventListener('click',()=>show(current+1));select.addEventListener('change',()=>show(Number(select.value)));document.querySelectorAll('[data-goto]').forEach(button=>button.addEventListener('click',()=>show(Number(button.dataset.goto))));document.querySelectorAll('.cloud-word').forEach(button=>button.addEventListener('click',()=>{{const readout=document.querySelector('.word-readout');readout.querySelector('strong').textContent=button.dataset.word+' · '+button.dataset.count+' 次';readout.querySelector('p').textContent='双方使用：'+button.dataset.self+' / '+button.dataset.friend+' 次'+(button.dataset.sample?'\\n'+button.dataset.sample:'')}}));document.addEventListener('keydown',event=>{{if(event.target.matches('select,input,textarea'))return;if(['ArrowRight','PageDown',' '].includes(event.key)){{event.preventDefault();show(current+1)}}if(['ArrowLeft','PageUp'].includes(event.key)){{event.preventDefault();show(current-1)}}if(event.key==='Home')show(0);if(event.key==='End')show(pages.length-1)}});show(0)}})();
</script></body></html>'''
    return html


def download_headers(summary):
    filename = f"{summary['year']}-{summary['selfName']}-{summary['friendName']}-双人年度报告.html"
    fallback = f"friend-annual-{summary['year']}.html"
    return {'Content-Disposition': f"attachment; filename=\"{fallback}\"; filename*=UTF-8''{quote(filename)}"}
