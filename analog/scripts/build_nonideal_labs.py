"""Generate/check nonideal experiment data and chapter tables from shared configs."""
import argparse
import json
from pathlib import Path
import re

from nonideal_lab_model import build_report, reference_csv

ROOT = Path(__file__).resolve().parents[1]
IDS = ('probe-loading', 'opamp-limits')


def render_markdown(report):
    c = report['config']
    if report['kind'] == 'probe-loading':
        lines = [f"参考模型：源阻抗 {c['source_ohm']/1000:g} kΩ，示波器输入 {c['scope_ohm']/1e6:g} MΩ ∥ {c['scope_farad']*1e12:g} pF。",
            '', '| 接法 | 频率 / Hz | 节点实际增益 | 倍率修正后显示增益 | 显示相对节点误差 |',
            '|---|---:|---:|---:|---:|']
        for r in report['rows']:
            lines.append(f"| {r['case']} | {r['frequency_hz']:g} | {r['node_gain']:.4f} | {r['indicated_gain']:.4f} | {r['indication_error_percent']:+.2f}% |")
        matched = next(case for case in c['cases'] if case['name'] == 'matched')
        lines += ['', '**自检与答案**：倍率已设对，为什么仍会量错？补偿失配会使显示值偏离被测节点；即使补偿匹配，探头仍给节点加了负载。',
            f"本例匹配条件 Rtip×Ctip = Rin×Cin，Ctip = **{matched['tip_farad']*1e12:.6f} pF**。匹配只令分压比不随频率变，不消除节点加载。"]
    else:
        lines = [f"参考模型：单极点 {c['pole_hz']/1000:g} kHz，压摆率 {c['slew_v_s']/1e6:g} V/µs，偏置 {c['bias_v']:g} V（表内幅度均为峰值）。",
            '', '| 频率 / kHz | 输入峰值 / V | 无压摆限制增益 | 模拟增益 | 线性输出所需斜率 / V/µs | 模拟最大斜率 / V/µs |',
            '|---|---:|---:|---:|---:|---:|']
        for r in report['rows']:
            lines.append(f"| {r['frequency_hz']/1000:g} | {r['amplitude_v']:g} | {r['linear_gain']:.4f} | {r['gain']:.4f} | {r['linear_output_slope_v_s']/1e6:.5f} | {r['max_slope_v_s']/1e6:.5f} |")
        lines += ['', '**自检与答案**：同频率减小幅度后恢复近似正弦，支持哪种解释？支持压摆率受限；单极点线性增益本来不随幅度变化。',
            '先去掉直流偏置，用 Aout/√2 与交流 RMS（AC RMS）比较，再结合波形和最大斜率核对；这个比例相近不能单独证明正弦。不能仅凭峰峰值下降把它判为压摆率，也不能把这组理想化结果当作 LM358 保证值。']
    return '\n'.join(lines)


def expected_artifacts(root=ROOT):
    source = (root / 'scripts/nonideal_lab_model.py').read_text(encoding='utf-8')
    for lab in IDS:
        folder = root / 'assets/labs' / lab
        config = json.loads((folder / 'config.json').read_text(encoding='utf-8'))
        report = build_report(config)
        yield folder / 'simulate.py', source
        yield folder / 'report.json', json.dumps(report, ensure_ascii=False, indent=2) + '\n'
        yield folder / 'reference.csv', reference_csv(report)
    doc = root / 'docs/p8-03-s8-3.md'
    text = doc.read_text(encoding='utf-8')
    for lab in IDS:
        report = build_report(json.loads((root / 'assets/labs' / lab / 'config.json').read_text(encoding='utf-8')))
        pattern = rf'(<!-- evidence:{lab}:start -->\n).*?(\n<!-- evidence:{lab}:end -->)'
        if len(re.findall(pattern, text, flags=re.S)) != 1:
            raise ValueError(f'missing/duplicate evidence marker: {lab}')
        body = render_markdown(report)
        text = re.sub(pattern, lambda m, body=body: m[1] + body + m[2], text, flags=re.S)
    yield doc, text


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    for path, content in expected_artifacts():
        if args.check:
            if not path.exists() or path.read_text(encoding='utf-8') != content:
                raise SystemExit(f'Stale nonideal evidence: {path}; run python analog/scripts/build_nonideal_labs.py')
        else:
            path.write_text(content, encoding='utf-8', newline='\n')
    print('Nonideal model, reference CSV, report and chapter answers agree.')


if __name__ == '__main__':
    main()
