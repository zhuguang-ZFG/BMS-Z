"""Adapt approved chapter authoring into the existing video pipeline."""
from __future__ import annotations

import copy
import json
from datetime import datetime, timezone

import common
import lesson_review

LESSON_PROFILES = {
    'I-C00-L01-current-loop': {
        'no': 1, 'motion_profile': 'current-loop',
        'body_series_line': '小电讲电路 · 卷一 · 第0章 · 第1讲',
        'cta': '下一讲：欧姆定律与串联电压降',
    },
    'I-C00-L02-series-drop': {
        'no': 2, 'motion_profile': 'series-drop-v1',
        'body_series_line': '小电讲电路 · 卷一 · 第0章 · 第2讲',
        'cta': '下一讲：空载分压公式怎么来',
    },
    'I-C00-L03-open-divider': {
        'no': 3, 'motion_profile': 'open-divider-v1',
        'body_series_line': '小电讲电路 · 卷一 · 第0章 · 第3讲',
        'cta': '下一讲：接上负载，6 V 为何变 4 V',
    },
    'I-C00-L04-loaded-divider': {
        'no': 4, 'motion_profile': 'loaded-divider-v1',
        'body_series_line': '小电讲电路 · 卷一 · 第0章 · 第4讲',
        'cta': '下一讲：挪动黑表笔，重新认识参考地',
    },
    'I-C00-L05-reference-ground': {
        'no': 5, 'motion_profile': 'reference-ground-v1',
        'body_series_line': '小电讲电路 · 卷一 · 第0章 · 第5讲',
        'cta': '下一讲：恒压源与恒流源各在说什么',
    },
}


def adapt(source):
    lesson_review.validate(source)
    if not source['approval']['content']['confirmed']:
        raise ValueError('Chapter lesson requires content approval before production')
    profile = LESSON_PROFILES.get(source['slug'])
    if profile is None:
        raise NotImplementedError(f"No production motion profile for {source['slug']}")
    is_series_drop = source['slug'] == 'I-C00-L02-series-drop'
    is_divider = source['slug'] == 'I-C00-L03-open-divider'
    is_loaded = source['slug'] == 'I-C00-L04-loaded-divider'
    is_ground = source['slug'] == 'I-C00-L05-reference-ground'
    result = copy.deepcopy(source)
    result.update(kind='chapter-lesson', no=profile['no'], series='从模拟电路到 BMS · 逐章精讲',
                  stage_doc=source['source_book'], bgm='neutral', rate='+4%',
                  master_gain_db=source['delivery'].get('master_gain_db', -0.9 if is_series_drop else -1.0),
                  voice_processing='sapi-gentle',
                  speech_timing='sapi', motion_profile=profile['motion_profile'],
                  sound_design='warm-notebook-v1',
                  body_series_line=profile['body_series_line'], cta=profile['cta'])
    result['visual_system'] = {
        'style_id':'FH-022', 'style_name':'Notebook Margin Cartoon',
        'palette':['C-06','C-27','C-29'],
        'direction':'象牙纸与孔雀蓝电路，金色电流，赭石能量；标号、参数、单位常驻。'}
    if is_ground:
        result.update(
            bilibili_title=f"{source['title']}｜卷一第0章第5讲｜{source['owner']}",
            bilibili_intro=(
                '红表笔接正极、黑表笔接负极，理想 9 V 电池读正 9 V；只交换表笔，读数为什么会变成负 9 V？'
                '接着把“地”当作参考点来读图，再沿着闭合回路追一段教学示意的回流压降，'
                '最后把 100 mV 放到 12 位 ADC 的理想刻度上估算。数值均标明模型前提，不代表板级实测。'
            ),
            bilibili_tags=['模拟电路', '电路基础', '电压测量', '参考地', '电路回流',
                           'ADC', '欧姆定律', '科学科普', '电子工程', source['owner']],
        )
    elif is_loaded:
        result.update(
            bilibili_title=f"{source['title']}｜卷一第0章第4讲｜{source['owner']}",
            bilibili_intro=('红表笔按在 B，黑表笔按在 C。合上负载开关，为什么表头从 6 V 降到 4 V，'
                            '电源电流却增加了？跟着三支箭头算一遍，再把负载换成 100 kΩ，预报新的读数。'),
            bilibili_tags=['模拟电路', '电路基础', '分压器', '并联电路', '戴维南定理',
                           '万用表', '电路仿真', '科学科普', '电子工程', source['owner']],
        )
    elif is_divider:
        result.update(
            bilibili_title=f"{source['title']}｜卷一第0章第3讲｜{source['owner']}",
            bilibili_intro=(
                '两个空着的接线柱，电压表会读零吗？沿着 5 V 电源和两只电阻找一遍，'
                '从表笔落点推出空载分压公式。\n\n'
                '把 1 kΩ 和 4 kΩ 同时翻倍，先猜回路电流，再猜输出电压。'
                '所有数值按理想直流稳态模型计算。'),
            bilibili_tags=['模拟电路', '电路基础', '分压器', '欧姆定律', '串联电路',
                           '电压测量', '万用表', '科学科普', '电子工程', source['owner']],
        )
    elif not is_series_drop:
        result.update(
            bilibili_title=f"{source['title']}｜卷一第0章第1讲｜{source['owner']}",
            bilibili_intro=(
                '电流先过 1 kΩ，再过 4 kΩ。沿着回路选三处，你猜哪处的电流最小？\n\n'
                '跟着笔在纸上走一圈，再把表笔跨到电阻两端。同一个 5 V 回路里，'
                '我们会看三处电流、两段压降，还会交换电阻的位置验证你的判断。'
                '片中读数来自理想直流稳态模型。'
            ),
            bilibili_tags=['模拟电路', '电路基础', '串联电路', '电流', '欧姆定律',
                           '电压降', '电子工程', '科学科普', 'BMS', source['owner']],
        )
    else:
        result.update(
            bilibili_title=f"{source['title']}｜卷一第0章第2讲｜{source['owner']}",
            bilibili_intro=(
                '同一个中点 B，红黑表笔换个落点，读数会一样吗？'
                '我们沿用 5 V、1 kΩ 和 4 kΩ 的串联回路，先算整圈电流，再把压降逐段算清。\n\n'
                '接着把直流电压表跨到 A—B、B—C，再交换表笔看负号从哪来。'
                '最后只改 R2 为 9 kΩ，重算电流与读数。全片按理想直流稳态模型计算；'
                '不代表实测，理想表不加载，当前 B 点没有额外负载。'
            ),
            bilibili_tags=['模拟电路', '电路基础', '欧姆定律', '串联电路', '电压降',
                           '电压测量', '万用表', '科学科普', '电子工程', source['owner']],
        )
    neural = source.get('delivery',{}).get('voice_engine') == 'kokoro'
    if neural:
        if not source.get('approval',{}).get('voice',{}).get('confirmed'):
            raise ValueError('New voice requires the user audition choice')
        result.update(speech_timing='kokoro', voice_processing='none',
                      rate=source['delivery']['voice_rate'])
    for segment in result['segments']:
        for beat in segment['beats']:
            beat['lesson'] = {k:copy.deepcopy(v) for k,v in beat.items() if k != 'vo'}
            beat['lesson']['_course_slug'] = source['slug']
            beat['layout'] = 'lesson'
            beat['voice'] = source['delivery']['voice'] if neural else 'teacher'
            beat['hold'] = beat['pause_after_seconds_planned']
            beat['gap'] = .30
            if is_loaded:
                import loaded_divider_motion
                beat['effects'] = loaded_divider_motion.effects(beat)
            elif is_ground:
                import reference_ground_motion
                beat['effects'] = reference_ground_motion.effects(beat)
            elif is_divider:
                import open_divider_motion
                beat['effects'] = open_divider_motion.effects(beat)
            elif is_series_drop:
                import series_drop_motion
                beat['effects'] = series_drop_motion.effects(beat)
            else:
                import lesson_motion
                beat['effects'] = lesson_motion.effects(beat)
    return result


def approve(reply, slug='I-C00-L01-current-loop'):
    if slug not in LESSON_PROFILES:
        raise ValueError(f'No approval profile for {slug}')
    path = lesson_review.LESSONS / (slug+'.json')
    source = json.loads(path.read_text(encoding='utf-8'))
    lesson_review.validate(source)
    source['approval']['content'] = {
        'confirmed':True, 'user_reply':reply,
        'confirmed_at':datetime.now(timezone.utc).isoformat(),
        'scope':'approved narration, facts, storyboard; proceed with selected stock Mandarin voice/rate'}
    path.write_text(json.dumps(source,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    return source


if __name__ == '__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--approve', required=True)
    parser.add_argument('--slug', default='I-C00-L01-current-loop')
    args=parser.parse_args()
    result=adapt(approve(args.approve,args.slug))
    print(json.dumps({'slug':result['slug'],'kind':result['kind'],
                      'beats':sum(len(s['beats']) for s in result['segments'])},ensure_ascii=False))
