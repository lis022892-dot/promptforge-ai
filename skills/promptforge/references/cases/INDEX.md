# Experiment case library

Dated cards of real generations: prompt points, what the frames
actually showed, the QC verdict, and the lesson. The library exists
so one generation's failure becomes every future generation's
guardrail — lessons feed back into shot `restrictions` and lint
rules instead of being re-learned per project.

Rules:

- File a card for every QC-scored generation:
  `promptforge qc board.json --observations obs.json --case-card references/cases/YYYY-MM-DD-<topic>.md`
- Keep negative cases. A card whose conclusion was later corrected
  stays, with the correction appended — a corrected card is worth
  more than a clean one.
- Observations and expectations are separate fields on every card:
  what the frame showed is evidence; what the plan wanted is not.
- Before repeating a setup, search this index for its failure mode.

| Date | Case | Verdict | Lesson (one line) |
|---|---|---|---|
| 2026-12-06 | 西藏女孩观察式纪录片 (tibetan-girl-documentary) | ready (pass 8 · fail 0) | 结尾离场用「固定机位+逐秒时序+离场截止秒」三件套；慢转场必须写穿窗连续推进句，否则生成端默认匹配硬切 |
| 2026-12-06 | 西藏日照金山 POV (tibetan-pov-golden-mountain) | ready (pass 8 · fail 0) | POV 影子是持机者本人的影子，机位不动影子不出画——离场必须写转身调度，禁止「机位不动+影子自己走出」 |
| 2026-12-07 | 中国古典舞水袖（节拍同步） (chinese-dance-watersleeve) | ready (pass 8 · fail 0) | 音乐片接缝禁用双段生成音频拼接（单源声床）；续拍段同视角同景别；接缝帧差须 ≤2.5×全片中位数 |
| 2026-12-07 | 咖啡厅晨光对白短片 (cafe-morning-dialogue) | ready (待用户终验) | 续拍用真实尾帧锚定图生视频保景别；帧匹配硬切（差 1.81）胜过变形叠化；对白实测窗决定剪辑点 |
| 2026-12-07 | 双人桌边·固定杯子三镜样例 (mug-table-continuity) | ready (Gate A PASS) | 道具状态（位置/朝向/持有者）进状态链、每镜 asset_refs 含全部在场资产；帧率转换后必须反查切点（+8 帧漂移） |
| 2026-12-08 | 牛奶浪慢动作广告镜头 (milk-wave-slow-motion) | Gate A PASS | 排版安全区是后期保证不是提示词保证：预留重构图+时域中值清理；相机漂移用背景互相关实测（23px）不用地平线跟踪 |

Card template: [TEMPLATE.md](TEMPLATE.md).
