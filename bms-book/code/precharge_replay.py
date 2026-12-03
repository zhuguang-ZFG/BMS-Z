"""Synthetic precharge sequence lab; commands never drive real contactors.

One timestamp covers the coherent measurement/feedback snapshot. An adapter for
real hardware would need per-channel ages, validated sensing, an independent
protection path, contactor ratings and a separate physical safety assessment.
Current sign follows the book: charge positive; thresholds use its magnitude.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import math


def _finite_number(value):
    # bool is an int subclass, but not a valid voltage/current measurement.
    if type(value) not in (int, float):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


@dataclass(frozen=True)
class Config:
    delta_v: float = 5.0
    current_a: float = 0.5
    age_ms: int = 100
    precharge_ms: int = 500
    feedback_ms: int = 50
    overlap_ms: int = 20
    minimum_rise_v: float = 5.0
    initial_bus_fraction: float = 0.1

    def __post_init__(self):
        for name in ('delta_v', 'current_a', 'minimum_rise_v'):
            value = getattr(self, name)
            if not _finite_number(value) or value <= 0:
                raise ValueError(f'{name} must be finite and positive')
        for name in ('age_ms', 'precharge_ms', 'feedback_ms', 'overlap_ms'):
            value = getattr(self, name)
            if type(value) is not int or value <= 0:
                raise ValueError(f'{name} must be a positive integer in ms')
        if not _finite_number(self.initial_bus_fraction) or not 0 < self.initial_bus_fraction < 1:
            raise ValueError('initial_bus_fraction must be between zero and one')


@dataclass(frozen=True)
class Sample:
    at_ms: int
    pack_v: float = 48.0
    bus_v: float = 0.0
    current_a: float = 0.0
    valid: bool = True
    protection_ok: bool = True
    open_wire: bool = False
    main_closed: bool = False
    precharge_closed: bool = False


class Controller:
    """Teaching state machine with explicit sampled deadlines and first fault.

    Deadline equality means timeout. Voltage/current threshold equality fails
    the closing gate (strict less-than). Fault reset requires request off,
    healthy fresh data and both auxiliary contacts reporting open. That is
    feedback agreement, not a proof of galvanic isolation or absence of welds.
    """

    def __init__(self, config: Config | None = None):
        self.config = config if config is not None else Config()
        self.state = 'IDLE'
        self.main_on = self.precharge_on = False
        self.snapshot = None
        self.last_ms = None
        self.start_ms = self.stage_ms = 0
        self.confirmed_ms = None
        self.precharge_confirmed_ms = None
        self.initial_bus_v = 0.0

    def _fault(self, reason, now_ms, sample):
        if self.snapshot is None:
            self.snapshot = {'reason': reason, 'now_ms': now_ms,
                             'state': self.state, 'sample': asdict(sample)}
        self.state = 'FAULT'
        self.main_on = self.precharge_on = False

    def tick(self, now_ms: int, sample: Sample, *, request=True, reset=False):
        if type(now_ms) is not int or now_ms < 0 or (
                self.last_ms is not None and now_ms <= self.last_ms):
            raise ValueError('tick time must be nonnegative integer ms, strictly increasing')
        if type(request) is not bool or type(reset) is not bool:
            raise ValueError('request and reset must be boolean')
        self.last_ms = now_ms
        c = self.config
        bad = None
        if any(type(getattr(sample, key)) is not bool for key in
               ('valid', 'protection_ok', 'open_wire', 'main_closed', 'precharge_closed')):
            bad = 'invalid_flags'
        elif type(sample.at_ms) is not int or sample.at_ms < 0 or sample.at_ms > now_ms:
            bad = 'invalid_timestamp'
        elif not sample.valid or not all(_finite_number(v) for v in
                                        (sample.pack_v, sample.bus_v, sample.current_a)):
            bad = 'invalid_measurement'
        elif now_ms - sample.at_ms >= c.age_ms:
            bad = 'stale_measurement'
        elif sample.pack_v <= 0 or sample.bus_v < 0 or sample.bus_v > sample.pack_v:
            bad = 'voltage_plausibility'
        elif sample.open_wire:
            bad = 'open_wire'
        elif not sample.protection_ok:
            bad = 'protection'

        if self.state == 'FAULT':
            if (reset and not request and bad is None
                    and sample.at_ms > self.snapshot['now_ms'] and not (
                    sample.main_closed or sample.precharge_closed)):
                self.state = 'IDLE'
                self.snapshot = None
            return self.result(now_ms)
        if bad:
            self._fault(bad, now_ms, sample)
            return self.result(now_ms)
        if self.state != 'IDLE' and not request:
            self._fault('request_removed', now_ms, sample)
        elif self.state == 'IDLE':
            if sample.main_closed or sample.precharge_closed:
                self._fault('unexpected_closed_feedback', now_ms, sample)
            elif request:
                if sample.bus_v > c.initial_bus_fraction * sample.pack_v:
                    self._fault('initial_live_bus', now_ms, sample)
                elif abs(sample.current_a) >= c.current_a:
                    self._fault('initial_current', now_ms, sample)
                else:
                    self.state = 'PRECHARGE'
                    self.precharge_on = True
                    self.start_ms = now_ms
                    self.precharge_confirmed_ms = None
                    self.initial_bus_v = sample.bus_v
        elif self.state == 'PRECHARGE':
            if sample.main_closed:
                self._fault('unexpected_main_feedback', now_ms, sample)
            elif now_ms - self.start_ms >= c.precharge_ms:
                self._fault('precharge_timeout', now_ms, sample)
            elif self.precharge_confirmed_ms is None and now_ms - self.start_ms >= c.feedback_ms:
                self._fault('precharge_close_feedback_timeout', now_ms, sample)
            elif self.precharge_confirmed_ms is not None and not sample.precharge_closed:
                self._fault('precharge_feedback_lost', now_ms, sample)
            else:
                if (self.precharge_confirmed_ms is None and sample.precharge_closed
                        and sample.at_ms > self.start_ms):
                    self.precharge_confirmed_ms = now_ms
                if (self.precharge_confirmed_ms is not None
                  and sample.at_ms > self.start_ms
                  and sample.pack_v - sample.bus_v < c.delta_v
                  and abs(sample.current_a) < c.current_a
                  and sample.bus_v - self.initial_bus_v >= c.minimum_rise_v):
                    self.state = 'CLOSING'
                    self.main_on = True
                    self.stage_ms = now_ms
                    self.confirmed_ms = None
        elif self.state == 'CLOSING':
            if not sample.precharge_closed:
                self._fault('precharge_feedback_lost', now_ms, sample)
            elif sample.pack_v - sample.bus_v >= c.delta_v or abs(sample.current_a) >= c.current_a:
                self._fault('transfer_condition_lost', now_ms, sample)
            elif self.confirmed_ms is None:
                if now_ms - self.stage_ms >= c.feedback_ms:
                    self._fault('main_close_feedback_timeout', now_ms, sample)
                elif sample.main_closed and sample.at_ms > self.stage_ms:
                    self.confirmed_ms = now_ms
            elif not sample.main_closed:
                self._fault('main_feedback_lost', now_ms, sample)
            elif now_ms - self.confirmed_ms >= c.overlap_ms:
                self.state = 'OPENING'
                self.precharge_on = False
                self.stage_ms = now_ms
        elif self.state == 'OPENING':
            if not sample.main_closed:
                self._fault('main_feedback_lost', now_ms, sample)
            elif sample.pack_v - sample.bus_v >= c.delta_v or abs(sample.current_a) >= c.current_a:
                self._fault('transfer_condition_lost', now_ms, sample)
            elif now_ms - self.stage_ms >= c.feedback_ms:
                self._fault('precharge_open_feedback_timeout', now_ms, sample)
            elif not sample.precharge_closed and sample.at_ms > self.stage_ms:
                self.state = 'READY'
        elif self.state == 'READY':
            if not sample.main_closed or sample.precharge_closed:
                self._fault('run_feedback_mismatch', now_ms, sample)
        return self.result(now_ms)

    def result(self, now_ms):
        return {'now_ms': now_ms, 'state': self.state, 'main_on': self.main_on,
                'precharge_on': self.precharge_on,
                'reason': self.snapshot['reason'] if self.snapshot else ''}


def scenarios():
    def point(t, **kw):
        return t, Sample(t, **kw), {}

    start = point(0)
    waiting = point(20, bus_v=20, current_a=1, precharge_closed=True)
    gate = point(100, bus_v=44, current_a=.4, precharge_closed=True)
    normal = [start, waiting, gate,
              point(110, bus_v=47, main_closed=True, precharge_closed=True),
              point(130, bus_v=48, main_closed=True, precharge_closed=True),
              point(140, bus_v=48, main_closed=True)]
    return {
        'normal': normal,
        'voltage_equal': [start, waiting, point(100, bus_v=43, current_a=.4, precharge_closed=True)],
        'voltage_above_delta': [start, waiting, point(100, bus_v=42.99, current_a=.4, precharge_closed=True)],
        'current_equal': [start, waiting, point(100, bus_v=44, current_a=.5, precharge_closed=True)],
        'current_above': [start, waiting, point(100, bus_v=44, current_a=.51, precharge_closed=True)],
        'invalid': [start, point(20, valid=False)],
        'stale': [start, (100, Sample(0), {})],
        'before_timeout': [start, waiting, point(499, bus_v=44, current_a=.4, precharge_closed=True)],
        'at_timeout': [start, waiting, point(500, bus_v=44, current_a=.4, precharge_closed=True)],
        'open_wire': [start, waiting, point(30, open_wire=True)],
        'main_no_feedback': [start, waiting, gate, point(150, bus_v=47, precharge_closed=True)],
        'precharge_stuck': normal[:-1] + [point(180, bus_v=48, main_closed=True, precharge_closed=True)],
        'reset_retry': [start, point(20, open_wire=True),
                        (30, Sample(30), {'request': False, 'reset': True}),
                        point(40)],
    }


def build_report():
    rows = []
    for name, sequence in scenarios().items():
        controller = Controller()
        trace = [controller.tick(t, sample, **flags) for t, sample, flags in sequence]
        rows.append({'scenario': name, 'trace': trace, 'final': trace[-1],
                     'snapshot': controller.snapshot})
    return {'schema': 1, 'kind': 'synthetic sequence replay, not hardware validation',
            'config': asdict(Config()), 'rows': rows}


def render_markdown(report):
    states = {'IDLE': '待机', 'PRECHARGE': '预充中', 'CLOSING': '待主触点确认',
              'OPENING': '待预充断开', 'READY': '就绪', 'FAULT': '故障'}
    cases = {'normal': '正常', 'voltage_equal': '压差等于门槛',
             'voltage_above_delta': '压差高于门槛', 'current_equal': '电流等于门槛',
             'current_above': '电流高于门槛', 'invalid': '无效采样', 'stale': '过期采样',
             'before_timeout': '超时前通过', 'at_timeout': '恰到超时', 'open_wire': '采样断线',
             'main_no_feedback': '主触点未确认', 'precharge_stuck': '预充未断开',
             'reset_retry': '复位后重试'}
    reasons = {'': '—', 'invalid_measurement': '采样无效', 'stale_measurement': '采样过期',
               'precharge_timeout': '预充超时', 'open_wire': '采样断线',
               'main_close_feedback_timeout': '主触点闭合反馈超时',
               'precharge_open_feedback_timeout': '预充断开反馈超时'}
    c = report['config']
    lines = [f"教学配置：压差严格小于 {c['delta_v']:g} V，电流幅值严格小于 {c['current_a']:g} A；"
             f"采样年龄达到 {c['age_ms']} ms 即过期，预充达到 {c['precharge_ms']} ms 即超时。"
             f"反馈期限 {c['feedback_ms']} ms；主接触器确认后重叠 {c['overlap_ms']} ms 再断预充。",
             '', '**表 22-6**　预充边界与连续故障回放（合成输入）', '', '| 回放 | 时刻 / ms | 状态 | K1 / K2 | 原因 |',
             '|---|---:|---|---|---|']
    for row in report['rows']:
        f = row['final']
        lines.append(f"| {cases[row['scenario']]} | {f['now_ms']} | {states[f['state']]} | "
                     f"{int(f['main_on'])} / {int(f['precharge_on'])} | {reasons[f['reason']]} |")
    lines += ['', '表中 K1／K2 是命令（1 为合、0 为断）；中文标签仅用于阅读，JSON 保留原始场景、状态和原因代码。']
    lines += ['', '**先判断再核对**：正常回放何时合 K1、何时断 K2、何时进入 READY？', '',
              '<details><summary>核对回放答案</summary>', '']
    trace = report['rows'][0]['trace']
    for event in trace:
        lines.append(f"- {event['now_ms']} ms：{event['state']}，K1={int(event['main_on'])}，K2={int(event['precharge_on'])}。")
    lines += ['', '命令与反馈分开；断开命令发出后仍需等待反馈。', '', '</details>']
    return '\n'.join(lines)


def main():
    import argparse
    from pathlib import Path
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--out', type=Path)
    args = parser.parse_args()
    report = build_report()
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(render_markdown(report))


if __name__ == '__main__':
    main()
