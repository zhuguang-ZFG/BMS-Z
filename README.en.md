# BMS-Z

[中文](README.md) | **English**

An open, Chinese-language learning handbook for battery management systems (BMS). It starts from a single cell and a protection board, then moves through sensing, state estimation, communication, and engineering verification. The material includes animated circuit figures, an original companion book, and experiments that run on a PC.

[![tests](https://github.com/zhuguang-ZFG/BMS-Z/actions/workflows/tests.yml/badge.svg)](https://github.com/zhuguang-ZFG/BMS-Z/actions/workflows/tests.yml)
[![links](https://github.com/zhuguang-ZFG/BMS-Z/actions/workflows/links.yml/badge.svg)](https://github.com/zhuguang-ZFG/BMS-Z/actions/workflows/links.yml)
[![License: docs CC BY-SA 4.0 · code MIT](https://img.shields.io/badge/license-CC%20BY--SA%204.0%20%C2%B7%20MIT-blue)](#license)

> The primary text is Chinese. This page is an English entry point for readers who want to evaluate, cite, or navigate the project; it is not a full translation.

**Follow updates**: [Bilibili · 小电讲电路](https://space.bilibili.com/409227896) (short circuit animations and chapter-by-chapter lessons) · WeChat Official Account **SiAi小宇宙** (search in WeChat, reply 「路线」 for the learning roadmap).

## What this is

BMS-Z is the source of the two-volume open book **_From Analog Circuits to BMS_**:

- **Volume I — _The Road to Analog Circuits_** (19 chapters): from Ohm's law and RC circuits to op-amps, references, PCB design, and troubleshooting.
- **Volume II — _BMS in Practice: From a Single Cell to a Chain of Evidence_** (32 chapters + appendices A–E): protection boards, AFE sampling, SOC/SOH/SOP, balancing, CAN/Modbus, UDS diagnostics, high-voltage safety, and functional safety. Each chapter uses a driving question, a reproducible number, and an exercise.

The repository also contains:

- a 24-lesson zero-basics course built around one virtual 4S pack;
- 8 stage guides (stages 0–7; stage 7 is the BMS × AI continuation);
- 183 animated circuit figures;
- an 8-episode video series (7 main episodes + 1 sequel) with portrait versions and short clips;
- three PC-runnable code packages (`soc`, `protocol`, `firmware`).

## Start here

| I want to… | Go to |
|---|---|
| Read online | [Documentation site](https://zhuguang-zfg.github.io/BMS-Z/) |
| Read offline | [Downloads](https://zhuguang-zfg.github.io/BMS-Z/downloads/) (HTML / PDF / EPUB, two volumes and combined editions) |
| Start from zero | [24-lesson course](docs/course/index.md) (Chinese) |
| Pick a route by goal | [Route by goal](docs/stages/按目标选路线.md) (Chinese) |
| Read the companion book | [Volume II](bms-book/README.md) · [Volume I](analog/README.md) (Chinese) |
| Watch on Bilibili | [小电讲电路](https://space.bilibili.com/409227896) |
| Follow the WeChat account | **SiAi小宇宙** (search in WeChat; reply 「路线」 for the learning roadmap) |
| Run code | [Code packages](code/README.md) |
| Ask or contribute | [Discussions](https://github.com/zhuguang-ZFG/BMS-Z/discussions) · [Contributing](CONTRIBUTING.md) |

The documentation site and the books are built from this repository with `python book/build.py all`.

## Scope, safety, and verification

This is **learning material, not a product design specification or a safety certification**.

- Battery abuse can cause fire or explosion. The DIY content is intended for study and low-voltage experiments only. It **must not** be used for life-safety, grid-connected, automotive, or unattended applications. High-voltage work must be performed by qualified personnel under local regulations.
- All thresholds, delays, and parameters in the text are illustrative or typical values. Real designs must follow the cell/IC datasheets and the applicable standards (for example GB/T 38661, GB/T 39086, UL 1973, IEC 62619, UN 38.3).
- CI verifies the build, internal links and anchors, structural and figure conventions, and the bundled demo tests. It does **not** prove that every technical claim has been independently reproduced or certified. Chapter-level accuracy is maintained through source anchors, errata, and reader reports.
- English-language issues and discussion posts are welcome; maintainers reply in Chinese or English.

## License

- **Documentation** (`docs/`, the books, `README*`): [CC BY-SA 4.0](LICENSE)
- **Code** (`code/`, `challenges/`): [MIT](LICENSE)
- Third-party material is listed in [LICENSE](LICENSE) and [analog/CREDITS.md](analog/CREDITS.md).

If you cite the series, use the metadata in [CITATION.cff](CITATION.cff).
