# v2 验收结果

日期：2026-11-19。实际运行于本机隔离的 Debian 12 Linux 环境。

| 验收项 | 结果 |
| --- | --- |
| 原 preamble.tex / examstyle.tex | SHA-256 与基线记录一致，未修改 |
| 完整回归 | 79 / 79 通过 |
| Python 语句与分支合并覆盖率 | 96%，高于 80% 门槛 |
| 合法符号 n 方程式 | 校验并实际编译通过，没有豁免 |
| 错误符号式 | ATOMS 非零退出；符号电荷错误也被拦截 |
| 有理由逐条豁免 | 统计并列出文件、行号和 reason；构建显示计数 |
| 空理由、缺理由、悬空/跨文件/多式豁免 | DIRECTIVE 非零退出 |
| 四参数答案 | 答案、考试水平、难度分别交叉比对 |
| 非法考试水平 / 旧数字难度 | 非零退出 |
| 答案数量分布 | 独立统计 A/B/C/D，max-spread 可调 |
| 考试水平分值分布 | Decimal 加权；必须指定 JSON profile 或目标比例 |
| 考试水平超差、未知/重复/缺失分值 | 非零退出；拒绝父题与小问双计 |
| 比例配置 | 化工概论与大学化学分别在 JSON 中；默认 ±8 个百分点，可调 |
| 多列网格 | 17 题自动分为 9+8，两组均为题号/答案/考试水平三行 |
| 详细解析框 | 原 jx 样式；完整四字段标题，正文可跨页 |
| 未定义命令 / 缺字形 / 溢出框 | 分别实际编译并被门禁拦截 |
| 两个最终样张 | 两遍编译的错误、缺字形、Overfull hbox 汇总均为 0 |
| ctex / xeCJK | recorder 没有加载记录 |
| PNG | 综合样张 3 页，网格样张 5 页，均已渲染并逐页检查 |

环境：Python 3.11.2、SymPy 1.11.1、XeTeX 0.999994（TeX Live 2022 / Debian）、Poppler 22.12.0。Noto Serif CJK SC / TeX Gyre Termes。

## 本次改动原因

1. 方程式从纯数值计数扩展为符号表达式计数。n、2n、括号中的多项式系数、符号下标及 mhchem 的数学子脚本转义均进入守恒校验。通过展开左右差值判断恒等，不靠代入某个 n，也不自动跳过解析失败。
2. 只对紧邻上一物理行、理由非空的一条反应提供显式豁免。源读取器额外保留注释来源，普通 TeX 注释仍正常剥离，理由中的 TeX 字样不会变成待检查公式。构建保存完整豁免审计。
3. 按用户更正，两个答案宏升级为四参数：题号、答案、考试水平、难度。考试水平与难度独立录入，不提供默认值或平行映射。难度域严格为基础/中档/较难。
4. 考试水平比例使用分值而非题数；分值覆盖和分母均检查。比例配置放入 config/level_profiles.json，新增科目无需改脚本。自定义试卷构建必须显式选择 profile。
5. checkmeta.tex 改为紧凑横向网格和自动开启/结束的 jx 解析框；两个参考模板及其 intercharclass、raggedright、pts 保持原样。

17 题样张按题数是 A=5、B=4、C=4、D=4；按分值的考试水平比例则为 20%、30%、30%、20%，说明两种分布没有混算。同一考试水平的难度也可以不同。

## 证据与复验

- verification/tests.log：完整 79 项回归、96% 覆盖率及默认样张构建记录。
- verification/build.log：默认样张构建输出。
- verification/grid-build.log：17 题样张构建与全部页 PNG 渲染记录。
- verification/environment.txt：实际环境与模板 SHA-256。
- verification/status.txt：exit_status=0。
- output/pdf/smoke/、output/pdf/grid/：逐遍日志、recorder、PDF、PNG 和豁免统计。

```bash
./test.sh
./build.sh examples/grid-smoke.tex 1 output/pdf/grid chem_intro
python3 check_answers.py tests/fixtures/answers_good.tex --profile chem_intro --level-tolerance 0
```

示例均为占位文字、接口记录或解析器夹具，没有编写考试题目或解析正文。工具检查守恒和元数据一致性，不判断知识内容是否正确。
