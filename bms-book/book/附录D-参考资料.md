# 附录 D 参考资料

本书优先引用官方仓库、官方文档、开放获取资料与 BMS-Z 的实验记录。访问日期：2026-10-22。

## D.1 BMS-Z

1. 上游仓库：https://github.com/zhuguang-ZFG/BMS-Z
2. 在线站：https://zhuguang-zfg.github.io/BMS-Z/
3. 阶段教程：https://github.com/zhuguang-ZFG/BMS-Z/tree/main/docs/stages
4. 共学：https://github.com/zhuguang-ZFG/BMS-Z/tree/main/docs/共学
5. 代码：https://github.com/zhuguang-ZFG/BMS-Z/tree/main/code
6. 电路详解：https://github.com/zhuguang-ZFG/BMS-Z/tree/main/docs/circuits
7. 参数速查卡：https://github.com/zhuguang-ZFG/BMS-Z/blob/main/docs/参数速查卡.md
8. 比喻地图：https://github.com/zhuguang-ZFG/BMS-Z/blob/main/docs/比喻地图.md
9. 书籍清单：https://github.com/zhuguang-ZFG/BMS-Z/blob/main/BMS书籍清单.md
10. 本书与教程按仓库相对路径关联，克隆位置不限。

## D.2 开源项目

11. foxBMS 2：https://github.com/foxBMS/foxbms-2
12. foxBMS data-exchange 文档（v1.12.0 冻结快照）：https://github.com/foxBMS/foxbms-2/blob/73dbde670f7e9ec59afc33855bcf27576bd874de/docs/software/modules/engine/database/database.rst
13. OSHWA DE000128：https://certification.oshwa.org/de000128.html
14. SmartBMS：https://github.com/Green-bms/SmartBMS
15. OSHWA IT000007（GreenBMS / SmartBMS）：https://certification.oshwa.org/it000007.html
16. diyBMS：https://github.com/stuartpittaway/diyBMS
17. esphome-jk-bms：https://github.com/syssi/esphome-jk-bms
18. PyBaMM：https://github.com/pybamm-team/PyBaMM
19. PyBaMM 文档：https://docs.pybamm.org/en/stable/
20. LibreSolar BMS：https://github.com/LibreSolar/bms-firmware

## D.3 课程与开放资料

21. ECE5720 Battery Management and Control：http://mocha-java.uccs.edu/ECE5720/index.html
22. ECE5710 Modeling, Simulation, and Identification：http://mocha-java.uccs.edu/ECE5710/index.html
23. IntechOpen, *Battery Management System for Electric Drive Vehicles*：https://www.intechopen.com/chapters/49272
24. Battery University：https://batteryuniversity.com/
25. Battery Archive（公开电池数据集）：https://batteryarchive.org/
26. AlterWL/Battery_SOC_Estimation（EKF 工程参考）：https://github.com/AlterWL/Battery_SOC_Estimation
27. Plett BMS 课程页：http://mocha-java.uccs.edu/BMS1

## D.3.1 开源课程与课程代码

- MathWorks Teaching Resources, *Battery Systems*（BSD-3-Clause）：https://github.com/MathWorks-Teaching-Resources/Battery-Systems 。交互脚本覆盖 pack 设计、电芯模型、热模型、BMS 与 SOC。
- leadacid, *Algorithms for Battery Management Systems*：https://github.com/leadacid/Algorithms-for-Battery-Management-Systems 。课程代码仓库未标许可证，只读结构与练习，不复用代码。
- 课程页与代码仓库的许可分别核对；仓库没有 LICENSE 时，按“只读思路”处理，不把代码搬进产品。

## D.4 标准

28. UN 38.3（锂电池运输测试）
29. IEC 62619（工业锂二次电池安全）
30. UL 1973（固定式储能电池安全）
31. ISO 26262 / GB/T 34590（道路车辆功能安全）
32. IEC 61508（通用功能安全）
33. ISO/SAE 21434（道路车辆网络安全）
34. IEC 62443（工业自动化网络安全）
35. GB 38031（动力电池安全要求，含热扩散条款）
36. GB 18384（电动汽车安全要求，绝缘电阻与主动放电）
37. GB/T 34131（电力储能用电池管理系统）
38. [GB/T 38661-2020《电动汽车用电池管理系统技术条件》](https://std.samr.gov.cn/gb/search/gbDetailed?id=A24AF19F41115C2EE05397BE0A0A5E0D)（现行）

    QC/T 897-2011 同名标准已废止（2023-12-12）；官方状态页未说明二者为直接替代关系。
39. [GB/T 27930-2023《非车载传导式充电机与电动汽车之间的数字通信协议》](https://openstd.samr.gov.cn/bzgk/std/newGbInfo?hcno=6ECF725CD2BCCA2819082279F6B2E243)
40. GB/T 32960（车载终端与平台数据交换）
41. [ISO 14229-1:2026 Road vehicles — Unified diagnostic services — Part 1: Application layer](https://www.iso.org/standard/87962.html)（现行版；正文需按项目采用版本核对）
42. ISO 15031-6（诊断故障码 DTC 格式）
43. SAE J2464（电池系统安全与滥用测试；不作为本书 HPPC 方法出处）

## D.5 商业教材

44. G. L. Plett, *Battery Management Systems*, Vol. I–III, Artech House.
45. D. Andrea, *Battery Management Systems for Large Lithium-Ion Battery Packs*, Artech House.
46. H. J. Bergveld et al., *Battery Management Systems: Design by Modelling*, Springer.
47. R. Xiong, *Advanced Battery Management Technologies for Electric Vehicles*, Wiley.
48. 熊瑞，《动力电池管理系统核心算法》，机械工业出版社。

## D.6 引用说明

- 电路基础条目不重复列：本书第 5–6 章（测量链、AFE）用到的运放、基准与稳压背景，与卷 I 第 6、9 章同构；第 11 章 CC-CV 的功率级与卷 I 第 13 章同构。需要电路侧推导时参见卷 I 对应章节，再回到本书看它们在电池包里的工程取舍。
- 书中 BMS-Z 的数字来自其 2026-10-09 的实测/合成记录；不同环境可能有小数位差异。
- 书中对标准的引用是方向性的，**条款号与限值以现行版本原文为准**（如 GB 18384 的绝缘电阻 Ω/V 要求、主动放电时限）。
- 书中代码为教学示例，未经过量产验证。
